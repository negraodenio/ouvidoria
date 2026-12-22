from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from manifestacoes.models import Manifestacao, SolicitanteContato, TipoContato
from notificacoes.models import (
    CanalNotificacao,
    EventoNotificacao,
    Notificacao,
    StatusNotificacao,
    TemplateNotificacao,
    TentativaNotificacao,
)
from notificacoes.provedores import enviar_email_padrao, enviar_sms_padrao
from nucleo.models import Orgao
from nucleo.servicos_configuracao import obter_configuracao_orgao

TEMPLATES_PADRAO: dict[str, dict[str, str]] = {
    EventoNotificacao.REGISTRO: {
        "assunto": "[{orgao}] Protocolo {protocolo} registrado",
        "corpo": (
            "Olá {nome},\n\n"
            "Sua manifestação foi registrada em {orgao}.\n"
            "Protocolo: {protocolo}\n"
            "Código de acesso: {codigo_acesso}\n"
            "Prazo estimado de resposta: {prazo}.\n"
            "Acompanhe o andamento pelo link: {link_protocolo}"
        ),
        "sms": "{orgao}: protocolo {protocolo} registrado. Acompanhe: {link_protocolo}",
    },
    EventoNotificacao.ANDAMENTO: {
        "assunto": "[{orgao}] Atualização no protocolo {protocolo}",
        "corpo": (
            "Olá {nome},\n\n"
            "Houve uma movimentação no protocolo {protocolo}:\n"
            "{texto}\n\n"
            "Acompanhe os detalhes em: {link_protocolo}"
        ),
        "sms": "{orgao}: atualização no protocolo {protocolo}. Veja em: {link_protocolo}",
    },
    EventoNotificacao.PEDIDO_COMPLEMENTACAO: {
        "assunto": "[{orgao}] Complementação solicitada · Protocolo {protocolo}",
        "corpo": (
            "Olá {nome},\n\n"
            "A ouvidoria solicitou informações complementares para o protocolo {protocolo}:\n"
            "{texto}\n\n"
            "Envie sua complementação pelo link: {link_protocolo}"
        ),
        "sms": "{orgao}: complementação solicitada no protocolo {protocolo}. Acesse: {link_protocolo}",
    },
    EventoNotificacao.PRORROGACAO: {
        "assunto": "[{orgao}] Prazo prorrogado · Protocolo {protocolo}",
        "corpo": (
            "Olá {nome},\n\n"
            "O prazo de análise do protocolo {protocolo} foi prorrogado até {prazo}.\n"
            "{texto}\n\n"
            "Consulte o protocolo em: {link_protocolo}"
        ),
        "sms": "{orgao}: prazo do protocolo {protocolo} prorrogado até {prazo}. {link_protocolo}",
    },
    EventoNotificacao.RESPOSTA_INTERMEDIARIA: {
        "assunto": "[{orgao}] Resposta intermediária · Protocolo {protocolo}",
        "corpo": (
            "Olá {nome},\n\n"
            "O protocolo {protocolo} recebeu uma resposta intermediária:\n"
            "{texto}\n\n"
            "Acompanhe em: {link_protocolo}"
        ),
        "sms": "{orgao}: resposta intermediária no protocolo {protocolo}. {link_protocolo}",
    },
    EventoNotificacao.RESPOSTA_CONCLUSIVA: {
        "assunto": "[{orgao}] Resposta conclusiva · Protocolo {protocolo}",
        "corpo": (
            "Olá {nome},\n\n"
            "O protocolo {protocolo} recebeu resposta conclusiva:\n"
            "{texto}\n\n"
            "Consulte a resposta completa em: {link_protocolo}\n"
            "Avalie o atendimento (pesquisa única): {link_pesquisa}"
        ),
        "sms": "{orgao}: protocolo {protocolo} respondido. Consulte em {link_protocolo}",
    },
    EventoNotificacao.RECURSO: {
        "assunto": "[{orgao}] Recurso LAI registrado · Protocolo {protocolo}",
        "corpo": (
            "Olá {nome},\n\n"
            "Seu recurso LAI referente ao protocolo {protocolo} foi registrado.\n"
            "{texto}\n\n"
            "Acompanhe em: {link_protocolo}"
        ),
        "sms": "{orgao}: recurso LAI registrado no protocolo {protocolo}. {link_protocolo}",
    },
    EventoNotificacao.DECISAO_RECURSO: {
        "assunto": "[{orgao}] Decisão de recurso LAI · Protocolo {protocolo}",
        "corpo": (
            "Olá {nome},\n\n"
            "Seu recurso LAI referente ao protocolo {protocolo} foi decidido:\n"
            "{texto}\n\n"
            "Consulte a decisão completa em: {link_protocolo}"
        ),
        "sms": "{orgao}: decisão do recurso LAI no protocolo {protocolo}. {link_protocolo}",
    },
}


