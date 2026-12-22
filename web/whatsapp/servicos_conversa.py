import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from manifestacoes.models import CanalManifestacao, Manifestacao, ModoIdentificacao, TipoManifestacao
from manifestacoes.servicos import consultar_manifestacao_publica, registrar_manifestacao
from nucleo.models import Assunto, Orgao, Pessoa
from nucleo.servicos_configuracao import obter_configuracao_orgao
from whatsapp.models import (
    ConversaWhatsapp,
    DirecaoMensagemWhatsapp,
    EstadoConversaWhatsapp,
    MensagemWhatsapp,
    TipoConversaWhatsapp,
)
from whatsapp.provedores import enviar_mensagem_bsp

TEXTO_MENU = (
    "Olá! Bem-vindo(a) ao WhatsApp oficial da Ouvidoria.\n"
    "Escolha uma opção:\n"
    "1 — Registrar nova manifestação\n"
    "2 — Consultar protocolo\n"
    "3 — Tirar dúvida (Carta de Serviços)\n"
    "4 — Falar com atendente humano"
)


def _normalizar_telefone(telefone: str) -> str:
    return re.sub(r"\D", "", str(telefone or ""))


def _buscar_resposta_carta(orgao: Orgao, pergunta: str) -> str | None:
    """Busca correspondência determinística na Carta/assuntos do órgão (RF-IA-05)."""
    consulta = str(pergunta or "").strip().lower()
    if len(consulta) < 3:
        return None
    palavras = [p for p in re.findall(r"\w+", consulta) if len(p) >= 4]
    if not palavras:
        return None

    for assunto in Assunto.todos_orgaos.filter(orgao=orgao, ativo=True):
        nome_low = assunto.nome.lower()
        if any(p in nome_low for p in palavras):
            return (
                f"Encontrei informações sobre '{assunto.nome}' na Carta de Serviços. "
                f"Você pode abrir uma demanda pelo menu (opção 1) ou acessar /{orgao.slug}/carta."
            )
    return None


def _registrar_saida(orgao: Orgao, conversa: ConversaWhatsapp, texto: str) -> str:
    MensagemWhatsapp.todos_orgaos.create(
        orgao=orgao,
        conversa=conversa,
        direcao=DirecaoMensagemWhatsapp.SAIDA,
        conteudo=texto,
    )
    enviar_mensagem_bsp(conversa.telefone, texto)
    return texto


