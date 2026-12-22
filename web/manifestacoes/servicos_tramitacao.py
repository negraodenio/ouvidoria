import hashlib
import re
import secrets
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from manifestacoes.models import (
    AcessoEncaminhamento,
    Encaminhamento,
    EventoTramite,
    Manifestacao,
    OrigemVinculo,
    ResultadoParecer,
    SituacaoEncaminhamento,
    TipoVinculo,
    Tramite,
    VersaoPseudonimizada,
    VinculoManifestacao,
)
from notificacoes.models import EventoNotificacao
from notificacoes.servicos import enfileirar_notificacao_evento
from nucleo.models import EstadoInterno, ModoEncaminhamentoAssunto, Orgao, Pessoa, TipoUnidade, Unidade
from nucleo.servicos_configuracao import obter_configuracao_orgao

_REGEX_CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
_REGEX_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_REGEX_TELEFONE = re.compile(r"\b(?:\+55\s?)?(?:\(?\d{2}\)?\s?)?\d{4,5}-?\d{4}\b")


def obter_texto_pseudonimizado(manifestacao: Manifestacao) -> str:
    """Retorna versão pseudonimizada gravada ou aplica máscara automática de identificadores pessoais."""
    versao = VersaoPseudonimizada.todos_orgaos.filter(manifestacao=manifestacao).first()
    if versao is not None:
        return versao.texto_editado

    texto = manifestacao.descricao
    if manifestacao.solicitante_id and manifestacao.solicitante.nome:
        nome = manifestacao.solicitante.nome.strip()
        if len(nome) >= 3:
            texto = re.sub(re.escape(nome), "[nome protegido]", texto, flags=re.IGNORECASE)
    texto = _REGEX_CPF.sub("[CPF protegido]", texto)
    texto = _REGEX_EMAIL.sub("[e-mail protegido]", texto)
    texto = _REGEX_TELEFONE.sub("[telefone protegido]", texto)
    return texto


def gerar_link_acesso_externo(
    orgao: Orgao,
    encaminhamento: Encaminhamento,
    validade_dias: int | None = None,
) -> dict:
    """Gera token único temporário para resposta sem login de ente externo (RN-TRA-03)."""
    if encaminhamento.orgao_id != orgao.id:
        raise ValidationError("Encaminhamento não pertence ao órgão.")

    agora = timezone.now()
    if validade_dias is None:
        dias = max(1, (encaminhamento.prazo_final - agora.date()).days + 1)
    else:
        dias = max(0, int(validade_dias))

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    acesso = AcessoEncaminhamento.todos_orgaos.create(
        orgao=orgao,
        encaminhamento=encaminhamento,
        token_hash=token_hash,
        expira_em=agora + timedelta(days=dias),
    )
    return {"acesso": acesso, "token": token, "url_relativa": f"/externo/encaminhamento/{token}"}


def validar_token_acesso_externo(token: str) -> dict:
    """Valida token externo sem marcá-lo como usado e entrega apenas versão pseudonimizada."""
    token_limpo = str(token or "").strip()
    if not token_limpo:
        raise ValidationError("Link de acesso externo inválido.")
    token_hash = hashlib.sha256(token_limpo.encode("utf-8")).hexdigest()
    acesso = (
        AcessoEncaminhamento.todos_orgaos.select_related(
            "encaminhamento__manifestacao__assunto",
            "encaminhamento__para_unidade",
            "orgao",
        )
        .filter(token_hash=token_hash)
        .first()
    )
    if acesso is None:
        raise ValidationError("Link de acesso externo não encontrado ou inválido.")
    if acesso.usado_em is not None:
        raise ValidationError("Este link já foi utilizado e não pode ser reaberto.")
    if acesso.expira_em <= timezone.now():
        raise ValidationError("Este link expirou. Solicite um novo link à ouvidoria.")

    enc = acesso.encaminhamento
    manif = enc.manifestacao
    return {
        "acesso": acesso,
        "encaminhamento": enc,
        "manifestacao": manif,
        "orgao": acesso.orgao,
        "texto_pseudonimizado": obter_texto_pseudonimizado(manif),
    }


