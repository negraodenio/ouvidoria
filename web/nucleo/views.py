import logging

from django.conf import settings
from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from nucleo.forms import FormularioExemplo

logger = logging.getLogger(__name__)


@require_GET
def inicio(request):
    return render(request, "nucleo/inicio.html")


@require_GET
def health(request):
    """Verificação de saúde usada pelo Render e pelo monitor de disponibilidade. Não expõe dados."""
    try:
        with connection.cursor() as cur:
            cur.execute("select 1")
            cur.fetchone()
        banco = {"status": "ok", "motor": connection.vendor}
        return JsonResponse({"status": "ok", "versao": settings.APP_VERSION, "banco": banco})
    except Exception:  # noqa: BLE001
        # O detalhe vai só para o log: a mensagem do driver pode trazer host e usuário do banco (RF-PLA-01).
        logger.exception("health: falha ao conectar no banco")
        return JsonResponse({"status": "erro", "versao": settings.APP_VERSION, "banco": None}, status=503)


@require_GET
def componentes(request):
    """Catálogo da base visual (só em desenvolvimento ou para a equipe)."""
    if not (settings.DEBUG or request.user.is_staff):
        from django.http import Http404

        raise Http404
    form_erro = FormularioExemplo(data={"erro-nome": ""}, prefix="erro")
    form_erro.is_valid()
    return render(
        request, "nucleo/componentes.html", {"form_ok": FormularioExemplo(), "form_erro": form_erro}
    )