def processar_mensagem_entrada(
    orgao: Orgao,
    telefone: str,
    texto: str,
    provedor_id: str = "",
) -> dict:
    """Executa a máquina de estados do canal WhatsApp com idempotência (RF-WPP-02, 03, RF-IA-05)."""
    tel = _normalizar_telefone(telefone)
    if not tel:
        raise ValidationError("Número de telefone inválido.")
    msg_limpa = str(texto or "").strip()
    pid = str(provedor_id or "").strip()

    if pid:
        existente = MensagemWhatsapp.todos_orgaos.filter(orgao=orgao, provedor_id=pid).first()
        if existente is not None:
            ultima_saida = (
                MensagemWhatsapp.todos_orgaos.filter(
                    conversa=existente.conversa, direcao=DirecaoMensagemWhatsapp.SAIDA
                )
                .order_by("-id")
                .first()
            )
            return {
                "duplicada": True,
                "conversa_id": existente.conversa_id,
                "estado": existente.conversa.estado,
                "resposta": ultima_saida.conteudo if ultima_saida else "",
            }

    ano_mes = timezone.localdate().strftime("%Y-%m")
    with transaction.atomic():
        conversa = (
            ConversaWhatsapp.todos_orgaos.filter(orgao=orgao, telefone=tel)
            .exclude(estado=EstadoConversaWhatsapp.ENCERRADA)
            .order_by("-id")
            .first()
        )
        if conversa is None:
            conversa = ConversaWhatsapp.todos_orgaos.create(
                orgao=orgao,
                telefone=tel,
                estado=EstadoConversaWhatsapp.MENU,
                ano_mes=ano_mes,
                tipo_conversa=TipoConversaWhatsapp.SERVICO,
            )
            MensagemWhatsapp.todos_orgaos.create(
                orgao=orgao,
                conversa=conversa,
                direcao=DirecaoMensagemWhatsapp.ENTRADA,
                conteudo=msg_limpa,
                provedor_id=pid,
            )
            resposta = _registrar_saida(orgao, conversa, TEXTO_MENU)
            return {
                "duplicada": False,
                "conversa_id": conversa.id,
                "estado": conversa.estado,
                "resposta": resposta,
            }

        MensagemWhatsapp.todos_orgaos.create(
            orgao=orgao,
            conversa=conversa,
            direcao=DirecaoMensagemWhatsapp.ENTRADA,
            conteudo=msg_limpa,
            provedor_id=pid,
        )

        estado = conversa.estado
        resposta = ""
        ctx = dict(conversa.contexto or {})

        if estado == EstadoConversaWhatsapp.MENU:
            if msg_limpa == "1":
                conversa.estado = EstadoConversaWhatsapp.NOVA_TIPO
                resposta = (
                    "Informe o tipo da manifestação: reclamacao, denuncia, sugestao, elogio ou solicitacao."
                )
            elif msg_limpa == "2":
                conversa.estado = EstadoConversaWhatsapp.CONSULTAR_PROTOCOLO
                resposta = "Informe o número do protocolo (10 dígitos)."
            elif msg_limpa == "3":
                conversa.estado = EstadoConversaWhatsapp.DUVIDA
                resposta = "Digite sua dúvida para pesquisarmos na Carta de Serviços."
            elif msg_limpa == "4":
                conversa.estado = EstadoConversaWhatsapp.AGUARDANDO_HUMANO
                conversa.tipo_conversa = TipoConversaWhatsapp.ATENDIMENTO_HUMANO
                conversa.contexto = {}
                resposta = "Sua conversa foi transferida para nossa fila de atendimento humano."
            else:
                resposta = TEXTO_MENU

        elif estado == EstadoConversaWhatsapp.NOVA_TIPO:
            tipo = msg_limpa.lower()
            if tipo not in TipoManifestacao.values:
                tipo = TipoManifestacao.RECLAMACAO
            ctx["tipo"] = tipo
            conversa.contexto = ctx
            conversa.estado = EstadoConversaWhatsapp.NOVA_ASSUNTO
            resposta = "Informe o assunto da manifestação (ex.: Iluminação Pública, Saúde)."

        elif estado == EstadoConversaWhatsapp.NOVA_ASSUNTO:
            ctx["assunto_nome"] = msg_limpa or "Atendimento Geral"
            conversa.contexto = ctx
            conversa.estado = EstadoConversaWhatsapp.NOVA_DESCRICAO
            resposta = "Descreva seu relato de forma objetiva."

        elif estado == EstadoConversaWhatsapp.NOVA_DESCRICAO:
            assunto_nome = ctx.get("assunto_nome") or "Atendimento Geral"
            assunto = Assunto.todos_orgaos.filter(orgao=orgao, nome__iexact=assunto_nome).first()
            if assunto is None:
                assunto, _ = Assunto.todos_orgaos.get_or_create(
                    orgao=orgao, nome=assunto_nome[:150], defaults={"ativo": True}
                )
            tipo = ctx.get("tipo") or TipoManifestacao.RECLAMACAO
            fluxo = "lai" if tipo == TipoManifestacao.PEDIDO_INFORMACAO else "ouvidoria"
            reg = registrar_manifestacao(
                orgao=orgao,
                fluxo=fluxo,
                tipo=tipo,
                assunto=assunto,
                canal=CanalManifestacao.WHATSAPP,
                identificacao=ModoIdentificacao.ANONIMA,
                descricao=msg_limpa or "Registro pelo WhatsApp.",
            )
            conversa.manifestacao_ultima = reg.manifestacao
            conversa.estado = EstadoConversaWhatsapp.MENU
            conversa.contexto = {}
            resposta = (
                f"Manifestação registrada com sucesso!\n"
                f"Protocolo: {reg.protocolo}\n"
                f"Código de acesso: {reg.codigo_acesso}"
            )

        elif estado == EstadoConversaWhatsapp.CONSULTAR_PROTOCOLO:
            ctx["protocolo"] = msg_limpa
            conversa.contexto = ctx
            conversa.estado = EstadoConversaWhatsapp.CONSULTAR_CODIGO
            resposta = "Agora informe o código de acesso de 8 caracteres."

        elif estado == EstadoConversaWhatsapp.CONSULTAR_CODIGO:
            try:
                res = consultar_manifestacao_publica(orgao, ctx.get("protocolo", ""), msg_limpa)
                conversa.manifestacao_ultima = res["manifestacao"]
                resposta = (
                    f"Protocolo {res['manifestacao'].protocolo}\n"
                    f"Situação: {res['status_exibido']}\n"
                    f"Prazo: {res['prazo_final']:%d/%m/%Y}"
                )
            except ValidationError:
                resposta = "Protocolo ou código de acesso inválidos."
            conversa.estado = EstadoConversaWhatsapp.MENU
            conversa.contexto = {}

        elif estado == EstadoConversaWhatsapp.DUVIDA:
            achado = _buscar_resposta_carta(orgao, msg_limpa)
            if achado:
                conversa.estado = EstadoConversaWhatsapp.MENU
                conversa.contexto = {}
                resposta = achado
            else:
                conversa.estado = EstadoConversaWhatsapp.AGUARDANDO_HUMANO
                conversa.tipo_conversa = TipoConversaWhatsapp.ATENDIMENTO_HUMANO
                conversa.contexto = {}
                resposta = (
                    "Não encontrei essa resposta na Carta de Serviços. "
                    "Transferi sua conversa para um atendente humano."
                )

        elif estado in (EstadoConversaWhatsapp.AGUARDANDO_HUMANO, EstadoConversaWhatsapp.EM_ATENDIMENTO):
            resposta = "Mensagem recebida! Um atendente humano responderá em breve."

        else:
            conversa.estado = EstadoConversaWhatsapp.MENU
            resposta = TEXTO_MENU

        conversa.save(
            update_fields=[
                "estado",
                "contexto",
                "tipo_conversa",
                "manifestacao_ultima",
                "atualizada_em",
            ]
        )
        _registrar_saida(orgao, conversa, resposta)

    return {"duplicada": False, "conversa_id": conversa.id, "estado": conversa.estado, "resposta": resposta}