def _reabrir_pai_ou_triagem(orgao: Orgao, encaminhamento: Encaminhamento) -> None:
    if encaminhamento.encaminhamento_origem_id is not None:
        pai = encaminhamento.encaminhamento_origem
        if pai.situacao in (SituacaoEncaminhamento.REENCAMINHADO, SituacaoEncaminhamento.PENDENTE):
            pai.situacao = SituacaoEncaminhamento.EM_TRATAMENTO
            pai.save(update_fields=["situacao"])
        return

    abertos = Encaminhamento.todos_orgaos.filter(
        manifestacao_id=encaminhamento.manifestacao_id,
        situacao__in=[
            SituacaoEncaminhamento.PENDENTE,
            SituacaoEncaminhamento.EM_TRATAMENTO,
            SituacaoEncaminhamento.REENCAMINHADO,
            SituacaoEncaminhamento.VENCIDO,
        ],
    ).exists()
    if not abertos:
        manif = encaminhamento.manifestacao
        if manif.status == EstadoInterno.PENDENTE:
            manif.status = EstadoInterno.EM_ANALISE
            manif.save(update_fields=["status"])


def encaminhar_manifestacao(
    orgao: Orgao,
    manifestacao: Manifestacao,
    de_pessoa: Pessoa | None,
    destinos: list[dict],
    despacho: str,
    prazo_dias: int | None = None,
    automatico: bool = False,
) -> dict:
    """Encaminha manifestação para um ou mais destinos simultâneos (RF-TRA-01, RN-TRA-09)."""
    despacho_limpo = str(despacho or "").strip()
    if not despacho_limpo:
        raise ValidationError("Todo encaminhamento exige despacho escrito.")
    if not destinos:
        raise ValidationError("Selecione ao menos uma unidade ou pessoa de destino.")

    config = obter_configuracao_orgao(orgao)
    dias_prazo = prazo_dias if prazo_dias is not None else config.prazo_setor_dias
    prazo_final = timezone.localdate() + timedelta(days=int(dias_prazo))

    de_unidade = None
    if de_pessoa is not None:
        lot = (
            de_pessoa.lotacoes.filter(orgao=orgao, fim__isnull=True)
            .select_related("unidade")
            .order_by("id")
            .first()
        )
        de_unidade = lot.unidade if lot is not None else None

    encaminhamentos: list[Encaminhamento] = []
    links_externos: list[dict] = []

    with transaction.atomic():
        for destino in destinos:
            unidade = destino.get("unidade")
            if isinstance(unidade, int):
                unidade = Unidade.todos_orgaos.filter(orgao=orgao, id=unidade, ativo=True).first()
            if unidade is None or unidade.orgao_id != orgao.id or not unidade.ativo:
                raise ValidationError("Unidade de destino inválida ou inativa neste órgão.")

            pessoa_dest = destino.get("pessoa")
            if isinstance(pessoa_dest, int):
                pessoa_dest = Pessoa.objects.filter(id=pessoa_dest).first()

            enc = Encaminhamento.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manifestacao,
                de_unidade=de_unidade,
                de_pessoa=de_pessoa,
                para_unidade=unidade,
                para_pessoa=pessoa_dest,
                despacho=despacho_limpo,
                prazo_final=prazo_final,
                situacao=SituacaoEncaminhamento.PENDENTE,
                automatico=automatico,
            )
            encaminhamentos.append(enc)

            prefixo = "[Automático] " if automatico else ""
            alvo_txt = f"{unidade.nome}" + (f" ({pessoa_dest.nome})" if pessoa_dest else "")
            Tramite.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manifestacao,
                encaminhamento=enc,
                evento=EventoTramite.ENCAMINHAMENTO,
                autor_pessoa=de_pessoa,
                texto=f"{prefixo}Encaminhada para {alvo_txt}. Despacho: {despacho_limpo}",
                visivel_cidadao=True,
            )

            if unidade.tipo == TipoUnidade.EXTERNA:
                links_externos.append(gerar_link_acesso_externo(orgao, enc))

        manifestacao.status = EstadoInterno.PENDENTE
        manifestacao.save(update_fields=["status"])

        enfileirar_notificacao_evento(
            orgao,
            manifestacao,
            EventoNotificacao.ANDAMENTO,
            texto_evento=(f"Manifestação encaminhada para análise de {len(encaminhamentos)} unidade(s)."),
        )

    return {"encaminhamentos": encaminhamentos, "links_externos": links_externos}


