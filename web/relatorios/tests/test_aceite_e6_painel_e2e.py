import pytest


@pytest.mark.django_db
def test_e6_painel_relatorios_ponta_a_ponta_e_axe(live_server):
    """E6 E2E: gestor e ouvidor acessam painel de relatórios, salvam filtro, baixam anual e axe limpo."""
    from playwright.sync_api import sync_playwright

    from nucleo.tests.acessibilidade import AXE_SCRIPT_PATH
    from relatorios.models import PainelSalvo
    from relatorios.tests.test_aceite_e6_relatorios import _client_autenticado, _montar_cenario_vila_esperanca

    ctx = _montar_cenario_vila_esperanca()
    orgao = ctx["orgao"]
    c_gestor = _client_autenticado(ctx["u_gestor"], orgao)
    c_ouv = _client_autenticado(ctx["u_ouv"], orgao, com_totp=True)

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            ctx_nav = navegador.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
            ctx_nav.add_cookies(
                [
                    {
                        "name": "sessionid",
                        "value": c_gestor.cookies["sessionid"].value,
                        "domain": "localhost",
                        "path": "/",
                    }
                ]
            )
            pag = ctx_nav.new_page()
            pag.goto(f"{live_server.url}/painel/relatorios", wait_until="networkidle")
            pag.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pag.evaluate("async () => (await axe.run()).violations") == []
            assert "Prefeitura de Vila Esperança" in pag.content()

            # Salva filtro parametrizado no painel
            pag.fill('form[data-form-painel-salvo] input[name="nome"]', "Monitor Iluminação")
            pag.select_option('form[data-form-painel-salvo] select[name="tipo"]', "reclamacao")
            pag.click('form[data-form-painel-salvo] button[type="submit"]')
            pag.wait_for_load_state("networkidle")
            assert "Monitor Iluminação" in pag.content()

            # Download do relatório anual em 1 clique
            with pag.expect_download() as download_info:
                pag.click("a[data-relatorio-anual-pdf]")
            download = download_info.value
            assert download.suggested_filename.endswith(".pdf")

            # Ouvidor também acessa o painel sem erros
            ctx_ouv = navegador.new_context(viewport={"width": 1280, "height": 900})
            ctx_ouv.add_cookies(
                [
                    {
                        "name": "sessionid",
                        "value": c_ouv.cookies["sessionid"].value,
                        "domain": "localhost",
                        "path": "/",
                    }
                ]
            )
            pag_ouv = ctx_ouv.new_page()
            resp_ouv = pag_ouv.goto(f"{live_server.url}/painel/relatorios", wait_until="networkidle")
            assert resp_ouv is not None and resp_ouv.status == 200
        finally:
            navegador.close()

    assert PainelSalvo.todos_orgaos.filter(orgao=orgao, nome="Monitor Iluminação").exists()
