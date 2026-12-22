import ipaddress

from django.contrib.auth import logout
from django.shortcuts import redirect
from django.utils import timezone

from nucleo.contexto import contexto_requisicao
from nucleo.models import OrgaoConfiguracao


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
