import secrets
from dataclasses import dataclass
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from manifestacoes.models import (
    Anexo,
    CanalManifestacao,
    EventoTramite,
    FluxoManifestacao,
    Manifestacao,
    ModoIdentificacao,
    OrigemAnexo,
    OrigemSolicitante,
    PerfilManifestante,
    Tramite,
    ValorCampoFormulario,
)
from manifestacoes.servicos_anexos import validar_conteudo_anexo
from manifestacoes.servicos_geo import validar_precisao_localizacao
from manifestacoes.servicos_solicitante import obter_ou_criar_solicitante
from manifestacoes.validadores import validar_modo_identificacao, validar_tipo_e_fluxo
from notificacoes.models import EventoNotificacao
from notificacoes.servicos import enfileirar_notificacao_evento
from nucleo.models import Assunto, CampoFormulario, CampoFormularioOpcao, EstadoInterno, Orgao
from nucleo.servicos_configuracao import obter_configuracao_orgao, obter_nome_status

MENSAGEM_CONSULTA_INVALIDA = "Protocolo ou código de acesso inválidos."


@dataclass(frozen=True)
class ResultadoRegistro:
    """Retorno estruturado do registro oficial de uma manifestação."""

    manifestacao: Manifestacao
    protocolo: str
    codigo_acesso: str


def _gerar_codigo_acesso() -> str:
    alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alfabeto) for _ in range(8))


def _gerar_protocolo_atomico(orgao_id: int, ano: int) -> str:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT public.manifestacoes_gerar_protocolo(%s, %s::smallint)",
            [orgao_id, ano],
        )
        return cursor.fetchone()[0]


