import json
import os
from datetime import timedelta
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.core.exceptions import ValidationError
from django.utils import timezone

from manifestacoes.models import LimiteRequisicaoIp

LIMITE_REQUISICOES_JANELA = 20
JANELA_MINUTOS = 10


class LimiteRequisicoesExcedido(ValidationError):
    """Lançada quando um IP ultrapassa o teto de requisições na janela móvel (RNF-POR-08)."""


def verificar_e_registrar_limite_ip(
    ip: str | None,
    escopo: str = "registro_publico",
    limite: int = LIMITE_REQUISICOES_JANELA,
    janela_minutos: int = JANELA_MINUTOS,
) -> None:
    """Garante no máximo 20 registros por IP a cada 10 minutos (RNF-POR-08)."""
    ip_limpo = str(ip or "127.0.0.1").strip()
    corte = timezone.now() - timedelta(minutes=janela_minutos)
    recentes = LimiteRequisicaoIp.objects.filter(
        ip=ip_limpo,
        escopo=escopo,
        criado_em__gte=corte,
    ).count()
    if recentes >= limite:
        raise LimiteRequisicoesExcedido(
            "Muitas solicitações recebidas deste endereço em pouco tempo. "
            "Aguarde alguns minutos e tente novamente."
        )
    LimiteRequisicaoIp.objects.create(ip=ip_limpo, escopo=escopo)


def validar_captcha(token: str, ip: str | None = None) -> None:
    """Valida desafio anti-automação quando configurado via variável de ambiente (RNF-POR-08)."""
    provedor = os.environ.get("CAPTCHA_PROVEDOR", "nenhum").strip().lower()
    if provedor in ("", "nenhum"):
        if str(token or "").strip().lower() == "invalido":
            raise ValidationError("Verificação anti-robô inválida.")
        return

    segredo = os.environ.get("CAPTCHA_SECRET_KEY", "").strip()
    if not token or not segredo:
        raise ValidationError("Complete a verificação anti-robô antes de enviar.")

    endpoint = (
        "https://challenges.cloudflare.com/turnstile/v0/siteverify"
        if provedor == "turnstile"
        else "https://api.hcaptcha.com/siteverify"
    )
    corpo = urlencode({"secret": segredo, "response": token, "remoteip": ip or ""}).encode("utf-8")
    req = Request(endpoint, data=corpo, method="POST")
    try:
        with urlopen(req, timeout=5.0) as resp:  # noqa: S310
            dados = json.loads(resp.read().decode("utf-8"))
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ValidationError("Não foi possível validar o captcha no momento.") from exc

    if not dados.get("success"):
        raise ValidationError("Falha na verificação anti-robô. Tente novamente.")