def responder_conversa_humana(
    orgao: Orgao, conversa_id: int, atendente: Pessoa, texto: str
) -> ConversaWhatsapp:
    """Envia resposta manual da equipe e coloca a conversa em atendimento humano (RF-WPP-03)."""
    texto_limpo = str(texto or "").strip()
    if not texto_limpo:
        raise ValidationError("Informe o texto da resposta.")
    conversa = ConversaWhatsapp.todos_orgaos.filter(orgao=orgao, id=conversa_id).first()
    if conversa is None:
        raise ValidationError("Conversa não encontrada neste órgão.")
    conversa.atendente = atendente
    conversa.estado = EstadoConversaWhatsapp.EM_ATENDIMENTO
    conversa.tipo_conversa = TipoConversaWhatsapp.ATENDIMENTO_HUMANO
    conversa.save(update_fields=["atendente", "estado", "tipo_conversa", "atualizada_em"])
    _registrar_saida(orgao, conversa, texto_limpo)
    return conversa


def encerrar_conversa_whatsapp(orgao: Orgao, conversa_id: int) -> ConversaWhatsapp:
    """Encerra a conversa e limpa o estado temporário contexto (Decisão 0006)."""
    conversa = ConversaWhatsapp.todos_orgaos.filter(orgao=orgao, id=conversa_id).first()
    if conversa is None:
        raise ValidationError("Conversa não encontrada neste órgão.")
    conversa.estado = EstadoConversaWhatsapp.ENCERRADA
    conversa.contexto = {}
    conversa.encerrada_em = timezone.now()
    conversa.save(update_fields=["estado", "contexto", "encerrada_em", "atualizada_em"])
    return conversa


def notificar_andamento_whatsapp(orgao: Orgao, manifestacao: Manifestacao, texto: str) -> bool:
    """Envia aviso ativo somente se whatsapp_avisos_ativos estiver ligado (RN-WPP-04)."""
    cfg = obter_configuracao_orgao(orgao)
    if not cfg.whatsapp_avisos_ativos:
        return False
    conversa = (
        ConversaWhatsapp.todos_orgaos.filter(orgao=orgao, manifestacao_ultima=manifestacao)
        .order_by("-id")
        .first()
    )
    if conversa is None:
        return False
    _registrar_saida(orgao, conversa, f"[{manifestacao.protocolo}] {texto}")
    return True


def contar_conversas_mes(orgao: Orgao, ano_mes: str | None = None) -> dict:
    """Conta conversas do órgão no mês por tipo de conversa (RF-WPP-05)."""
    comp = ano_mes or timezone.localdate().strftime("%Y-%m")
    qs = ConversaWhatsapp.todos_orgaos.filter(orgao=orgao, ano_mes=comp)
    por_tipo = {
        row["tipo_conversa"]: row["total"] for row in qs.values("tipo_conversa").annotate(total=Count("id"))
    }
    return {
        "ano_mes": comp,
        "total": sum(por_tipo.values()),
        "por_tipo": por_tipo,
    }
