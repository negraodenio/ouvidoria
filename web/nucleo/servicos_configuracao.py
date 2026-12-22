from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from nucleo.models import (
    Assunto,
    CampoFormulario,
    CampoFormularioOpcao,
    EstadoInterno,
    Feriado,
    Orgao,
    OrgaoConfiguracao,
    StatusExibicao,
    TipoCampoFormulario,
)
from nucleo.servicos_contraste import validar_contraste_wcag_aa, validar_cor_hex

CAMPOS_LEGAIS_FIXOS = (
    ("tipo", "Tipo de manifestação", TipoCampoFormulario.LISTA, 1),
    ("assunto", "Assunto", TipoCampoFormulario.LISTA, 2),
    ("relato", "Relato", TipoCampoFormulario.TEXTO, 3),
    ("identificacao", "Modo de identificação", TipoCampoFormulario.LISTA, 4),
)


def definir_status_exibicao(
    orgao: Orgao,
    estado_interno: str,
    nome_exibido: str,
    cor: str = "#1351b4",
) -> StatusExibicao:
    """Personaliza o rótulo exibido de um estado interno sem alterar regras internas (RF-CFG-01)."""
    if estado_interno not in EstadoInterno.values:
        raise ValidationError(f"Estado interno inválido: {estado_interno!r}.")
    nome_limpo = str(nome_exibido or "").strip()
    if not nome_limpo:
        raise ValidationError("Informe o nome exibido para o status.")
    cor_normalizada = validar_cor_hex(cor)

    status, _ = StatusExibicao.todos_orgaos.update_or_create(
        orgao=orgao,
        estado_interno=estado_interno,
        defaults={"nome_exibido": nome_limpo, "cor": cor_normalizada},
    )
    return status


def obter_nome_status(orgao: Orgao, estado_interno: str) -> str:
    """Retorna o nome exibido configurado pelo órgão ou o rótulo padrão do estado interno."""
    if estado_interno not in EstadoInterno.values:
        raise ValidationError(f"Estado interno inválido: {estado_interno!r}.")
    personalizado = (
        StatusExibicao.todos_orgaos.filter(orgao=orgao, estado_interno=estado_interno)
        .values_list("nome_exibido", flat=True)
        .first()
    )
    if personalizado:
        return personalizado
    return EstadoInterno(estado_interno).label


def garantir_campos_legais_orgao(orgao: Orgao) -> list[CampoFormulario]:
    """Garante de forma idempotente a presença dos campos legais fixos do órgão (RF-CFG-02)."""
    campos: list[CampoFormulario] = []
    for chave, rotulo, tipo, ordem in CAMPOS_LEGAIS_FIXOS:
        campo, _ = CampoFormulario.todos_orgaos.update_or_create(
            orgao=orgao,
            chave=chave,
            defaults={
                "rotulo": rotulo,
                "tipo": tipo,
                "obrigatorio": True,
                "campo_legal_fixo": True,
                "ordem": ordem,
                "ativo": True,
            },
        )
        campos.append(campo)
    return campos


def criar_campo_formulario(
    orgao: Orgao,
    chave: str,
    rotulo: str,
    tipo: str = TipoCampoFormulario.TEXTO,
    obrigatorio: bool = False,
    publico_alvo: str = "",
    condicao_tipo_manifestacao: str = "",
    condicao_assunto: Assunto | None = None,
    ordem: int = 100,
    opcoes: list[tuple[str, str]] | None = None,
) -> CampoFormulario:
    """Cria um campo extra configurável (e eventuais opções em 3FN) no formulário do órgão."""
    if tipo not in TipoCampoFormulario.values:
        raise ValidationError(f"Tipo de campo não suportado: {tipo!r}.")
    if condicao_assunto is not None and condicao_assunto.orgao_id != orgao.id:
        raise ValidationError("O assunto condicional precisa pertencer ao mesmo órgão.")

    with transaction.atomic():
        campo = CampoFormulario.todos_orgaos.create(
            orgao=orgao,
            chave=chave,
            rotulo=rotulo,
            tipo=tipo,
            obrigatorio=obrigatorio,
            campo_legal_fixo=False,
            publico_alvo=publico_alvo,
            condicao_tipo_manifestacao=condicao_tipo_manifestacao,
            condicao_assunto=condicao_assunto,
            ordem=ordem,
            ativo=True,
        )
        if opcoes:
            CampoFormularioOpcao.todos_orgaos.bulk_create(
                [
                    CampoFormularioOpcao(
                        orgao=orgao,
                        campo=campo,
                        valor=valor,
                        rotulo=rotulo_opcao,
                        ordem=indice,
                    )
                    for indice, (valor, rotulo_opcao) in enumerate(opcoes)
                ]
            )
    return campo


