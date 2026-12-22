import time

import pytest
from django.core.management import call_command
from django.test import Client
from django.utils import timezone


@pytest.mark.django_db
def test_e9_seed_vila_esperanca_desempenho_e_painel_migracao_e2e(live_server):
    """E9 PoC: seed Vila Esperança (12 setores, 40 assuntos, 300/6m), desempenho e painel axe."""
    from django.contrib.auth import get_user_model
    from playwright.sync_api import sync_playwright

    from manifestacoes.models import Manifestacao
    from nucleo.models import Assunto, DispositivoTotp, Orgao, Unidade
    from nucleo.tests.acessibilidade import AXE_SCRIPT_PATH
    from relatorios.servicos_analiticos import calcular_indicadores_painel

    call_command("seed_vila_esperanca")
    # Idempotência do seed
    call_command("seed_vila_esperanca")

    orgao = Orgao.todos_orgaos.get(slug="vila-esperanca")
    assert Unidade.todos_orgaos.filter(orgao=orgao).count() >= 12
    assert Assunto.todos_orgaos.filter(orgao=orgao).count() >= 40
    total_manifs = Manifestacao.todos_orgaos.filter(orgao=orgao).count()
    assert total_manifs >= 300

    # Histórico distribuído em ~6 meses e indicadores sincronizados em analitico
    mais_antiga = Manifestacao.todos_orgaos.filter(orgao=orgao).order_by("criado_em").first()
    mais_nova = Manifestacao.todos_orgaos.filter(orgao=orgao).order_by("-criado_em").first()
    assert (mais_nova.criado_em.date() - mais_antiga.criado_em.date()).days >= 140
    indicadores = calcular_indicadores_painel(orgao, {"periodo_dias": 365})
    assert indicadores["resumo"]["total"] == total_manifs

    User = get_user_model()
    u_admin = User.objects.get(username="admin_ve")
    if not DispositivoTotp.objects.filter(user=u_admin, confirmado=True).exists():
        DispositivoTotp.objects.create(
            user=u_admin, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
        )

    c_admin = Client()
    c_admin.force_login(u_admin)
    s = c_admin.session
    s["orgao_id"] = orgao.id
    s["totp_verificado"] = True
    s["ultimo_acesso_ts"] = timezone.now().timestamp()
    s.save()

    # RNF-CON-05: fila e detalhe abaixo de 2 segundos com 300 manifestações
    t0 = time.monotonic()
    r_fila = c_admin.get("/painel/fila")
    t_fila = time.monotonic() - t0
    assert r_fila.status_code == 200
    assert t_fila < 2.0

    t1 = time.monotonic()
    r_det = c_admin.get(f"/painel/manifestacoes/{mais_nova.id}")
    t_det = time.monotonic() - t1
    assert r_det.status_code == 200
    assert t_det < 2.0

    # E2E Playwright em /painel/migracao com axe-core limpo e importação CSV com linha recusada
    csv_bytes = (
        "data;tipo;assunto;descricao\n"
        "2026-03-01;elogio;Iluminação Pública;Importada pela interface web.\n"
        ";reclamacao;Iluminação Pública;Sem data via interface.\n"
    ).encode()

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            ctx = navegador.new_context(viewport={"width": 1280, "height": 900})
            ctx.add_cookies(
                [
                    {
                        "name": "sessionid",
                        "value": c_admin.cookies["sessionid"].value,
                        "domain": "localhost",
                        "path": "/",
                    }
                ]
            )
            pag = ctx.new_page()
            pag.goto(f"{live_server.url}/painel/migracao", wait_until="networkidle")
            pag.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pag.evaluate("async () => (await axe.run()).violations") == []

            pag.set_input_files(
                'form[data-form-importar-csv] input[type="file"]',
                {"name": "importacao_e2e.csv", "mimeType": "text/csv", "buffer": csv_bytes},
            )
            pag.click('form[data-form-importar-csv] button[type="submit"]')
            pag.wait_for_load_state("networkidle")
            assert "importacao_e2e.csv" in pag.content()
            assert pag.locator("[data-lista-recusadas]").count() == 1
        finally:
            navegador.close()
