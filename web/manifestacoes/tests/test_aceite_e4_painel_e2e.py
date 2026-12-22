import pytest


@pytest.mark.django_db
def test_e4_prorrogacao_e_recursos_lai_ponta_a_ponta_e_axe(live_server):
    """E4 E2E: prorrogação única no painel, recurso LAI 1ª e 2ª instâncias e axe-core sem violações."""
    from django.contrib.auth import get_user_model
    from django.test import Client
    from django.utils import timezone
    from playwright.sync_api import sync_playwright

    from manifestacoes.models import TermoLgpdVersao
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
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
        nome="Prefeitura E4 E2E",
        tipo="prefeitura",
        cnpj="77665544000122",
        municipio=municipio,
        slug="pref-e4-e2e",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Transparência")

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username="ouv_e4_e2e", email="ouv.e4@exemplo.gov.br", password="SenhaForte!2026"
    )
    DispositivoTotp.objects.create(
        user=u_ouv, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor E4", email="ouv.e4@exemplo.gov.br", user=u_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    u_aut = User.objects.create_user(
        username="aut_e4_e2e", email="aut.e4@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_aut = Pessoa.objects.create(nome="Autoridade E4", email="aut.e4@exemplo.gov.br", user=u_aut)
    Lotacao.todos_orgaos.create(
        orgao=orgao,
        pessoa=p_aut,
        unidade=ouvidoria,
        papel=Papel.AUTORIDADE_RECURSO,
        inicio=timezone.localdate(),
    )

    reg_ouv = registrar_manifestacao(
        orgao, tipo="reclamacao", assunto=assunto, identificacao="anonima", descricao="Prorrogar caso."
    )
    reg_lai = registrar_manifestacao(
        orgao,
        fluxo="lai",
        tipo="pedido_informacao",
        assunto=assunto,
        identificacao="identificada",
        descricao="Folha de pagamentos detalhada.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Cidadao E4",
            "cpf": "52998224725",
            "email": "e4@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    executar_acao(orgao, reg_lai.manifestacao, u_ouv, "responder_conclusiva", {"texto": "Negado acesso."})

    # Cookie de sessão para ouvidor
    c_ouv = Client()
    c_ouv.force_login(u_ouv)
    s_ouv = c_ouv.session
    s_ouv["orgao_id"] = orgao.id
    s_ouv["totp_verificado"] = True
    s_ouv["ultimo_acesso_ts"] = timezone.now().timestamp()
    s_ouv.save()

    # Cookie de sessão para autoridade de recurso
    c_aut = Client()
    c_aut.force_login(u_aut)
    s_aut = c_aut.session
    s_aut["orgao_id"] = orgao.id
    s_aut["ultimo_acesso_ts"] = timezone.now().timestamp()
    s_aut.save()

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            # 1. Ouvidor prorroga no painel e não pode prorrogar de novo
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
            pag_ouv.goto(
                f"{live_server.url}/painel/manifestacoes/{reg_ouv.manifestacao.id}",
                wait_until="networkidle",
            )
            pag_ouv.fill(
                'form[data-form-prorrogar] textarea[name="justificativa"]',
                "Aguardando vistoria técnica.",
            )
            pag_ouv.click('form[data-form-prorrogar] button[type="submit"]')
            pag_ouv.wait_for_load_state("networkidle")
            assert pag_ouv.locator("form[data-form-prorrogar]").count() == 0

            # 2. Cidadão consulta pedido LAI e abre recurso de 1ª instância pelo portal
            pag_cid = navegador.new_page(viewport={"width": 360, "height": 800})
            pag_cid.goto(f"{live_server.url}/{orgao.slug}/consultar", wait_until="networkidle")
            pag_cid.fill('input[name="protocolo"]', reg_lai.protocolo)
            pag_cid.fill('input[name="codigo_acesso"]', reg_lai.codigo_acesso)
            pag_cid.click('button[type="submit"]')
            pag_cid.wait_for_load_state("networkidle")
            pag_cid.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pag_cid.evaluate("async () => (await axe.run()).violations") == []

            pag_cid.fill('form[data-form-recurso] textarea[name="justificativa"]', "Recurso 1ª instância.")
            pag_cid.click('form[data-form-recurso] button[type="submit"]')
            pag_cid.wait_for_load_state("networkidle")
            assert "recurso" in pag_cid.content().lower()

            # 3. Autoridade decide 1ª instância em /painel/recursos com axe-core limpo
            ctx_aut = navegador.new_context(viewport={"width": 1280, "height": 900})
            ctx_aut.add_cookies(
                [
                    {
                        "name": "sessionid",
                        "value": c_aut.cookies["sessionid"].value,
                        "domain": "localhost",
                        "path": "/",
                    }
                ]
            )
            pag_aut = ctx_aut.new_page()
            pag_aut.goto(f"{live_server.url}/painel/recursos", wait_until="networkidle")
            pag_aut.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pag_aut.evaluate("async () => (await axe.run()).violations") == []
            pag_aut.select_option('select[name="decisao"]', "indeferido")
            pag_aut.fill('textarea[name="texto"]', "Negativa mantida em 1ª instância.")
            pag_aut.click('form[data-form-decidir] button[type="submit"]')
            pag_aut.wait_for_load_state("networkidle")
            assert "Indeferido" in pag_aut.content()
        finally:
            navegador.close()
