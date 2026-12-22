import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from manifestacoes.painel_comum import construir_contexto_painel, exigir_contexto_painel
from nucleo.contexto import contexto_orgao
from nucleo.middleware import extrair_ip_cliente
from nucleo.models import AcaoAuditoria, Auditoria, Orgao
from nucleo.permissoes import pode_executar
from whatsapp.models import ConversaWhatsapp, EstadoConversaWhatsapp
from whatsapp.provedores import validar_assinatura_webhook
from whatsapp.servicos_conversa import (
    contar_conversas_mes,
    encerrar_conversa_whatsapp,
    processar_mensagem_entrada,
    responder_conversa_humana,
)


@csrf_exempt
@require_POST
def webhook_whatsapp(request, slug: str = ""):
    """Recebe mensagens do BSP validando assinatura HMAC obrigatória (RNF-WPP-01)."""
    corpo_bytes = request.body or b""
    try:
        dados = json.loads(corpo_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        dados = {}
    if not isinstance(dados, dict):
        dados = {}

    orgao_slug = str(slug or dados.get("orgao_slug") or "").strip()
    orgao = Orgao.todos_orgaos.filter(slug=orgao_slug, ativo=True).first() if orgao_slug else None

    assinatura = request.META.get("HTTP_X_HUB_SIGNATURE_256", "")
    if not validar_assinatura_webhook(corpo_bytes, assinatura):
        Auditoria.todos_orgaos.create(
            orgao=orgao,
            acao=AcaoAuditoria.ACESSO_NEGADO,
            entidade="webhook_whatsapp",
            entidade_id=str(dados.get("provedor_id") or "")[:64],
            ip=extrair_ip_cliente(request),
        )
        return JsonResponse({"erro": "Assinatura do webhook inválida ou ausente."}, status=403)

    if orgao is None:
        return JsonResponse({"erro": "Órgão não encontrado."}, status=404)

    try:
        resultado = processar_mensagem_entrada(
            orgao=orgao,
            telefone=dados.get("telefone", ""),
            texto=dados.get("texto", ""),
            provedor_id=dados.get("provedor_id", ""),
        )
    except ValidationError as exc:
        return JsonResponse({"erro": "; ".join(exc.messages)}, status=400)

    return JsonResponse(resultado)


@require_http_methods(["GET", "POST"])
def painel_whatsapp(request):
    """Fila de atendimento humano e contagem mensal de conversas WhatsApp (RF-WPP-03, RF-WPP-05)."""
    ctx_ator, redir = exigir_contexto_painel(request)
    if redir is not None:
        return redir

    orgao = ctx_ator["orgao"]
    papeis = ctx_ator["papeis"]
    if not any(
        pode_executar(p, "responder_cidadao") or pode_executar(p, "visualizar_todas_manifestacoes")
        for p in papeis
    ):
        raise PermissionDenied("Seu perfil não possui acesso à fila do WhatsApp.")

    sucesso = ""
    erro = ""
    if request.method == "POST":
        acao = str(request.POST.get("acao") or "responder").strip()
        try:
            conversa_id = int(request.POST.get("conversa_id") or 0)
            if acao == "encerrar":
                encerrar_conversa_whatsapp(orgao, conversa_id)
                sucesso = "Conversa encerrada com sucesso."
            else:
                responder_conversa_humana(
                    orgao, conversa_id, ctx_ator["pessoa"], request.POST.get("resposta", "")
                )
                sucesso = "Resposta enviada ao cidadão pelo WhatsApp."
        except (ValueError, ValidationError) as exc:
            erro = "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)

    ano_mes = str(request.GET.get("ano_mes") or timezone.localdate().strftime("%Y-%m")).strip()
    with contexto_orgao(orgao.id):
        conversas = list(
            ConversaWhatsapp.objects.prefetch_related("mensagens")
            .filter(
                estado__in=[
                    EstadoConversaWhatsapp.AGUARDANDO_HUMANO,
                    EstadoConversaWhatsapp.EM_ATENDIMENTO,
                ]
            )
            .order_by("estado", "-atualizada_em")
        )
        contagem = contar_conversas_mes(orgao, ano_mes)

    ctx_painel = construir_contexto_painel(ctx_ator, pagina_ativa="whatsapp")
    return render(
        request,
        "whatsapp/painel_whatsapp.html",
        {
            **ctx_painel,
            "conversas": conversas,
            "contagem": contagem,
            "sucesso": sucesso,
            "erro": erro,
        },
    )