def listar_campos_formulario(
    orgao: Orgao,
    *,
    tipo_manifestacao: str = "",
    publico_alvo: str = "",
    assunto: Assunto | None = None,
) -> list[CampoFormulario]:
    """Lista campos ativos aplicáveis ao contexto (tipo, público e assunto) em ordem de exibição."""
    campos = CampoFormulario.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("ordem", "id")
    assunto_id = assunto.id if assunto is not None else None
    visiveis: list[CampoFormulario] = []

    for campo in campos:
        if campo.condicao_assunto_id is not None and campo.condicao_assunto_id != assunto_id:
            continue
        if campo.condicao_tipo_manifestacao and campo.condicao_tipo_manifestacao != tipo_manifestacao:
            continue
        if campo.publico_alvo and campo.publico_alvo != publico_alvo:
            continue
        visiveis.append(campo)

    return visiveis


def remover_campo_formulario(campo: CampoFormulario) -> None:
    """Desativa um campo extra do formulário, impedindo remover campos legais fixos (RF-CFG-02)."""
    if campo.campo_legal_fixo:
        raise ValidationError("Campos legais fixos não podem ser removidos ou desativados.")
    campo.ativo = False
    campo.save(update_fields=["ativo"])


def obter_configuracao_orgao(orgao: Orgao) -> OrgaoConfiguracao:
    """Retorna ou inicializa a configuração tipada 1:1 do órgão."""
    config, _ = OrgaoConfiguracao.todos_orgaos.get_or_create(orgao=orgao)
    return config


def obter_prazo_setor_dias(orgao: Orgao, assunto: Assunto | None = None) -> int:
    """Retorna o prazo de encaminhamento para setor configurado pelo órgão ou assunto (RF-CFG-04)."""
    if assunto is not None and assunto.orgao_id == orgao.id and assunto.prazo_dias:
        return int(assunto.prazo_dias)
    return int(obter_configuracao_orgao(orgao).prazo_setor_dias)


def listar_feriados_orgao(orgao: Orgao, ano: int | None = None):
    """Retorna feriados nacionais e municipais/locais aplicáveis ao órgão (RF-CFG-04)."""
    qs = Feriado.todos_orgaos.filter(Q(orgao__isnull=True) | Q(orgao=orgao)).order_by("data")
    if ano is not None:
        qs = qs.filter(data__year=ano)
    return qs


def atualizar_identidade_visual(
    orgao: Orgao,
    *,
    nome_exibicao: str | None = None,
    brasao_url: str | None = None,
    cor_primaria: str | None = None,
    cor_secundaria: str | None = None,
    cor_fundo: str | None = None,
) -> OrgaoConfiguracao:
    """Atualiza identidade visual do órgão validando contraste WCAG AA antes de gravar (RF-CFG-05)."""
    config = obter_configuracao_orgao(orgao)

    nova_primaria = validar_cor_hex(cor_primaria) if cor_primaria is not None else config.cor_primaria
    nova_secundaria = validar_cor_hex(cor_secundaria) if cor_secundaria is not None else config.cor_secundaria
    novo_fundo = validar_cor_hex(cor_fundo) if cor_fundo is not None else config.cor_fundo

    validar_contraste_wcag_aa(nova_primaria, novo_fundo)
    validar_contraste_wcag_aa(nova_secundaria, novo_fundo)

    config.cor_primaria = nova_primaria
    config.cor_secundaria = nova_secundaria
    config.cor_fundo = novo_fundo
    if nome_exibicao is not None:
        config.nome_exibicao = nome_exibicao.strip()
    if brasao_url is not None:
        config.brasao_url = brasao_url.strip()

    config.save()
    return config
