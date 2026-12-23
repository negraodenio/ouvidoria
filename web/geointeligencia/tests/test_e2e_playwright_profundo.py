from decimal import Decimal

import pyotp
import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from playwright.sync_api import sync_playwright

from manifestacoes.models import TermoLgpdVersao, TipoVinculo, VinculoManifestacao
from manifestacoes.servicos import registrar_manifestacao
from nucleo.models import (
    UF,
    Assunto,
    DispositivoTotp,
    Lotacao,
    Municipio,
    Orgao,
    OrgaoConfiguracao,
    Pessoa,
    Regiao,
    TipoUnidade,
    Unidade,
)
from nucleo.permissoes import Papel


def _criar_auditor_pagina(pagina):
    erros_js: list[str] = []
    erros_console: list[str] = []
    erros_http: list[str] = []

    pagina.on("pageerror", lambda exc: erros_js.append(str(exc)))

    def _on_console(msg):
        if msg.type == "error":
            erros_console.append(msg.text)

    def _on_response(resp):
        if resp.status >= 400 and not resp.url.endswith("/favicon.ico"):
            erros_http.append(f"{resp.status} {resp.url}")

    pagina.on("console", _on_console)
    pagina.on("response", _on_response)
    return erros_js, erros_console, erros_http


def _criar_orgao_base(slug: str, cnpj: str, nome: str):
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome=nome,
        tipo="prefeitura",
        cnpj=cnpj,
        municipio=municipio,
        slug=slug,
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD teste.", ativo=True)
    unidade = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria Geral", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    regiao = Regiao.todos_orgaos.create(orgao=orgao, nome="Centro")
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação pública", unidade_padrao=unidade)
    return orgao, unidade, regiao, assunto


@pytest.mark.django_db(transaction=True)
def test_e2e_jornada_cidadao_desktop_e_mobile_sem_erro_csp(live_server):
    """E2E cidadão sob CSP estrito (desktop + mobile): portal, mapa, registro anônimo e consulta."""
    orgao, _unidade, regiao, assunto = _criar_orgao_base(
        "e2e-cidadao", "45454545000145", "Prefeitura E2E Cidadão"
    )
    registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=assunto,
        identificacao="anonima",
        descricao="Poste apagado próximo à praça central.",
        local_lat=Decimal("-23.550520"),
        local_lng=Decimal("-46.633308"),
        regiao=regiao,
    )

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            # Desktop 1280x800 — CSP estrito (bypass_csp=False)
            ctx_desk = navegador.new_context(viewport={"width": 1280, "height": 800})
            pag = ctx_desk.new_page()
            erros_js, erros_console, erros_http = _criar_auditor_pagina(pag)

            for rota in ("/", f"/{orgao.slug}/", f"/{orgao.slug}/mapa", f"/{orgao.slug}/nova"):
                pag.goto(f"{live_server.url}{rota}", wait_until="networkidle")

            pag.locator('input[name="tipo"][value="reclamacao"]').check()
            pag.locator('select[name="assunto"]').select_option(str(assunto.id))
            pag.locator('input[name="identificacao"][value="anonima"]').check()
            pag.locator('textarea[name="descricao"]').fill("Relato E2E de lâmpada queimada na avenida.")
            pag.get_by_role("button", name="Enviar manifestação").click()
            pag.wait_for_url("**/confirmacao**")

            dds = pag.locator("dl dd")
            protocolo = dds.nth(0).inner_text().strip()
            codigo_acesso = dds.nth(1).inner_text().strip()
            assert protocolo
            assert codigo_acesso

            pag.goto(f"{live_server.url}/{orgao.slug}/consultar", wait_until="networkidle")
            pag.locator('input[name="protocolo"]').fill(protocolo)
            pag.locator('input[name="codigo_acesso"]').fill(codigo_acesso)
            pag.get_by_role("button", name="Consultar").click()
            pag.wait_for_load_state("networkidle")
            assert protocolo in pag.content()
            ctx_desk.close()

            # Mobile 390x844 — CSP estrito
            ctx_mob = navegador.new_context(viewport={"width": 390, "height": 844})
            pag_mob = ctx_mob.new_page()
            ej_m, ec_m, eh_m = _criar_auditor_pagina(pag_mob)
            for rota in ("/", f"/{orgao.slug}/", f"/{orgao.slug}/mapa"):
                pag_mob.goto(f"{live_server.url}{rota}", wait_until="networkidle")
            ctx_mob.close()
        finally:
            navegador.close()

    assert erros_js == [], f"Erros JS desktop: {erros_js}"
    assert erros_console == [], f"Erros console/CSP desktop: {erros_console}"
    assert erros_http == [], f"Erros HTTP desktop: {erros_http}"
    assert ej_m == [], f"Erros JS mobile: {ej_m}"
    assert ec_m == [], f"Erros console/CSP mobile: {ec_m}"
    assert eh_m == [], f"Erros HTTP mobile: {eh_m}"


