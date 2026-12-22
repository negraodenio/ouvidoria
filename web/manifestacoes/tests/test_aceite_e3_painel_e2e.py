import pytest


@pytest.mark.django_db
def test_e3_painel_tramitacao_ponta_a_ponta_e_axe(live_server):
    """E3 E2E: ciclo completo Ouvidoria -> Obras -> Ente externo (link único) -> Ouvidoria e axe-core."""
    from django.contrib.auth import get_user_model
    from django.test import Client
    from django.utils import timezone
    from playwright.sync_api import sync_playwright

    from manifestacoes.models import ResultadoParecer, TermoLgpdVersao
    from manifestacoes.servicos import consultar_manifestacao_publica, registrar_manifestacao
    from manifestacoes.servicos_tramitacao import encaminhar_manifestacao, reencaminhar_encaminhamento
    from nucleo.models import (
        UF,
        Assunto,
        DispositivoTotp,
        EstadoInterno,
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
        nome="Prefeitura Vila Esperança",
        tipo="prefeitura",
        cnpj="55555555000155",
        municipio=municipio,
        slug="vila-esperanca-e3",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, prazo_setor_dias=15)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)

    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria Geral", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    obras = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Obras", sigla="OBR", tipo=TipoUnidade.INTERNA, unidade_pai=ouvidoria
    )
    energia = Unidade.todos_orgaos.create(
        orgao=orgao,
        nome="Companhia Elétrica",
        sigla="CEL",
        tipo=TipoUnidade.EXTERNA,
        natureza="concessionaria",
        email="cel@exemplo.com",
    )
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação Pública")

    User = get_user_model()
    user_ouv = User.objects.create_user(
        username="ouvidor_e2e", email="ouvidor.e2e@exemplo.gov.br", password="SenhaForte!2026"
    )
    DispositivoTotp.objects.create(
        user=user_ouv, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    p_ouv = Pessoa.objects.create(nome="Ana Ouvidora", email="ouvidor.e2e@exemplo.gov.br", user=user_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    user_obras = User.objects.create_user(
        username="carlos_obras", email="carlos.obras@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_obras = Pessoa.objects.create(nome="Carlos Obras", email="carlos.obras@exemplo.gov.br", user=user_obras)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_obras, unidade=obras, papel=Papel.RESPONDENTE, inicio=timezone.localdate()
    )

    reg = registrar_manifestacao(
        orgao,
        tipo="reclamacao",
        assunto=assunto,
        identificacao="sigilosa",
        descricao="Poste sem energia e fios soltos na praça.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Mariana Sigilosa",
            "cpf": "52998224725",
            "email": "mariana@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    enc_obras = encaminhar_manifestacao(
        orgao,
        reg.manifestacao,
        p_ouv,
        destinos=[{"unidade": obras, "pessoa": p_obras}],
        despacho="Avaliar manutenção.",
    )["encaminhamentos"][0]
    enc_ext = reencaminhar_encaminhamento(
        orgao,
        enc_obras,
        de_pessoa=p_obras,
        para_unidade=energia,
        despacho="Rede primária pertence à concessionária.",
    )
    from manifestacoes.servicos_tramitacao import gerar_link_acesso_externo

    token_ext = gerar_link_acesso_externo(orgao, enc_ext)["token"]

    # Autentica sessão para testar painel via Playwright e verifica axe-core
    c_http = Client()
    c_http.force_login(user_ouv)
    sessao = c_http.session
    sessao["orgao_id"] = orgao.id
    sessao["totp_verificado"] = True
    sessao["ultimo_acesso_ts"] = timezone.now().timestamp()
    sessao.save()
    cookie_sessao = c_http.cookies["sessionid"].value

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            ctx = navegador.new_context(viewport={"width": 1280, "height": 900})
            ctx.add_cookies(
                [{"name": "sessionid", "value": cookie_sessao, "domain": "localhost", "path": "/"}]
            )
            pagina = ctx.new_page()

            # 1. Fila e detalhe no painel passam sem violações no axe-core
            pagina.goto(f"{live_server.url}/painel/fila", wait_until="networkidle")
            pagina.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pagina.evaluate("async () => (await axe.run()).violations") == []

            pagina.goto(
                f"{live_server.url}/painel/manifestacoes/{reg.manifestacao.id}", wait_until="networkidle"
            )
            pagina.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pagina.evaluate("async () => (await axe.run()).violations") == []

            # 2. Ente externo acessa link seguro sem dados sigilosos e responde
            pag_ext = navegador.new_page(viewport={"width": 360, "height": 800})
            pag_ext.goto(f"{live_server.url}/externo/encaminhamento/{token_ext}", wait_until="networkidle")
            assert "Mariana Sigilosa" not in pag_ext.content()
            pag_ext.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pag_ext.evaluate("async () => (await axe.run()).violations") == []

            pag_ext.select_option('select[name="resultado"]', ResultadoParecer.RESOLVIDO)
            pag_ext.fill('textarea[name="texto"]', "Religamento efetuado pela equipe de plantão.")
            pag_ext.click('button[type="submit"]')
            pag_ext.wait_for_load_state("networkidle")
            assert "Parecer enviado" in pag_ext.content()

            # Reabrir o link usado é negado
            resp_reuso = pag_ext.goto(f"{live_server.url}/externo/encaminhamento/{token_ext}")
            assert resp_reuso.status in (403, 410)
            pag_ext.close()
        finally:
            navegador.close()

    # Obras devolve parecer à Ouvidoria e Ouvidoria conclui ao cidadão
    from manifestacoes.servicos_fluxo import executar_acao
    from manifestacoes.servicos_tramitacao import responder_encaminhamento

    responder_encaminhamento(
        orgao, enc_obras, p_obras, ResultadoParecer.RESOLVIDO, "Obras confirmou normalização."
    )
    executar_acao(
        orgao,
        reg.manifestacao,
        user_ouv,
        "responder_conclusiva",
        {"texto": "Serviço normalizado após atuação da concessionária e de Obras."},
    )
    reg.manifestacao.refresh_from_db()
    assert reg.manifestacao.status == EstadoInterno.RESPONDIDA
    consulta = consultar_manifestacao_publica(orgao, reg.protocolo, reg.codigo_acesso)
    assert any("normalizado" in t.texto.lower() for t in consulta["tramites"])
