import hashlib
import hmac
import logging
import os

logger = logging.getLogger(__name__)


def validar_assinatura_webhook(corpo_bytes: bytes, assinatura_header: str) -> bool:
    """Valida HMAC-SHA256 obrigatório do webhook WhatsApp (RNF-WPP-01)."""
    segredo = os.getenv("WHATSAPP_WEBHOOK_SECRET", "").strip()
    if not segredo:
        return False
    cabecalho = str(assinatura_header or "").strip()
    if not cabecalho.startswith("sha256="):
        return False
    esperada = "sha256=" + hmac.new(segredo.encode(), corpo_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(cabecalho, esperada)


def enviar_mensagem_bsp(telefone: str, texto: str) -> None:
    """Despacha mensagem de saída pelo provedor BSP configurado (log em desenvolvimento)."""
    provedor = os.getenv("WHATSAPP_PROVEDOR", "log").strip().lower()
    if provedor == "erro":
        raise RuntimeError("Provedor WhatsApp indisponível.")
    tel_mascarado = f"***{telefone[-4:]}" if len(telefone) >= 4 else "***"
    logger.info("WhatsApp saída provedor=%s destino=%s tamanho=%s", provedor, tel_mascarado, len(texto))
