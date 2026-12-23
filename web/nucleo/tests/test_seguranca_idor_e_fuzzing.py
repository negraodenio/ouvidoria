import json
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from geointeligencia.models import AlertaCriseTerritorial, SituacaoAlertaCrise
from manifestacoes.models import Manifestacao, TermoLgpdVersao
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


def _preparar_dois_orgaos():
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    User = get_user_model()

    def _criar(slug: str, cnpj: str, sufixo: str):
        orgao = Orgao.todos_orgaos.create(
            nome=f"Prefeitura {sufixo}", tipo="prefeitura", cnpj=cnpj, municipio=municipio, slug=slug
        )
        OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
        TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="LGPD.", ativo=True)
        unidade = Unidade.todos_orgaos.create(
            orgao=orgao, nome=f"Ouvidoria {sufixo}", sigla=f"OU{sufixo}", tipo=TipoUnidade.INTERNA
        )
        regiao = Regiao.todos_orgaos.create(orgao=orgao, nome=f"Região {sufixo}")
        assunto = Assunto.todos_orgaos.create(orgao=orgao, nome=f"Assunto {sufixo}", unidade_padrao=unidade)
        user = User.objects.create_user(
            username=f"ouv_{sufixo.lower()}",
            email=f"ouv.{sufixo.lower()}@exemplo.gov.br",
            password="SenhaSegura@2026!",
        )
        DispositivoTotp.objects.create(
            user=user, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
        )
        pessoa = Pessoa.objects.create(
            nome=f"Ouvidor {sufixo}", email=f"ouv.{sufixo.lower()}@exemplo.gov.br", user=user
        )
        Lotacao.todos_orgaos.create(
            orgao=orgao, pessoa=pessoa, unidade=unidade, papel=Papel.OUVIDOR, inicio=timezone.localdate()
        )
        return orgao, unidade, regiao, assunto, user, pessoa

    org_a, un_a, _reg_a, ass_a, ouv_a, _pes_a = _criar("sec-orgao-a", "67676767000167", "A")
    org_b, _un_b, reg_b, ass_b, _ouv_b, _pes_b = _criar("sec-orgao-b", "78787878000178", "B")

    resp_user_a = User.objects.create_user(
        username="resp_a", email="resp.a@exemplo.gov.br", password="SenhaSegura@2026!"
    )
    resp_pessoa_a = Pessoa.objects.create(
        nome="Respondente A", email="resp.a@exemplo.gov.br", user=resp_user_a
    )
    Lotacao.todos_orgaos.create(
        orgao=org_a,
        pessoa=resp_pessoa_a,
        unidade=un_a,
        papel=Papel.RESPONDENTE,
        inicio=timezone.localdate(),
    )

    manif_a = registrar_manifestacao(
        orgao=org_a,
        tipo="reclamacao",
        assunto=ass_a,
        identificacao="sigilosa",
        descricao="Manifestação do Órgão A.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Cidadão A",
            "cpf": "52998224725",
            "email": "cid.a@exemplo.com",
            "aceite_lgpd": True,
        },
    ).manifestacao

    manif_b = registrar_manifestacao(
        orgao=org_b,
        tipo="denuncia",
        assunto=ass_b,
        identificacao="sigilosa",
        descricao="DENUNCIA SECRETA DO ORGAO B.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Denunciante B",
            "cpf": "52998224725",
            "email": "den.b@exemplo.com",
            "aceite_lgpd": True,
        },
    ).manifestacao

    alerta_b = AlertaCriseTerritorial.todos_orgaos.create(
        orgao=org_b,
        regiao=reg_b,
        assunto=ass_b,
        titulo="Alerta Exclusivo B",
        centro_lat=Decimal("-23.550520"),
        centro_lng=Decimal("-46.633308"),
        ocorrencias=5,
        raio_metros=500,
    )

    return {
        "org_a": org_a,
        "org_b": org_b,
        "un_a": un_a,
        "ass_a": ass_a,
        "ouv_a": ouv_a,
        "resp_user_a": resp_user_a,
        "manif_a": manif_a,
        "manif_b": manif_b,
        "alerta_b": alerta_b,
    }


def _logar_no_orgao(client, user, orgao: Orgao):
    client.force_login(user)
    sess = client.session
    sess["orgao_id"] = orgao.id
    sess["totp_verificado"] = True
    sess.save()


