import hashlib
import hmac
import json

import pytest
from django.test import Client
from django.utils import timezone


def _assinar(corpo: bytes, segredo: str) -> str:
    mac = hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()
    return f"sha256={mac}"


def _preparar_orgao_e7(*, whatsapp_avisos_ativos=False, sms_avisos_ativos=False):
    from manifestacoes.models import TermoLgpdVersao
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao, TipoUnidade, Unidade

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura E7",
        tipo="prefeitura",
        cnpj="77771111000188",
        municipio=municipio,
        slug="pref-e7",
    )
    cfg = OrgaoConfiguracao.todos_orgaos.create(
        orgao=orgao,
        whatsapp_avisos_ativos=whatsapp_avisos_ativos,
        sms_avisos_ativos=sms_avisos_ativos,
    )
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    Unidade.todos_orgaos.create(orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação Pública")
    return {"orgao": orgao, "cfg": cfg, "assunto": assunto}


@pytest.mark.django_db
def test_rnf_wpp_01_webhook_recusa_assinatura_invalida_e_audita(monkeypatch):
    """RNF-WPP-01: webhook sem assinatura válida é recusado (403) e registrado em auditoria."""
    from nucleo.models import AcaoAuditoria, Auditoria

    ctx = _preparar_orgao_e7()
    orgao = ctx["orgao"]
    monkeypatch.setenv("WHATSAPP_WEBHOOK_SECRET", "segredo-bsp-teste")

    client = Client()
    payload = json.dumps(
        {
            "orgao_slug": orgao.slug,
            "telefone": "5511999991111",
            "texto": "oi",
            "provedor_id": "msg-falsa-1",
        }
    ).encode()

    resp = client.post(
        "/api/webhooks/whatsapp",
        data=payload,
        content_type="application/json",
        HTTP_X_HUB_SIGNATURE_256="sha256=assinatura-invalida",
    )
    assert resp.status_code == 403
    assert Auditoria.todos_orgaos.filter(
        orgao=orgao, acao=AcaoAuditoria.ACESSO_NEGADO, entidade="webhook_whatsapp"
    ).exists()


@pytest.mark.django_db
def test_rf_wpp_02_03_04_05_ia_05_e_sms_fluxos_completos(monkeypatch):
    """RF-WPP-02, 03, RN-WPP-04, RF-WPP-05, RF-NOT-03 e RF-IA-05."""
    from manifestacoes.models import CanalManifestacao, Manifestacao
    from manifestacoes.servicos import registrar_manifestacao
    from notificacoes.models import CanalNotificacao, Notificacao, StatusNotificacao
    from notificacoes.servicos import processar_fila_notificacoes
    from whatsapp.models import ConversaWhatsapp, MensagemWhatsapp
    from whatsapp.servicos_conversa import (
        contar_conversas_mes,
        notificar_andamento_whatsapp,
    )

    segredo = "segredo-bsp-valido"
    monkeypatch.setenv("WHATSAPP_WEBHOOK_SECRET", segredo)
    monkeypatch.setenv("SMS_PROVEDOR", "log")
    monkeypatch.setenv("SMS_CUSTO_CENTAVOS", "18")

    ctx = _preparar_orgao_e7(whatsapp_avisos_ativos=False, sms_avisos_ativos=True)
    orgao = ctx["orgao"]
    client = Client()

    def enviar(telefone: str, texto: str, msg_id: str):
        body = json.dumps(
            {
                "orgao_slug": orgao.slug,
                "telefone": telefone,
                "texto": texto,
                "provedor_id": msg_id,
            }
        ).encode()
        resp = client.post(
            "/api/webhooks/whatsapp",
            data=body,
            content_type="application/json",
            HTTP_X_HUB_SIGNATURE_256=_assinar(body, segredo),
        )
        assert resp.status_code == 200
        return resp.json()

    # RF-WPP-02: fluxo guiado de nova manifestação
    tel1 = "5511988880001"
    r_menu = enviar(tel1, "oi", "w1")
    assert "1" in r_menu["resposta"]
    enviar(tel1, "1", "w2")
    enviar(tel1, "reclamacao", "w3")
    enviar(tel1, "Iluminação Pública", "w4")
    r_fim = enviar(tel1, "Lâmpada queimada na esquina.", "w5")
    assert "protocolo" in r_fim["resposta"].lower()
    manif = Manifestacao.todos_orgaos.get(orgao=orgao, canal=CanalManifestacao.WHATSAPP)
    assert manif.protocolo in r_fim["resposta"]

    # Idempotência do webhook (mesmo provedor_id não duplica)
    qtd_msgs = MensagemWhatsapp.todos_orgaos.filter(orgao=orgao).count()
    enviar(tel1, "Lâmpada queimada na esquina.", "w5")
    assert MensagemWhatsapp.todos_orgaos.filter(orgao=orgao).count() == qtd_msgs

    # RF-WPP-03: pedir atendente cai na fila humana
    tel2 = "5511988880002"
    enviar(tel2, "oi", "h1")
    enviar(tel2, "4", "h2")
    conv_h = ConversaWhatsapp.todos_orgaos.get(orgao=orgao, telefone=tel2)
    assert conv_h.estado == "aguardando_humano"

    # RF-IA-05: dúvida fora da Carta de Serviços transfere para fila humana
    tel3 = "5511988880003"
    enviar(tel3, "oi", "d1")
    enviar(tel3, "3", "d2")
    r_duvida = enviar(tel3, "Qual o horário de funcionamento do planetário de Marte?", "d3")
    conv_d = ConversaWhatsapp.todos_orgaos.get(orgao=orgao, telefone=tel3)
    assert conv_d.estado == "aguardando_humano"
    assert "atendente" in r_duvida["resposta"].lower()

    # RN-WPP-04: modo só receptivo bloqueia envio de andamento pelo WhatsApp
    enviado = notificar_andamento_whatsapp(orgao, manif, "Status alterado para em análise.")
    assert enviado is False

    # RF-WPP-05: contagem mensal de conversas por órgão e tipo
    ano_mes = timezone.localdate().strftime("%Y-%m")
    contagem = contar_conversas_mes(orgao, ano_mes)
    assert contagem["total"] == 3
    assert contagem["por_tipo"]["atendimento_humano"] >= 1

    # RF-NOT-03: SMS opcional com custo registrado (via E5)
    reg_sms = registrar_manifestacao(
        orgao=orgao,
        tipo="solicitacao",
        assunto=ctx["assunto"],
        identificacao="identificada",
        descricao="Solicitação com SMS.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Cidadao SMS",
            "cpf": "52998224725",
            "email": "sms@exemplo.com",
            "contatos": [{"tipo": "telefone", "valor": "11999997777"}],
            "aceite_lgpd": True,
        },
    )
    processar_fila_notificacoes(orgao=orgao)
    notif_sms = Notificacao.todos_orgaos.get(
        manifestacao=reg_sms.manifestacao, canal=CanalNotificacao.SMS, status=StatusNotificacao.ENVIADA
    )
    assert notif_sms.custo_centavos == 18
