import hashlib
import hmac
import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from geointeligencia.servicos import triar_relato_multimodal
from ia.servicos import classificar_texto_ia, gerar_resumo_ia, mascarar_dados_pessoais
from manifestacoes.models import TermoLgpdVersao
from manifestacoes.servicos import registrar_manifestacao
from nucleo.models import (
    UF,
    AcaoAuditoria,
    Assunto,
    Auditoria,
    Municipio,
    Orgao,
    OrgaoConfiguracao,
    TipoUnidade,
    Unidade,
)


def _criar_orgao_teste(slug: str = "org-lgpd-hmac", cnpj: str = "89898989000189"):
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura LGPD", tipo="prefeitura", cnpj=cnpj, municipio=municipio, slug=slug
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="LGPD.", ativo=True)
    unidade = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria Geral", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Saúde", unidade_padrao=unidade)
    return orgao, assunto


@pytest.mark.django_db
def test_mascaramento_pii_exaustivo_ia_e_geo():
    """RNF-IA-03: nenhum CPF, CNPJ, e-mail ou telefone cru pode vazar para IA ou triagem."""
    orgao, assunto = _criar_orgao_teste("org-lgpd-pii", "11223344000155")
    pii_tokens = [
        "529.982.247-25",
        "52998224725",
        "12.345.678/0001-95",
        "maria.silva@cidadao.gov.br",
        "(11) 98765-4321",
        "+55 11 91234-5678",
        "11 3333-4444",
    ]
    texto_com_pii = (
        "Relato urgente sobre atendimento de saúde. "
        f"CPF {pii_tokens[0]} e {pii_tokens[1]}, CNPJ {pii_tokens[2]}, "
        f"e-mail {pii_tokens[3]}, celular {pii_tokens[4]} / {pii_tokens[5]}, fixo {pii_tokens[6]}."
    )

    mascarado = mascarar_dados_pessoais(texto_com_pii)
    for token in pii_tokens:
        assert token not in mascarado, f"PII vazou em mascarar_dados_pessoais: {token}"

    classif = classificar_texto_ia(orgao, texto_com_pii)
    for token in pii_tokens:
        assert token not in classif["texto_mascarado"], f"PII vazou em classificar_texto_ia: {token}"

    manif = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=assunto,
        identificacao="anonima",
        descricao=texto_com_pii,
    ).manifestacao
    sugestao = gerar_resumo_ia(orgao, manif)
    for token in pii_tokens:
        assert token not in sugestao.texto_enviado_mascarado, f"PII vazou em texto_enviado: {token}"
        assert token not in sugestao.conteudo_sugerido, f"PII vazou em conteudo_sugerido: {token}"

    triagem_txt = json.dumps(triar_relato_multimodal(orgao, texto=texto_com_pii), ensure_ascii=False)
    for token in pii_tokens:
        assert token not in triagem_txt, f"PII vazou em triar_relato_multimodal: {token}"


@pytest.mark.django_db
def test_webhook_whatsapp_rejeita_hmac_invalido_e_registra_auditoria(client, monkeypatch):
    """RNF-WPP-01: assinatura HMAC ausente/inválida/adulterada retorna 403 e audita ACESSO_NEGADO."""
    orgao, _ = _criar_orgao_teste("org-wpp-hmac", "22334455000166")
    segredo = "segredo-hmac-teste"
    monkeypatch.setenv("WHATSAPP_WEBHOOK_SECRET", segredo)

    url = f"/api/webhooks/whatsapp/{orgao.slug}"
    payload = json.dumps(
        {
            "telefone": "5511999990001",
            "texto": "ola",
            "provedor_id": "msg-hmac-1",
        }
    ).encode("utf-8")

    # 1. Ausente
    r_sem = client.post(url, data=payload, content_type="application/json")
    assert r_sem.status_code == 403

    # 2. Errada
    r_err = client.post(
        url,
        data=payload,
        content_type="application/json",
        HTTP_X_HUB_SIGNATURE_256="sha256=" + "0" * 64,
    )
    assert r_err.status_code == 403

    # 3. Corpo adulterado
    sig_valida = "sha256=" + hmac.new(segredo.encode(), payload, hashlib.sha256).hexdigest()
    payload_adulterado = payload.replace(b"ola", b"hack")
    r_alt = client.post(
        url,
        data=payload_adulterado,
        content_type="application/json",
        HTTP_X_HUB_SIGNATURE_256=sig_valida,
    )
    assert r_alt.status_code == 403

    assert (
        Auditoria.todos_orgaos.filter(
            acao=AcaoAuditoria.ACESSO_NEGADO,
            entidade="webhook_whatsapp",
        ).count()
        >= 3
    )

    # 4. Assinatura válida
    r_ok = client.post(
        url,
        data=payload,
        content_type="application/json",
        HTTP_X_HUB_SIGNATURE_256=sig_valida,
    )
    assert r_ok.status_code == 200


@pytest.mark.django_db
def test_resiliencia_falha_ia_nao_quebra_triagem_publica(client):
    """Triagem pública degrada graciosamente com entrada vazia, áudio inválido ou texto normal."""
    orgao, _ = _criar_orgao_teste("org-resiliencia", "33445566000177")
    url = f"/api/public/{orgao.slug}/triagem-multimodal"

    r_vazio = client.post(url, data=json.dumps({}), content_type="application/json")
    assert r_vazio.status_code == 200

    audio_invalido = SimpleUploadedFile("lixo.ogg", b"\xff\xfe\x00not-audio", content_type="audio/ogg")
    r_audio = client.post(url, data={"texto": "Sem iluminação na rua", "audio": audio_invalido})
    assert r_audio.status_code == 200

    r_ok = client.post(
        url,
        data=json.dumps({"texto": "Posto de saúde sem médico hoje"}),
        content_type="application/json",
    )
    assert r_ok.status_code == 200
    assert isinstance(r_ok.json(), dict)
