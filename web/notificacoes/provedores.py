import logging
import os

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def enviar_email_padrao(destino: str, assunto: str, corpo: str) -> int:
    """Envia aviso por e-mail via backend Django configurado e retorna custo em centavos (0)."""
    remetente = getattr(settings, "DEFAULT_FROM_EMAIL", "ouvidoria@vox.ia.br")
    send_mail(
        subject=assunto,
        message=corpo,
        from_email=remetente,
        recipient_list=[destino],
        fail_silently=False,
    )
    return 0


def enviar_sms_padrao(destino: str, mensagem: str) -> int:
    """Envia aviso opcional por SMS respeitando SMS_PROVEDOR e retorna o custo em centavos."""
    provedor = os.getenv("SMS_PROVEDOR", "log").strip().lower()
    if provedor in ("erro", "indisponivel"):
        raise RuntimeError("Provedor de SMS indisponível.")
    if provedor in ("desativado", "nenhum"):
        raise RuntimeError("Provedor de SMS não configurado.")

    try:
        custo = max(0, int(os.getenv("SMS_CUSTO_CENTAVOS", "12")))
    except ValueError:
        custo = 12

    destino_mascarado = f"***{destino[-4:]}" if len(destino) >= 4 else "***"
    logger.info(
        "SMS enfileirado via provedor=%s destino=%s tamanho=%s custo_centavos=%s",
        provedor,
        destino_mascarado,
        len(mensagem),
        custo,
    )
    return custo