@pytest.mark.django_db
def test_idor_cross_tenant_todas_rotas_painel_e_api(client):
    """Garante isolamento estrito contra IDOR entre Órgão A e Órgão B em painel e APIs."""
    ctx = _preparar_dois_orgaos()
    _logar_no_orgao(client, ctx["ouv_a"], ctx["org_a"])
    manif_b = ctx["manif_b"]
    alerta_b = ctx["alerta_b"]

    rotas_bloqueadas = [
        ("GET", f"/painel/manifestacoes/{manif_b.id}", None),
        ("POST", f"/painel/manifestacoes/{manif_b.id}", {"operacao": "responder", "texto": "intrusao"}),
        ("GET", f"/api/manifestacoes/{manif_b.id}", None),
        ("POST", f"/api/manifestacoes/{manif_b.id}/acoes", json.dumps({"acao": "arquivar"})),
        (
            "POST",
            f"/api/manifestacoes/{manif_b.id}/revelar-solicitante",
            json.dumps({"justificativa": "teste"}),
        ),
        ("GET", f"/api/manifestacoes/{manif_b.id}/mensagens", None),
        ("POST", f"/api/manifestacoes/{manif_b.id}/mensagens", json.dumps({"texto": "oi"})),
        ("GET", f"/api/manifestacoes/{manif_b.id}/vinculos", None),
        (
            "POST",
            f"/api/manifestacoes/{manif_b.id}/vinculos",
            json.dumps({"destino_id": ctx["manif_a"].id, "tipo": "mesmo_fato"}),
        ),
    ]
    for metodo, url, payload in rotas_bloqueadas:
        if metodo == "GET":
            resp = client.get(url)
        elif isinstance(payload, str):
            resp = client.post(url, data=payload, content_type="application/json")
        else:
            resp = client.post(url, data=payload)
        assert resp.status_code in (403, 404, 405), f"Vazamento IDOR em {metodo} {url}: {resp.status_code}"
        assert manif_b.protocolo.encode() not in resp.content
        assert b"DENUNCIA SECRETA DO ORGAO B" not in resp.content

    # Tentativa de reconhecer alerta ou despachar manifestação do Órgão B via painel geo do Órgão A
    client.post("/painel/geo-inteligencia", {"acao": "reconhecer_crise", "alerta_id": alerta_b.id})
    alerta_b.refresh_from_db()
    assert alerta_b.situacao == SituacaoAlertaCrise.ABERTO

    status_antes_b = manif_b.status
    client.post(
        "/painel/geo-inteligencia",
        {"acao": "despachar_cluster", "manifestacao_ids": str(manif_b.id), "unidade_id": ctx["un_a"].id},
    )
    manif_b.refresh_from_db()
    assert manif_b.status == status_antes_b

    # Tentativa de apoiar manifestação do Órgão B pela API pública do Órgão A
    resp_pub = client.post(
        f"/api/public/{ctx['org_a'].slug}/chamados-proximos",
        data=json.dumps({"manifestacao_id": manif_b.id}),
        content_type="application/json",
    )
    assert resp_pub.status_code == 404


@pytest.mark.django_db
def test_escalonamento_privilegio_vertical_respondente(client):
    """Papel respondente não acessa módulos exclusivos de ouvidor/admin/gestor."""
    ctx = _preparar_dois_orgaos()
    _logar_no_orgao(client, ctx["resp_user_a"], ctx["org_a"])

    for rota in ("/painel/denuncias", "/painel/automacao", "/painel/migracao", "/painel/geo-inteligencia"):
        resp = client.get(rota)
        assert resp.status_code == 403, f"Escalonamento em {rota}: {resp.status_code}"

    resp_rev = client.post(
        f"/api/manifestacoes/{ctx['manif_a'].id}/revelar-solicitante",
        data=json.dumps({"justificativa": "tentativa indevida"}),
        content_type="application/json",
    )
    assert resp_rev.status_code == 403


@pytest.mark.django_db
def test_fuzzing_xss_sqli_e_payloads_malformados(client):
    """Payloads XSS, SQLi e JSON malformado não geram 500 nem script não escapado."""
    ctx = _preparar_dois_orgaos()
    org_a = ctx["org_a"]
    ass_a = ctx["ass_a"]

    xss_payload = "<script>alert('xss')</script><img src=x onerror=alert(1)>"
    sqli_payload = "' OR '1'='1; DROP TABLE manifestacoes;--"

    resp_reg = client.post(
        f"/api/public/{org_a.slug}/manifestacoes",
        data=json.dumps(
            {
                "tipo": "reclamacao",
                "assunto": ass_a.id,
                "identificacao": "anonima",
                "descricao": f"Relato fuzz: {xss_payload} {sqli_payload}",
            }
        ),
        content_type="application/json",
    )
    assert resp_reg.status_code in (200, 201), f"Erro inesperado no registro fuzz: {resp_reg.content}"
    assert Manifestacao.todos_orgaos.count() >= 1

    # Confere escape HTML ao exibir o relato no painel do ouvidor
    protocolo = resp_reg.json().get("protocolo")
    manif = Manifestacao.todos_orgaos.get(protocolo=protocolo)
    _logar_no_orgao(client, ctx["ouv_a"], org_a)
    resp_det = client.get(f"/painel/manifestacoes/{manif.id}")
    assert resp_det.status_code == 200
    assert xss_payload.encode() not in resp_det.content
    assert b"&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in resp_det.content

    # JSON malformado e bytes nulos não podem retornar 500
    for url in (
        f"/api/public/{org_a.slug}/chamados-proximos",
        f"/api/public/{org_a.slug}/triagem-multimodal",
        f"/api/public/{org_a.slug}/manifestacoes",
    ):
        for corpo in (b"{invalid-json", b"\x00\x01\x02"):
            r = client.post(url, data=corpo, content_type="application/json")
            assert r.status_code < 500, f"HTTP 500 em {url} com payload {corpo!r}"