def obter_sugestao_encaminhamento(orgao: Orgao, manifestacao: Manifestacao) -> dict | None:
    """Retorna sugestão de encaminhamento automático baseada no assunto (RF-ATE-13)."""
    assunto = manifestacao.assunto
    if assunto.unidade_padrao_id is None or not assunto.unidade_padrao.ativo:
        return None
    config = obter_configuracao_orgao(orgao)
    return {
        "unidade": assunto.unidade_padrao,
        "prazo_dias": assunto.prazo_dias or config.prazo_setor_dias,
        "modo": config.modo_encaminhamento_assunto,
    }


def processar_encaminhamento_automatico_entrada(orgao: Orgao, manifestacao: Manifestacao) -> dict | None:
    """Executa encaminhamento direto na entrada quando configurado pelo órgão no assunto (RF-ATE-13)."""
    config = obter_configuracao_orgao(orgao)
    if config.modo_encaminhamento_assunto != ModoEncaminhamentoAssunto.DIRETO:
        return None
    sugestao = obter_sugestao_encaminhamento(orgao, manifestacao)
    if sugestao is None:
        return None

    return encaminhar_manifestacao(
        orgao=orgao,
        manifestacao=manifestacao,
        de_pessoa=None,
        destinos=[{"unidade": sugestao["unidade"]}],
        despacho=f"Encaminhamento automático conforme assunto '{manifestacao.assunto.nome}'.",
        prazo_dias=sugestao["prazo_dias"],
        automatico=True,
    )


def reencaminhar_encaminhamento(
    orgao: Orgao,
    encaminhamento: Encaminhamento,
    de_pessoa: Pessoa,
    para_unidade: Unidade,
    despacho: str,
    para_pessoa: Pessoa | None = None,
    prazo_dias: int | None = None,
) -> Encaminhamento:
    """Reencaminha passo em cadeia apontando para o encaminhamento anterior (RF-TRA-06, RN-TRA-09)."""
    config = obter_configuracao_orgao(orgao)
    if not config.permitir_reencaminhamento_unidade:
        raise ValidationError("O órgão não permite reencaminhamento direto entre unidades.")
    despacho_limpo = str(despacho or "").strip()
    if not despacho_limpo:
        raise ValidationError("Todo reencaminhamento exige despacho escrito.")
    if para_unidade.orgao_id != orgao.id or not para_unidade.ativo:
        raise ValidationError("Unidade de destino inválida neste órgão.")

    dias = prazo_dias if prazo_dias is not None else config.prazo_setor_dias
    prazo_final = timezone.localdate() + timedelta(days=int(dias))

    with transaction.atomic():
        encaminhamento.situacao = SituacaoEncaminhamento.REENCAMINHADO
        encaminhamento.save(update_fields=["situacao"])

        novo = Encaminhamento.todos_orgaos.create(
            orgao=orgao,
            manifestacao=encaminhamento.manifestacao,
            encaminhamento_origem=encaminhamento,
            de_unidade=encaminhamento.para_unidade,
            de_pessoa=de_pessoa,
            para_unidade=para_unidade,
            para_pessoa=para_pessoa,
            despacho=despacho_limpo,
            prazo_final=prazo_final,
            situacao=SituacaoEncaminhamento.PENDENTE,
        )
        Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=encaminhamento.manifestacao,
            encaminhamento=novo,
            evento=EventoTramite.REENCAMINHAMENTO,
            autor_pessoa=de_pessoa,
            texto=(
                f"Reencaminhada de {encaminhamento.para_unidade.nome} para {para_unidade.nome}. "
                f"Despacho: {despacho_limpo}"
            ),
            visivel_cidadao=False,
        )
    return novo


