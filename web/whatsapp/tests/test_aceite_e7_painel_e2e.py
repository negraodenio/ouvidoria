import pytest


@pytest.mark.django_db
def test_e7_painel_whatsapp_fila_humana_e_axe(live_server):
    """E7 E2E: ouvidor responde conversa humana em /painel/whatsapp com axe-core sem violações."""
    from django.contrib.auth import get_user_model
    from django.test import Client
    from django.utils import timezone
    from playwright.sync_api import sync_playwright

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
    from whatsapp.models import ConversaWhatsapp, MensagemWhatsapp

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura E7 E2E",
        tipo="prefeitura",
        cnpj="88881111000199",
        municipio=municipio,
        slug="pref-e7-e2e",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    Assunto.todos_orgaos.create(orgao=orgao, nome="Saúde")

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username="ouv_e7_e2e", email="ouv.e7@exemplo.gov.br", password="SenhaForte!2026"
    )
    DispositivoTotp.objects.create(
        user=u_ouv, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor E7", email="ouv.e7@exemplo.gov.br", user=u_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    conv = ConversaWhatsapp.todos_orgaos.create(
        orgao=orgao,
        telefone="5511977771234",
        estado="aguardando_humano",
        tipo_conversa="atendimento_humano",
        ano_mes=timezone.localdate().strftime("%Y-%m"),
    )
    MensagemWhatsapp.todos_orgaos.create(
        orgao=orgao, conversa=conv, direcao="entrada", conteudo="Preciso falar com um atendente."
    )

    c_ouv = Client()
    c_ouv.force_login(u_ouv)
    s = c_ouv.session
    s["orgao_id"] = orgao.id
    s["totp_verificado"] = True
    s["ultimo_acesso_ts"] = timezone.now().timestamp()
    s.save()

    with sync_playwright() as p:
        navegador = p.chromium.launch(headless=True)
        try:
            ctx = navegador.new_context(viewport={"width": 1280, "height": 900})
            ctx.add_cookies(
                [
                    {
                        "name": "sessionid",
                        "value": c_ouv.cookies["sessionid"].value,
                        "domain": "localhost",
                        "path": "/",
                    }
                ]
            )
            pag = ctx.new_page()
            pag.goto(f"{live_server.url}/painel/whatsapp", wait_until="networkidle")
            pag.add_script_tag(path=str(AXE_SCRIPT_PATH))
            assert pag.evaluate("async () => (await axe.run()).violations") == []
            assert "5511977771234" in pag.content()

            pag.fill(
                f'form[data-form-responder-conv="{conv.id}"] input[name="resposta"]',
                "Olá, em que posso ajudar?",
            )
            pag.click(f'form[data-form-responder-conv="{conv.id}"] button[type="submit"]')
            pag.wait_for_load_state("networkidle")
        finally:
            navegador.close()

    conv.refresh_from_db()
    assert conv.estado == "em_atendimento"
