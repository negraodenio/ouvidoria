import json
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from geointeligencia.views import LIMITE_AUDIO_TRIAGEM_BYTES, LIMITE_BODY_APOIO_BYTES
from manifestacoes.protecao import LimiteRequisicoesExcedido
from nucleo.models import UF, DispositivoTotp, Municipio, Orgao, OrgaoConfiguracao


def _criar_orgao_minimo(slug: str = "org-hardening") -> Orgao:
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Hardening",
        tipo="prefeitura",
        cnpj="98989898000198",
        municipio=municipio,
        slug=slug,
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    return orgao


@pytest.mark.django_db
def test_rate_limit_e_payload_apoio_geografico(client, monkeypatch):
    orgao = _criar_orgao_minimo("org-rl-apoio")

    # Payload acima de 16 KB retorna 400
    payload_grande = json.dumps({"manifestacao_id": 1, "observacao": "a" * (LIMITE_BODY_APOIO_BYTES + 100)})
    resp_400 = client.post(
        f"/api/public/{orgao.slug}/chamados-proximos",
        data=payload_grande,
        content_type="application/json",
    )
    assert resp_400.status_code == 400

    # Rate limit excedido retorna 429
    def _estourar(*args, **kwargs):
        raise LimiteRequisicoesExcedido("Limite excedido.")

    monkeypatch.setattr("geointeligencia.views.verificar_e_registrar_limite_ip", _estourar)
    resp_429 = client.post(
        f"/api/public/{orgao.slug}/chamados-proximos",
        data=json.dumps({"manifestacao_id": 1}),
        content_type="application/json",
    )
    assert resp_429.status_code == 429


@pytest.mark.django_db
def test_rate_limit_e_tamanho_audio_triagem_multimodal(client, monkeypatch):
    orgao = _criar_orgao_minimo("org-rl-triagem")

    # Captcha inválido retorna 400
    resp_cap = client.post(
        f"/api/public/{orgao.slug}/triagem-multimodal",
        data=json.dumps({"texto": "teste", "captcha_token": "invalido"}),
        content_type="application/json",
    )
    assert resp_cap.status_code == 400

    # Áudio acima de 10 MB retorna 400
    audio_grande = SimpleUploadedFile(
        "relato.ogg",
        b"\x00" * (LIMITE_AUDIO_TRIAGEM_BYTES + 1),
        content_type="audio/ogg",
    )
    resp_audio = client.post(
        f"/api/public/{orgao.slug}/triagem-multimodal",
        data={"texto": "buraco na rua", "audio": audio_grande},
    )
    assert resp_audio.status_code == 400

    # Rate limit excedido retorna 429
    def _estourar(*args, **kwargs):
        raise LimiteRequisicoesExcedido("Limite excedido.")

    monkeypatch.setattr("geointeligencia.views.verificar_e_registrar_limite_ip", _estourar)
    resp_429 = client.post(
        f"/api/public/{orgao.slug}/triagem-multimodal",
        data=json.dumps({"texto": "buraco na rua"}),
        content_type="application/json",
    )
    assert resp_429.status_code == 429


@pytest.mark.django_db
def test_headers_csp_e_permissions_policy_presentes(client):
    orgao = _criar_orgao_minimo("org-headers")
    for rota in ("/", f"/{orgao.slug}/mapa"):
        resp = client.get(rota)
        assert resp.status_code == 200
        csp = resp.headers.get("Content-Security-Policy", "")
        assert "default-src 'self'" in csp
        assert "frame-ancestors 'none'" in csp
        assert "Permissions-Policy" in resp.headers


@pytest.mark.django_db
def test_admin_bloqueado_quando_desabilitado_e_exige_totp_em_producao(client, monkeypatch, settings):
    # ADMIN_ENABLED=0 bloqueia acesso com 403
    monkeypatch.setenv("ADMIN_ENABLED", "0")
    resp_off = client.get("/admin/")
    assert resp_off.status_code == 403

    monkeypatch.setenv("ADMIN_ENABLED", "1")
    settings.DEBUG = False
    User = get_user_model()
    admin_user = User.objects.create_superuser(
        username="admin_totp_gate",
        email="admin-gate@example.com",
        password="SenhaSuperForte@2026!",
    )
    client.force_login(admin_user)

    # Sem TOTP confirmado em produção: redireciona para configuração
    resp_cfg = client.get("/admin/", secure=True)
    assert resp_cfg.status_code == 302
    assert "/totp/configurar" in resp_cfg.headers["Location"]

    # Com TOTP confirmado mas sessão não verificada: redireciona para verificação
    DispositivoTotp.objects.create(user=admin_user, segredo="JBSWY3DPEHPK3PXP", confirmado=True)
    resp_ver = client.get("/admin/", secure=True)
    assert resp_ver.status_code == 302
    assert "/totp/verificar" in resp_ver.headers["Location"]

    # Com totp_verificado=True na sessão: acesso liberado
    sess = client.session
    sess["totp_verificado"] = True
    sess.save()
    resp_ok = client.get("/admin/", secure=True)
    assert resp_ok.status_code == 200


def test_painel_geo_e_detalhe_sem_script_inline_de_logica():
    base = Path(settings.BASE_DIR)
    assert (base / "static" / "js" / "grafo_vinculos.js").exists()
    assert (base / "static" / "js" / "mapa_clusters.js").exists()

    tpl_detalhe = (base / "templates" / "manifestacoes" / "painel_detalhe.html").read_text(encoding="utf-8")
    assert "/static/js/grafo_vinculos.js" in tpl_detalhe
    assert "cytoscape({" not in tpl_detalhe

    tpl_geo = (base / "templates" / "geointeligencia" / "painel_geo.html").read_text(encoding="utf-8")
    assert "/static/js/mapa_clusters.js" in tpl_geo
    assert "document.createElementNS" not in tpl_geo
