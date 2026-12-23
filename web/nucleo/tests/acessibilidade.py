from pathlib import Path

from django.conf import settings
from playwright.sync_api import sync_playwright

AXE_SCRIPT_PATH = Path(settings.BASE_DIR) / "node_modules" / "axe-core" / "axe.min.js"


def auditar_axe(url: str) -> dict:
    """Executa axe-core em Chromium headless na URL informada e retorna o relatório completo."""
    if not AXE_SCRIPT_PATH.exists():
        raise FileNotFoundError(
            f"axe-core não encontrado em {AXE_SCRIPT_PATH}. Execute 'npm install' em web/."
        )

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        contexto = navegador.new_context(bypass_csp=True)
        try:
            pagina = contexto.new_page()
            pagina.goto(url, wait_until="networkidle")
            pagina.add_script_tag(path=str(AXE_SCRIPT_PATH))
            return pagina.evaluate("async () => await axe.run()")
        finally:
            contexto.close()
            navegador.close()