class _DicionarioSeguro(dict):
    def __missing__(self, key: str) -> str:
        return ""


def _renderizar_texto(modelo: str, contexto: dict[str, str]) -> str:
    return modelo.format_map(_DicionarioSeguro(contexto)).strip()


def montar_url_protocolo(orgao: Orgao, protocolo: str) -> str:
    """Monta link direto de acompanhamento do protocolo usando url_base_portal do órgão."""
    config = obter_configuracao_orgao(orgao)
    base = (config.url_base_portal or "").strip().rstrip("/")
    caminho = f"/{orgao.slug}/consultar?protocolo={protocolo}"
    return f"{base}{caminho}" if base else caminho


def obter_template_notificacao(orgao: Orgao, evento: str, canal: str) -> tuple[str, str]:
    """Obtém modelo ativo personalizado do órgão ou retorna padrão legal em português (RF-NOT-01)."""
    tpl = TemplateNotificacao.todos_orgaos.filter(
        orgao=orgao,
        evento=evento,
        canal=canal,
        ativo=True,
    ).first()
    if tpl is not None:
        return tpl.assunto, tpl.corpo

    padrao = TEMPLATES_PADRAO.get(evento) or TEMPLATES_PADRAO[EventoNotificacao.ANDAMENTO]
    if canal == CanalNotificacao.SMS:
        return "", padrao["sms"]
    return padrao["assunto"], padrao["corpo"]


def salvar_template_notificacao(
    orgao: Orgao,
    evento: str,
    canal: str,
    assunto: str,
    corpo: str,
    ativo: bool = True,
) -> TemplateNotificacao:
    """Cria ou atualiza modelo de notificação do órgão."""
    tpl, _ = TemplateNotificacao.todos_orgaos.update_or_create(
        orgao=orgao,
        evento=evento,
        canal=canal,
        defaults={
            "assunto": str(assunto or "").strip(),
            "corpo": str(corpo or "").strip(),
            "ativo": bool(ativo),
        },
    )
    return tpl


def executar_tentativa_notificacao(
    notificacao: Notificacao,
    *,
    provedor_email=None,
    provedor_sms=None,
    referencia=None,
) -> TentativaNotificacao:
    """Executa uma tentativa de envio registrando histórico em 3FN e agendando até 3 retentativas."""
    agora = referencia or timezone.now()
    numero = notificacao.tentativas + 1
    fn_email = provedor_email or enviar_email_padrao
    fn_sms = provedor_sms or enviar_sms_padrao

    try:
        if notificacao.canal == CanalNotificacao.SMS:
            custo = int(fn_sms(notificacao.destino, notificacao.corpo) or 0)
        else:
            custo = int(fn_email(notificacao.destino, notificacao.assunto, notificacao.corpo) or 0)
    except Exception as exc:
        erro_msg = str(exc)[:1000] or exc.__class__.__name__
        tentativa = TentativaNotificacao.todos_orgaos.create(
            orgao=notificacao.orgao,
            notificacao=notificacao,
            numero_tentativa=numero,
            sucesso=False,
            erro=erro_msg,
        )
        notificacao.tentativas = numero
        notificacao.ultimo_erro = erro_msg
        if numero >= notificacao.max_tentativas:
            notificacao.status = StatusNotificacao.ESGOTADA
            notificacao.save(update_fields=["tentativas", "ultimo_erro", "status"])
        else:
            notificacao.status = StatusNotificacao.FALHA
            notificacao.proxima_tentativa_em = agora + timedelta(minutes=5 * numero)
            notificacao.save(update_fields=["tentativas", "ultimo_erro", "status", "proxima_tentativa_em"])
        return tentativa

    tentativa = TentativaNotificacao.todos_orgaos.create(
        orgao=notificacao.orgao,
        notificacao=notificacao,
        numero_tentativa=numero,
        sucesso=True,
    )
    notificacao.tentativas = numero
    notificacao.status = StatusNotificacao.ENVIADA
    notificacao.enviado_em = agora
    notificacao.ultimo_erro = ""
    notificacao.custo_centavos = custo
    notificacao.save(update_fields=["tentativas", "status", "enviado_em", "ultimo_erro", "custo_centavos"])
    return tentativa


