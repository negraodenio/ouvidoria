import ipaddress
import os

from django.conf import settings
from django.contrib.auth import logout
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.utils import timezone

from nucleo.contexto import contexto_requisicao
from nucleo.models import OrgaoConfiguracao
from nucleo.servicos_acesso import usuario_possui_totp_confirmado


def extrair_ip_cliente(request) -> str | None:
    """Extrai e valida o IP de origem da requisição HTTP para auditoria."""
    encaminhado = request.META.get("HTTP_X_FORWARDED_FOR", "")
    candidato = encaminhado.split(",")[0].strip() if encaminhado else request.META.get("REMOTE_ADDR", "")
    if not candidato:
        return None
    try:
        return str(ipaddress.ip_address(candidato))
    except ValueError:
        return None


class SegurancaHeadersEAdminMiddleware:
    """Aplica CSP e Permissions-Policy nas respostas e protege /admin/ com 2FA em produção."""

    CSP_PADRAO = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: blob:; "
        "font-src 'self' data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )
    PERMISSIONS_POLICY_PADRAO = "geolocation=(self), microphone=(self), camera=(), payment=()"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith("/admin/"):
            if os.environ.get("ADMIN_ENABLED", "1").strip() == "0":
                return HttpResponseForbidden("Painel administrativo desabilitado neste ambiente.")
            if (
                not settings.DEBUG
                and hasattr(request, "user")
                and request.user.is_authenticated
                and not request.session.get("totp_verificado")
            ):
                if usuario_possui_totp_confirmado(request.user):
                    request.session["totp_pendente_user_id"] = request.user.id
                    return redirect("totp_verificar")
                request.session["totp_configurar_user_id"] = request.user.id
                return redirect("totp_configurar")

        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", self.CSP_PADRAO)
        response.setdefault("Permissions-Policy", self.PERMISSIONS_POLICY_PADRAO)
        return response


class OrgaoMiddleware:
    """Propaga órgão da sessão, usuário autenticado e IP para o contexto da requisição e Postgres."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        orgao_id = request.session.get("orgao_id") if hasattr(request, "session") else None
        user_id = request.user.id if hasattr(request, "user") and request.user.is_authenticated else None
        ip = extrair_ip_cliente(request)

        if orgao_id is None and user_id is None:
            return self.get_response(request)

        with contexto_requisicao(orgao_id=orgao_id, user_id=user_id, ip=ip):
            return self.get_response(request)


class InatividadeMiddleware:
    """Encerra a sessão do painel quando o tempo de inatividade do órgão é excedido (RF-ACE-06)."""

    PREFIXOS_ISENTOS = ("/login", "/logout", "/health", "/redefinir-senha", "/static/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            hasattr(request, "user")
            and request.user.is_authenticated
            and not request.path.startswith(self.PREFIXOS_ISENTOS)
        ):
            orgao_id = request.session.get("orgao_id") if hasattr(request, "session") else None
            limite_minutos = 30
            if orgao_id is not None:
                limite_cfg = (
                    OrgaoConfiguracao.todos_orgaos.filter(orgao_id=orgao_id)
                    .values_list("tempo_inatividade_minutos", flat=True)
                    .first()
                )
                if limite_cfg:
                    limite_minutos = int(limite_cfg)

            agora_ts = timezone.now().timestamp()
            ultimo_ts = request.session.get("ultimo_acesso_ts")
            if ultimo_ts is not None and (agora_ts - float(ultimo_ts)) > limite_minutos * 60:
                logout(request)
                return redirect("login")

            request.session["ultimo_acesso_ts"] = agora_ts

        return self.get_response(request)