def registrar_manifestacao(
    orgao: Orgao,
    *,
    tipo: str,
    assunto: Assunto,
    identificacao: str,
    descricao: str,
    fluxo: str | None = None,
    canal: str = CanalManifestacao.WEB,
    perfil_manifestante: str = PerfilManifestante.MUNICIPE,
    dados_solicitante: dict | None = None,
    local_ocorrencia=None,
    local_complemento: str = "",
    local_referencia: str = "",
    local_lat=None,
    local_lng=None,
    local_precisao_metros: int | None = None,
    regiao=None,
    valores_campos: dict[str, object] | None = None,
    anexos: list[dict] | None = None,
) -> ResultadoRegistro:
    """Registra manifestação ou pedido LAI validando todas as regras legais (RF-POR-01..16)."""
    tipo_validado, fluxo_validado = validar_tipo_e_fluxo(tipo, fluxo)
    modo_validado = validar_modo_identificacao(fluxo_validado, identificacao)

    relato_limpo = str(descricao or "").strip()
    if not relato_limpo:
        raise ValidationError("Descreva o relato da manifestação.")
    if assunto is None or assunto.orgao_id != orgao.id:
        raise ValidationError("O assunto escolhido não pertence ao órgão informado.")
    if canal not in CanalManifestacao.values:
        raise ValidationError(f"Canal inválido: {canal!r}.")
    if perfil_manifestante not in PerfilManifestante.values:
        raise ValidationError(f"Perfil de manifestante inválido: {perfil_manifestante!r}.")

    validar_precisao_localizacao(local_precisao_metros)

    anexos_validados: list[tuple[str, str, int, str]] = []
    for item in anexos or ():
        nome_arq = str(item.get("nome") or "anexo")
        conteudo = item.get("conteudo") or b""
        mime_real = validar_conteudo_anexo(nome_arq, conteudo)
        storage_path = str(
            item.get("storage_path") or f"orgaos/{orgao.id}/anexos/{secrets.token_hex(12)}-{nome_arq[:60]}"
        )
        anexos_validados.append((nome_arq, mime_real, len(conteudo), storage_path))

    config = obter_configuracao_orgao(orgao)
    if assunto.prazo_dias:
        dias_prazo = assunto.prazo_dias
    elif fluxo_validado == FluxoManifestacao.LAI:
        dias_prazo = config.prazo_lai_dias
    else:
        dias_prazo = config.prazo_ouvidoria_dias

    hoje = timezone.localdate()
    from manifestacoes.servicos_prazos import calcular_data_prazo

    prazo_final = calcular_data_prazo(orgao, hoje, int(dias_prazo))
    codigo_acesso = _gerar_codigo_acesso()
    codigo_hash = make_password(codigo_acesso)

    origem_solicitante = (
        OrigemSolicitante.PORTAL if canal == CanalManifestacao.WEB else OrigemSolicitante.INTERNO
    )

    with transaction.atomic():
        solicitante = None
        if modo_validado != ModoIdentificacao.ANONIMA:
            solicitante = obter_ou_criar_solicitante(
                orgao, dados_solicitante or {}, origem=origem_solicitante
            )

        protocolo = _gerar_protocolo_atomico(orgao.id, hoje.year)
        if regiao is None and local_lat is not None and local_lng is not None:
            from geointeligencia.servicos import identificar_regiao_por_coordenada

            regiao = identificar_regiao_por_coordenada(orgao, local_lat, local_lng)

        manifestacao = Manifestacao.todos_orgaos.create(
            orgao=orgao,
            protocolo=protocolo,
            codigo_acesso_hash=codigo_hash,
            fluxo=fluxo_validado,
            tipo=tipo_validado,
            assunto=assunto,
            canal=canal,
            identificacao=modo_validado,
            perfil_manifestante=perfil_manifestante,
            solicitante=solicitante,
            descricao=relato_limpo,
            local_ocorrencia=local_ocorrencia,
            local_complemento=str(local_complemento or "").strip(),
            local_referencia=str(local_referencia or "").strip(),
            local_lat=local_lat,
            local_lng=local_lng,
            local_precisao_metros=local_precisao_metros,
            regiao=regiao,
            status=EstadoInterno.ABERTA,
            prazo_final=prazo_final,
        )

        tramite_inicial = Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            evento=EventoTramite.REGISTRO,
            texto="Manifestação registrada pelo cidadão.",
            visivel_cidadao=True,
        )

        if valores_campos:
            campos_orgao = {c.chave: c for c in CampoFormulario.todos_orgaos.filter(orgao=orgao, ativo=True)}
            for chave, valor in valores_campos.items():
                campo = campos_orgao.get(chave)
                if campo is None or valor in (None, ""):
                    continue
                kwargs = {"orgao": orgao, "manifestacao": manifestacao, "campo": campo}
                if campo.tipo == "data":
                    kwargs["valor_data"] = valor
                elif campo.tipo == "lista":
                    opcao = CampoFormularioOpcao.todos_orgaos.filter(campo=campo, valor=str(valor)).first()
                    if opcao is not None:
                        kwargs["opcao"] = opcao
                    else:
                        kwargs["valor_texto"] = str(valor)
                else:
                    kwargs["valor_texto"] = str(valor)
                ValorCampoFormulario.todos_orgaos.create(**kwargs)

        for nome_arq, mime_real, tamanho, storage_path in anexos_validados:
            Anexo.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manifestacao,
                tramite=tramite_inicial,
                storage_path=storage_path,
                nome_original=nome_arq,
                mime_detectado=mime_real,
                tamanho_bytes=tamanho,
                origem=OrigemAnexo.CIDADAO,
            )

        from automacao.servicos import executar_regras_gatilho
        from geointeligencia.servicos import aplicar_geo_inteligencia_registro
        from manifestacoes.servicos_tramitacao import processar_encaminhamento_automatico_entrada

        aplicar_geo_inteligencia_registro(orgao, manifestacao)
        processar_encaminhamento_automatico_entrada(orgao, manifestacao)
        executar_regras_gatilho(orgao, "registro", manifestacao)

    if solicitante is not None:
        enfileirar_notificacao_evento(
            orgao,
            manifestacao,
            EventoNotificacao.REGISTRO,
            codigo_acesso=codigo_acesso,
            enviar_imediato=True,
        )

    return ResultadoRegistro(
        manifestacao=manifestacao,
        protocolo=protocolo,
        codigo_acesso=codigo_acesso,
    )