def enfileirar_notificacao_evento(
    orgao: Orgao,
    manifestacao: Manifestacao,
    evento: str,
    *,
    codigo_acesso: str = "",
    texto_evento: str = "",
    link_pesquisa: str = "",
    enviar_imediato: bool = False,
    provedor_email=None,
    provedor_sms=None,
) -> list[Notificacao]:
    """Enfileira avisos ao cidadão (e-mail e SMS opcional) usando templates do órgão (RF-NOT-01)."""
    if not manifestacao.solicitante_id:
        return []

    solicitante = manifestacao.solicitante
    config = obter_configuracao_orgao(orgao)
    nome_orgao = config.nome_exibicao or orgao.nome
    prazo_str = f"{manifestacao.prazo_final:%d/%m/%Y}" if manifestacao.prazo_final else ""
    contexto = {
        "nome": solicitante.nome or "Cidadão(ã)",
        "protocolo": manifestacao.protocolo,
        "codigo_acesso": codigo_acesso or "",
        "link_protocolo": montar_url_protocolo(orgao, manifestacao.protocolo),
        "link_pesquisa": link_pesquisa or "",
        "prazo": prazo_str,
        "orgao": nome_orgao,
        "texto": str(texto_evento or "").strip(),
    }

    criadas: list[Notificacao] = []
    if solicitante.email:
        assunto_tpl, corpo_tpl = obter_template_notificacao(orgao, evento, CanalNotificacao.EMAIL)
        notif_email = Notificacao.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            canal=CanalNotificacao.EMAIL,
            evento=evento,
            destino=solicitante.email,
            assunto=_renderizar_texto(assunto_tpl, contexto),
            corpo=_renderizar_texto(corpo_tpl, contexto),
        )
        criadas.append(notif_email)

    if config.sms_avisos_ativos:
        contato_tel = (
            SolicitanteContato.todos_orgaos.filter(
                orgao=orgao,
                solicitante=solicitante,
                tipo__in=[TipoContato.TELEFONE, TipoContato.WHATSAPP],
            )
            .order_by("id")
            .first()
        )
        if contato_tel is not None and contato_tel.valor:
            _, corpo_sms_tpl = obter_template_notificacao(orgao, evento, CanalNotificacao.SMS)
            notif_sms = Notificacao.todos_orgaos.create(
                orgao=orgao,
                manifestacao=manifestacao,
                canal=CanalNotificacao.SMS,
                evento=evento,
                destino=contato_tel.valor,
                assunto="",
                corpo=_renderizar_texto(corpo_sms_tpl, contexto),
            )
            criadas.append(notif_sms)

    if enviar_imediato:
        for notif in criadas:
            executar_tentativa_notificacao(
                notif,
                provedor_email=provedor_email,
                provedor_sms=provedor_sms,
            )

    return criadas


def processar_fila_notificacoes(
    orgao: Orgao | None = None,
    limite: int = 100,
    *,
    referencia=None,
    provedor_email=None,
    provedor_sms=None,
) -> dict:
    """Processa lote da fila com FOR UPDATE SKIP LOCKED respeitando max_tentativas (RNF-NOT-02)."""
    agora = referencia or timezone.now()
    stats = {"processadas": 0, "enviadas": 0, "falhas": 0, "esgotadas": 0}

    with transaction.atomic():
        qs = Notificacao.todos_orgaos.select_for_update(skip_locked=True).filter(
            status__in=[StatusNotificacao.PENDENTE, StatusNotificacao.FALHA],
            proxima_tentativa_em__lte=agora,
        )
        if orgao is not None:
            qs = qs.filter(orgao=orgao)

        lote = list(
            qs.select_related("orgao", "manifestacao").order_by("proxima_tentativa_em", "id")[:limite]
        )
        for notif in lote:
            stats["processadas"] += 1
            executar_tentativa_notificacao(
                notif,
                provedor_email=provedor_email,
                provedor_sms=provedor_sms,
                referencia=agora,
            )
            if notif.status == StatusNotificacao.ENVIADA:
                stats["enviadas"] += 1
            elif notif.status == StatusNotificacao.ESGOTADA:
                stats["esgotadas"] += 1
            else:
                stats["falhas"] += 1

    return stats