@pytest.mark.django_db(transaction=True)
def test_e2e_jornada_painel_totp_grafo_e_geo_sem_erro_csp(live_server):
    """E2E equipe sob CSP estrito: login, TOTP, fila, grafo Cytoscape e clusters SVG."""
    orgao, unidade, regiao, assunto = _criar_orgao_base(
        "e2e-painel", "56565656000156", "Prefeitura E2E Painel"
    )
    User = get_user_model()
    senha = "SenhaE2EForte@2026!"
    segredo = pyotp.random_base32()
    user = User.objects.create_user(username="ouv_e2e", email="ouv.e2e@exemplo.gov.br", password=senha)
    DispositivoTotp.objects.create(user=user, segredo=segredo, confirmado=True, confirmado_em=timezone.now())
    pessoa = Pessoa.objects.create(nome="Ouvidor E2E", email="ouv.e2e@exemplo.gov.br", user=user)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=pessoa, unidade=unidade, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    m1 = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=assunto,
        identificacao="anonima",
        descricao="Demanda E2E 1 georreferenciada.",
        local_lat=Decimal("-23.550520"),
        local_lng=Decimal("-46.633308"),
        regiao=regiao,
    ).manifestacao
    m2 = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=assunto,
        identificacao="anonima",
        descricao="Demanda E2E 2 vinculada à primeira.",
        local_lat=Decimal("-23.551200"),
        local_lng=Decimal("-46.634100"),
        regiao=regiao,
    ).manifestacao
    VinculoManifestacao.todos_orgaos.create(
        orgao=orgao,
        origem=m1,
        destino=m2,
        tipo=TipoVinculo.MESMO_FATO,
        justificativa="Vínculo de teste E2E.",
        criado_por=pessoa,
    )

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            ctx = navegador.new_context(viewport={"width": 1280, "height": 800})
            pag = ctx.new_page()
            erros_js, erros_console, erros_http = _criar_auditor_pagina(pag)

            pag.goto(f"{live_server.url}/login", wait_until="networkidle")
            pag.locator('input[name="identificador"]').fill("ouv.e2e@exemplo.gov.br")
            pag.locator('input[name="senha"]').fill(senha)
            pag.locator('input[name="orgao"]').fill(orgao.slug)
            pag.get_by_role("button", name="Entrar").click()
            pag.wait_for_url("**/totp/verificar**")

            codigo_totp = pyotp.TOTP(segredo).now()
            pag.locator('input[name="codigo"]').fill(codigo_totp)
            pag.get_by_role("button", name="Verificar acesso").click()
            pag.wait_for_url("**/painel/**")

            pag.goto(f"{live_server.url}/painel/fila", wait_until="networkidle")
            assert m1.protocolo in pag.content()

            pag.goto(f"{live_server.url}/painel/manifestacoes/{m1.id}", wait_until="networkidle")
            assert pag.locator("#grafo-vinculos").is_visible()

            pag.goto(f"{live_server.url}/painel/geo-inteligencia", wait_until="networkidle")
            assert pag.locator("#svg-mapa-clusters circle").count() >= 1
            ctx.close()
        finally:
            navegador.close()

    assert erros_js == [], f"Erros JS painel: {erros_js}"
    assert erros_console == [], f"Erros console/CSP painel: {erros_console}"
    assert erros_http == [], f"Erros HTTP painel: {erros_http}"