def consultar_manifestacao_publica(orgao: Orgao, protocolo: str, codigo_acesso: str) -> dict:
    """Consulta manifestação por protocolo e código sem revelar existência do protocolo (RF-POR-04)."""
    proto_limpo = str(protocolo or "").strip()
    codigo_limpo = str(codigo_acesso or "").strip().upper()
    manif = (
        Manifestacao.todos_orgaos.select_related("assunto", "orgao")
        .filter(orgao=orgao, protocolo=proto_limpo)
        .first()
    )

    if manif is None:
        check_password(codigo_limpo, make_password("codigo-ficticio-tempo-constante"))
        raise ValidationError(MENSAGEM_CONSULTA_INVALIDA)

    if not check_password(codigo_limpo, manif.codigo_acesso_hash):
        raise ValidationError(MENSAGEM_CONSULTA_INVALIDA)

    if manif.status == EstadoInterno.RESPONDIDA and manif.ciencia_resposta_em is None:
        manif.ciencia_resposta_em = timezone.now()
        manif.save(update_fields=["ciencia_resposta_em"])

    tramites_visiveis = list(
        Tramite.todos_orgaos.filter(manifestacao=manif, visivel_cidadao=True).order_by("criado_em", "id")
    )
    from manifestacoes.models import RecursoLai
    from manifestacoes.servicos_recursos import pode_interpor_recurso_lai

    recursos = list(RecursoLai.todos_orgaos.filter(manifestacao=manif).order_by("instancia"))
    return {
        "manifestacao": manif,
        "status_exibido": obter_nome_status(orgao, manif.status),
        "prazo_final": manif.prazo_final,
        "tramites": tramites_visiveis,
        "recursos": recursos,
        "recurso_elegibilidade": pode_interpor_recurso_lai(orgao, manif),
    }


def enviar_complementacao(
    orgao: Orgao,
    protocolo: str,
    codigo_acesso: str,
    texto: str,
    anexos: list[dict] | None = None,
) -> Manifestacao:
    """Registra complementação do cidadão, retorna status para em_analise e retoma prazo (RF-POR-05)."""
    consulta = consultar_manifestacao_publica(orgao, protocolo, codigo_acesso)
    manif: Manifestacao = consulta["manifestacao"]

    if manif.status != EstadoInterno.PENDENTE:
        raise ValidationError("Esta manifestação não está aguardando complementação no momento.")

    texto_limpo = str(texto or "").strip()
    if not texto_limpo:
        raise ValidationError("Informe o texto da complementação.")

    anexos_validados: list[tuple[str, str, int, str]] = []
    for item in anexos or ():
        nome_arq = str(item.get("nome") or "anexo")
        conteudo = item.get("conteudo") or b""
        mime_real = validar_conteudo_anexo(nome_arq, conteudo)
        storage_path = str(
            item.get("storage_path") or f"orgaos/{orgao.id}/anexos/{secrets.token_hex(12)}-{nome_arq[:60]}"
        )
        anexos_validados.append((nome_arq, mime_real, len(conteudo), storage_path))

    agora = timezone.now()
    dias_adicionais = 0
    if manif.suspensa_desde is not None:
        dias_adicionais = max(0, (agora - manif.suspensa_desde).days)

    from manifestacoes.servicos_prazos import ajustar_para_proximo_dia_util, recalcular_prazo_final

    with transaction.atomic():
        manif.status = EstadoInterno.EM_ANALISE
        manif.suspensa_desde = None
        manif.prazo_complementacao_final = None
        manif.dias_suspensos += dias_adicionais
        prazo_recalculado = recalcular_prazo_final(orgao, manif)
        prazo_ajustado = ajustar_para_proximo_dia_util(
            orgao, manif.prazo_final + timedelta(days=dias_adicionais)
        )
        manif.prazo_final = max(prazo_recalculado, prazo_ajustado)
        manif.save(
            update_fields=[
                "status",
                "suspensa_desde",
                "prazo_complementacao_final",
                "dias_suspensos",
                "prazo_final",
            ]
        )

        tramite = Tramite.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manif,
            evento=EventoTramite.COMPLEMENTACAO_RECEBIDA,
            texto=texto_limpo,
            visivel_cidadao=True,
        )

        for nome_arq, mime_real, tamanho, storage_path in anexos_validados:
            Anexo.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manif,
                tramite=tramite,
                storage_path=storage_path,
                nome_original=nome_arq,
                mime_detectado=mime_real,
                tamanho_bytes=tamanho,
                origem=OrigemAnexo.CIDADAO,
            )

        enfileirar_notificacao_evento(
            orgao,
            manif,
            EventoNotificacao.ANDAMENTO,
            texto_evento="Complementação recebida e protocolada com sucesso.",
        )

    return manif