def responder_encaminhamento(
    orgao: Orgao,
    encaminhamento: Encaminhamento,
    autor_pessoa: Pessoa | None,
    resultado: str,
    texto: str,
) -> Encaminhamento:
    """Registra parecer estruturado e retorna pela cadeia inversa ou à triagem (RN-TRA-07, RF-TRA-10)."""
    resultado_limpo = str(resultado or "").strip()
    if resultado_limpo not in ResultadoParecer.values:
        raise ValidationError(f"Resultado de parecer inválido: {resultado_limpo!r}.")
    texto_limpo = str(texto or "").strip()
    if not texto_limpo:
        raise ValidationError("Informe o texto do parecer técnico.")

    fora_atribuicao = resultado_limpo == ResultadoParecer.FORA_ATRIBUICAO
    nova_situacao = SituacaoEncaminhamento.DEVOLVIDO if fora_atribuicao else SituacaoEncaminhamento.RESPONDIDO
    evento = EventoTramite.DEVOLUCAO if fora_atribuicao else EventoTramite.TRIAGEM

    with transaction.atomic():
        encaminhamento.parecer_resultado = resultado_limpo
        encaminhamento.parecer_texto = texto_limpo
        encaminhamento.situacao = nova_situacao
        encaminhamento.respondido_em = timezone.now()
        encaminhamento.save(update_fields=["parecer_resultado", "parecer_texto", "situacao", "respondido_em"])

        Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=encaminhamento.manifestacao,
            encaminhamento=encaminhamento,
            evento=evento,
            autor_pessoa=autor_pessoa,
            texto=(
                f"Parecer de {encaminhamento.para_unidade.nome} "
                f"({encaminhamento.get_parecer_resultado_display()}): {texto_limpo}"
            ),
            visivel_cidadao=False,
        )

        if fora_atribuicao and encaminhamento.encaminhamento_origem_id is None:
            manif = encaminhamento.manifestacao
            manif.status = EstadoInterno.EM_ANALISE
            manif.save(update_fields=["status"])
        else:
            _reabrir_pai_ou_triagem(orgao, encaminhamento)

    return encaminhamento


def devolver_encaminhamento(
    orgao: Orgao,
    encaminhamento: Encaminhamento,
    autor_pessoa: Pessoa | None,
    despacho: str,
) -> Encaminhamento:
    """Devolve encaminhamento por unidade errada com despacho obrigatório (RN-TRA-07, RN-TRA-09)."""
    despacho_limpo = str(despacho or "").strip()
    if not despacho_limpo:
        raise ValidationError("Toda devolução exige despacho ou justificativa escrita.")

    with transaction.atomic():
        encaminhamento.situacao = SituacaoEncaminhamento.DEVOLVIDO
        encaminhamento.parecer_resultado = ResultadoParecer.FORA_ATRIBUICAO
        encaminhamento.parecer_texto = despacho_limpo
        encaminhamento.respondido_em = timezone.now()
        encaminhamento.save(update_fields=["situacao", "parecer_resultado", "parecer_texto", "respondido_em"])
        Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=encaminhamento.manifestacao,
            encaminhamento=encaminhamento,
            evento=EventoTramite.DEVOLUCAO,
            autor_pessoa=autor_pessoa,
            texto=f"Devolvido por {encaminhamento.para_unidade.nome}. Justificativa: {despacho_limpo}",
            visivel_cidadao=False,
        )
        _reabrir_pai_ou_triagem(orgao, encaminhamento)

    return encaminhamento


