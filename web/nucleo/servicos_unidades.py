from datetime import date

from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from nucleo.contexto import obter_orgao_id_atual, registrar_acesso_negado
from nucleo.models import Lotacao, Orgao, Pessoa, TipoUnidade, Unidade
from nucleo.permissoes import Papel, normalizar_papel, papeis_ativos_usuario_no_orgao


def criar_unidade(
    orgao: Orgao,
    nome: str,
    sigla: str = "",
    tipo: str = TipoUnidade.INTERNA,
    natureza: str = "",
    unidade_pai: Unidade | None = None,
    email: str = "",
) -> Unidade:
    """Cria unidade interna ou ente externo na árvore organizacional do órgão (RF-UNI-01)."""
    if tipo not in TipoUnidade.values:
        raise ValidationError(f"Tipo de unidade inválido: {tipo!r}.")
    if unidade_pai is not None and unidade_pai.orgao_id != orgao.id:
        raise ValidationError("A unidade superior deve pertencer ao mesmo órgão.")

    return Unidade.todos_orgaos.create(
        orgao=orgao,
        nome=str(nome or "").strip(),
        sigla=str(sigla or "").strip(),
        tipo=tipo,
        natureza=str(natureza or "").strip(),
        unidade_pai=unidade_pai,
        email=str(email or "").strip(),
        ativo=True,
    )


def atualizar_unidade(unidade_id: int, user, **campos) -> Unidade:
    """Atualiza unidade garantindo isolamento entre órgãos e auditando tentativas cruzadas (RN-ACE-01)."""
    unidade = Unidade.todos_orgaos.filter(id=unidade_id).first()
    orgao_contexto = obter_orgao_id_atual()

    if unidade is None:
        registrar_acesso_negado(
            entidade="unidades",
            entidade_id=unidade_id,
            user=user,
            orgao_id=orgao_contexto,
        )
        raise PermissionDenied("Unidade inexistente ou inacessível neste órgão.")

    tem_vinculo_no_orgao = bool(
        user
        and (getattr(user, "is_superuser", False) or papeis_ativos_usuario_no_orgao(user, unidade.orgao_id))
    )
    if (orgao_contexto is not None and orgao_contexto != unidade.orgao_id) or not tem_vinculo_no_orgao:
        registrar_acesso_negado(
            entidade="unidades",
            entidade_id=unidade.id,
            user=user,
            orgao_id=orgao_contexto,
        )
        raise PermissionDenied("Operação recusada: tentativa de alterar unidade de outro órgão.")

    campos_permitidos = {"nome", "sigla", "tipo", "natureza", "unidade_pai", "email", "ativo"}
    for chave, valor in campos.items():
        if chave not in campos_permitidos:
            raise ValidationError(f"Campo não editável em unidade: {chave!r}.")
        if chave == "tipo" and valor not in TipoUnidade.values:
            raise ValidationError(f"Tipo de unidade inválido: {valor!r}.")
        if chave == "unidade_pai" and valor is not None and valor.orgao_id != unidade.orgao_id:
            raise ValidationError("A unidade superior deve pertencer ao mesmo órgão.")
        setattr(unidade, chave, valor)

    unidade.save()
    return unidade


def listar_destinos_encaminhamento(orgao: Orgao):
    """Lista unidades internas e entes externos ativos disponíveis para encaminhamento (RF-UNI-01)."""
    return Unidade.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("tipo", "nome")


def criar_pessoa_e_lotar(
    orgao: Orgao,
    unidade: Unidade,
    nome: str,
    email: str,
    papel: Papel | str,
    inicio: date | None = None,
    telefone: str = "",
    user=None,
    fim: date | None = None,
) -> tuple[Pessoa, Lotacao]:
    """Cria ou reaproveita pessoa pelo e-mail e registra lotação na unidade do órgão (RF-UNI-02)."""
    if unidade.orgao_id != orgao.id:
        raise ValidationError("A unidade informada não pertence ao órgão.")
    papel_norm = normalizar_papel(papel)
    email_norm = str(email or "").strip().lower()
    if not email_norm:
        raise ValidationError("Informe o e-mail da pessoa.")

    with transaction.atomic():
        pessoa = Pessoa.objects.filter(email__iexact=email_norm).first()
        if pessoa is None:
            pessoa = Pessoa.objects.create(
                nome=str(nome or "").strip(),
                email=email_norm,
                telefone=str(telefone or "").strip(),
                user=user,
            )
        elif user is not None and pessoa.user_id is None:
            pessoa.user = user
            pessoa.save(update_fields=["user"])

        lotacao = Lotacao.todos_orgaos.create(
            orgao=orgao,
            pessoa=pessoa,
            unidade=unidade,
            papel=papel_norm.value,
            inicio=inicio or timezone.localdate(),
            fim=fim,
        )

    return pessoa, lotacao


def listar_pessoas_ativas_unidade(unidade: Unidade):
    """Lista pessoas com lotação vigente na unidade (RF-UNI-02, RN-UNI-03)."""
    hoje = timezone.localdate()
    return (
        Pessoa.objects.filter(
            lotacoes__unidade=unidade,
            lotacoes__inicio__lte=hoje,
        )
        .filter(Q(lotacoes__fim__isnull=True) | Q(lotacoes__fim__gt=hoje))
        .distinct()
        .order_by("nome")
    )


def _revogar_sessoes_usuario(user_id: int) -> None:
    alvo = str(user_id)
    for sessao in Session.objects.filter(expire_date__gte=timezone.now()):
        dados = sessao.get_decoded()
        if str(dados.get("_auth_user_id")) == alvo:
            sessao.delete()


def encerrar_lotacao(lotacao: Lotacao, data_fim: date | None = None) -> Lotacao:
    """Encerra vínculo preservando histórico e revoga acesso quando não restar lotação ativa (RN-UNI-03)."""
    hoje = timezone.localdate()
    data_encerramento = data_fim or hoje

    with transaction.atomic():
        lotacao.fim = data_encerramento
        lotacao.save(update_fields=["fim"])

        restam_ativas = (
            Lotacao.todos_orgaos.filter(
                pessoa_id=lotacao.pessoa_id,
                inicio__lte=hoje,
            )
            .filter(Q(fim__isnull=True) | Q(fim__gt=hoje))
            .exists()
        )
        user = lotacao.pessoa.user
        if not restam_ativas and user is not None:
            if user.is_active:
                user.is_active = False
                user.save(update_fields=["is_active"])
            _revogar_sessoes_usuario(user.id)

    return lotacao
