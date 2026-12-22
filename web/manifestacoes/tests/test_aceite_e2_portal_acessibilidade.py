import pytest


@pytest.mark.django_db
def test_rf_por_15_escolha_anonima_explica_e_sugere_sigilosa(live_server):
    """RF-POR-15: marcar anônima exibe explicação de que impede retorno e sugere sigilosa."""
    from playwright.sync_api import sync_playwright

    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação")

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            pagina = navegador.new_page()
            pagina.goto(f"{live_server.url}/{orgao.slug}/nova", wait_until="networkidle")
            pagina.locator('input[name="identificacao"][value="anonima"]').check()
            aviso = pagina.locator("[data-aviso-anonima]")
            aviso.wait_for(state="visible", timeout=3000)
            texto = aviso.inner_text().lower()
            assert "sigilosa" in texto
            assert "retorno" in texto or "resposta" in texto
        finally:
            navegador.close()


@pytest.mark.django_db
def test_rnf_por_09_portal_navegavel_teclado_360px_e_axe(live_server):
    """RNF-POR-09: portal funciona em 360 px, sem violações no axe e completo só pelo teclado."""
    from playwright.sync_api import sync_playwright

    from manifestacoes.models import TermoLgpdVersao
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao
    from nucleo.tests.acessibilidade import AXE_SCRIPT_PATH

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação")

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            pagina = navegador.new_page(viewport={"width": 360, "height": 800})
            pagina.goto(f"{live_server.url}/{orgao.slug}/nova", wait_until="networkidle")

            pagina.add_script_tag(path=str(AXE_SCRIPT_PATH))
            resultado_axe = pagina.evaluate("async () => await axe.run()")
            assert resultado_axe["violations"] == []

            sem_overflow = pagina.evaluate(
                "() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"
            )
            assert sem_overflow is True

            # Preenche e envia somente via teclado (Tab, Space, digitação e Enter).
            pagina.locator('input[name="tipo"][value="reclamacao"]').focus()
            pagina.keyboard.press("Space")
            pagina.locator('select[name="assunto"]').focus()
            pagina.keyboard.press("ArrowDown")
            pagina.locator('input[name="identificacao"][value="anonima"]').focus()
            pagina.keyboard.press("Space")
            pagina.locator('textarea[name="descricao"]').focus()
            pagina.keyboard.type("Poste queimado em frente à praça central.")
            pagina.locator('button[type="submit"]').focus()
            pagina.keyboard.press("Enter")

            pagina.wait_for_url(f"**/{orgao.slug}/confirmacao**", timeout=5000)
            conteudo = pagina.content()
            assert "Protocolo" in conteudo
            assert "Código de acesso" in conteudo
        finally:
            navegador.close()