def consumir_acesso_externo(
    token: str,
    resultado: str,
    texto: str,
    devolver: bool = False,
) -> Encaminhamento:
    """Consome link único do ente externo, grava parecer/devolução e invalida o token (RN-TRA-03)."""
    with transaction.atomic():
        dados = validar_token_acesso_externo(token)
        acesso = AcessoEncaminhamento.todos_orgaos.select_for_update().get(id=dados["acesso"].id)
        if acesso.usado_em is not None:
            raise ValidationError("Este link já foi utilizado e não pode ser reaberto.")

        enc = dados["encaminhamento"]
        orgao = dados["orgao"]
        if devolver:
            devolver_encaminhamento(orgao, enc, autor_pessoa=None, despacho=texto)
        else:
            responder_encaminhamento(orgao, enc, autor_pessoa=None, resultado=resultado, texto=texto)

        acesso.usado_em = timezone.now()
        acesso.save(update_fields=["usado_em"])
        return enc


def atualizar_encaminhamentos_vencidos(
    orgao: Orgao,
    referencia=None,
) -> list[Encaminhamento]:
    """Marca como vencidos encaminhamentos cujo prazo próprio expirou sem mudar prazo_final geral."""
    data_ref = referencia or timezone.localdate()
    vencidos = list(
        Encaminhamento.todos_orgaos.filter(
            orgao=orgao,
            situacao__in=[SituacaoEncaminhamento.PENDENTE, SituacaoEncaminhamento.EM_TRATAMENTO],
            prazo_final__lt=data_ref,
        )
    )
    if vencidos:
        Encaminhamento.todos_orgaos.filter(id__in=[e.id for e in vencidos]).update(
            situacao=SituacaoEncaminhamento.VENCIDO
        )
        for enc in vencidos:
            enc.situacao = SituacaoEncaminhamento.VENCIDO
    return vencidos


def vincular_manifestacoes(
    orgao: Orgao,
    origem: Manifestacao,
    destino: Manifestacao,
    tipo: str,
    criado_por: Pessoa,
    justificativa: str = "",
) -> VinculoManifestacao:
    """Cria vínculo manual bidirecional entre duas manifestações do órgão (RF-TRA-05)."""
    if origem.orgao_id != orgao.id or destino.orgao_id != orgao.id:
        raise ValidationError("Ambas as manifestações devem pertencer ao mesmo órgão.")
    if origem.id == destino.id:
        raise ValidationError("Não é possível vincular uma manifestação a ela mesma.")
    if tipo not in TipoVinculo.values:
        raise ValidationError(f"Tipo de vínculo inválido: {tipo!r}.")

    vinculo, _ = VinculoManifestacao.todos_orgaos.get_or_create(
        orgao=orgao,
        origem=origem,
        destino=destino,
        tipo=tipo,
        defaults={
            "justificativa": str(justificativa or "").strip(),
            "criado_por": criado_por,
            "origem_vinculo": OrigemVinculo.MANUAL,
        },
    )
    return vinculo


def listar_vinculos(orgao: Orgao, manifestacao: Manifestacao) -> list[dict]:
    """Lista vínculos em ambas as direções (origem ou destino) para exibição no detalhe (RF-TRA-05)."""
    vinculos = (
        VinculoManifestacao.todos_orgaos.select_related("origem", "destino", "criado_por")
        .filter(orgao=orgao)
        .filter(Q(origem=manifestacao) | Q(destino=manifestacao))
        .order_by("-criado_em", "-id")
    )
    saida = []
    for v in vinculos:
        relacionada = v.destino if v.origem_id == manifestacao.id else v.origem
        saida.append(
            {
                "vinculo": v,
                "relacionada": relacionada,
                "tipo": v.tipo,
                "tipo_exibido": v.get_tipo_display(),
                "justificativa": v.justificativa,
            }
        )
    return saida
