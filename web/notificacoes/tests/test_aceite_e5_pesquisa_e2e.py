import pytest


@pytest.mark.django_db
def test_e5_pesquisa_e_painel_notificacoes_ponta_a_ponta_e_axe(live_server):
    """E5 E2E: pesquisa de satisfação (360px), reabertura bloqueada e painel de notificações (axe limpo)."""
    from django.contrib.auth import get_user_model
    from django.test import Client
    from django.utils import timezone
    from playwright.sync_api import sync_playwright

    from manifestacoes.models import TermoLgpdVersao
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from notificacoes.models import EventoNotificacao, TemplateNotificacao
    from nucleo.models import (
        UF,
        Assunto,
        DispositivoTotp,
        Lotacao,
        Municipio,
        Orgao,
        OrgaoConfiguracao,
        Pessoa,
        TipoUnidade,
        Unidade,
    )
    from nucleo.permissoes import Papel
    from nucleo.tests.acessibilidade import AXE_SCRIPT_PATH

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura E5 E2E",
        tipo="prefeitura",
        cnpj="88776655000133",
        municipio=municipio,
        slug="pref-e5-e2e",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Zeladoria")

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username="ouv_e5_e2e", email="ouv.e5.e2e@exemplo.gov.br", password="SenhaForte!2026"
    )
    DispositivoTotp.objects.create(
        user=u_ouv, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor E5", email="ouv.e5.e2e@exemplo.gov.br", user=u_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    reg = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=assunto,
        identificacao="identificada",
        descricao="Buraco na calçada em frente ao posto.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Marina Costa",
            "cpf": "52998224725",
            "email": "marina@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    res = executar_acao(
        orgao,
        reg.manifestacao,
        u_ouv,
        "responder_conclusiva",
        {"texto": "Calçada reparada pela equipe de manutenção."},
    )
    token = res["pesquisa_token"]

    c_ouv = Client()
    c_ouv.force_login(u_ouv)
    s_ouv = c_ouv.session
    s_ouv["orgao_id"] = orgao.id
    s_ouv["totp_verificado"] = True
    s_ouv["ultimo_acesso_ts"] = timezone.now().timestamp()
    s_ouv.save()

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            # 1. Cidadão abre pesquisa no portal em 360px, valida axe-core e envia avaliação única
            pag_cid = navegador.new_page(viewport={"width": 360, "height": 800})
            url_pesquisa = f"{live_server.url}/{orgao.slug}/pesquisa/{token}"
            pag_cid.goto(url_pesquisa, wait_until="networkidle")
            pag_cid.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pag_cid.evaluate("async () => (await axe.run()).violations") == []

            pag_cid.select_option('select[name="nota"]', "5")
            pag_cid.select_option('select[name="resolvido"]', "sim")
            pag_cid.fill('textarea[name="comentario"]', "Problema resolvido dentro do prazo.")
            pag_cid.click('form[data-form-pesquisa] button[type="submit"]')
            pag_cid.wait_for_load_state("networkidle")

            assert pag_cid.locator("[data-pesquisa-respondida]").count() == 1
            assert pag_cid.locator("form[data-form-pesquisa]").count() == 0
            assert "Problema resolvido dentro do prazo." in pag_cid.content()

            # Reabrir link no navegador mantém avaliação salva sem formulário e com axe limpo
            pag_cid.goto(url_pesquisa, wait_until="networkidle")
            pag_cid.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pag_cid.evaluate("async () => (await axe.run()).violations") == []
            assert pag_cid.locator("form[data-form-pesquisa]").count() == 0
            assert "Problema resolvido dentro do prazo." in pag_cid.content()

            # 2. Ouvidor acessa /painel/notificacoes em 1280px, valida axe-core e customiza template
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
            pag_ouv.goto(f"{live_server.url}/painel/notificacoes", wait_until="networkidle")
            pag_ouv.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pag_ouv.evaluate("async () => (await axe.run()).violations") == []

            pag_ouv.select_option(
                'form[data-form-template] select[name="evento"]',
                EventoNotificacao.RESPOSTA_CONCLUSIVA,
            )
            pag_ouv.select_option('form[data-form-template] select[name="canal"]', "email")
            pag_ouv.fill(
                'form[data-form-template] input[name="assunto"]',
                "[{orgao}] Resposta final {protocolo}",
            )
            pag_ouv.fill(
                'form[data-form-template] textarea[name="corpo"]',
                "Prezado(a) {nome}, confira {link_protocolo} e avalie em {link_pesquisa}.",
            )
            pag_ouv.click('form[data-form-template] button[type="submit"]')
            pag_ouv.wait_for_load_state("networkidle")
            assert "[{orgao}] Resposta final {protocolo}" in pag_ouv.content()
        finally:
            navegador.close()

    tpl = TemplateNotificacao.todos_orgaos.get(
        orgao=orgao, evento=EventoNotificacao.RESPOSTA_CONCLUSIVA, canal="email"
    )
    assert tpl.assunto == "[{orgao}] Resposta final {protocolo}"
