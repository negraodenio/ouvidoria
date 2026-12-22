import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from manifestacoes.models import TermoLgpdVersao, Tramite
from nucleo.models import (
    UF,
    Assunto,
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


def _criar_orgao_base(slug: str = "pref-modelo", nome: str = "Prefeitura Modelo"):
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome=nome,
        tipo="prefeitura",
        cnpj="11111111000111" if slug == "pref-modelo" else "22222222000122",
        municipio=municipio,
        slug=slug,
    )
    OrgaoConfiguracao.todos_orgaos.create(
        orgao=orgao,
        cor_primaria="#1351b4",
        cor_secundaria="#0c326f",
        link_carta_servicos=f"https://{slug}.exemplo.gov.br/carta-de-servicos",
    )
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Zeladoria")
    return orgao, assunto


@pytest.mark.django_db
def test_fluxo_web_completo_registro_confirmacao_consulta_e_complemento(client):
    """Verifica views HTML do portal: início, nova, confirmação, consulta e complementação."""
    orgao, assunto = _criar_orgao_base()

    resp_carta = client.get(f"/{orgao.slug}/carta")
    assert resp_carta.status_code == 200
    assert "Carta de Serviços" in resp_carta.content.decode()

    resp_post = client.post(
        f"/{orgao.slug}/nova",
        {
            "tipo": "reclamacao",
            "assunto": assunto.id,
            "identificacao": "identificada",
            "tipo_pessoa": "fisica",
            "nome": "Cidadao Web",
            "cpf": "52998224725",
            "email": "cidadao@exemplo.com",
            "aceite_lgpd": "on",
            "descricao": "Lâmpada queimada na avenida.",
        },
    )
    assert resp_post.status_code == 302
    assert resp_post.url.endswith(f"/{orgao.slug}/confirmacao")

    resp_conf = client.get(resp_post.url)
    assert resp_conf.status_code == 200
    html_conf = resp_conf.content.decode()
    comprovante = client.session[f"confirmacao_{orgao.slug}"]
    assert comprovante["protocolo"] in html_conf
    assert comprovante["codigo_acesso"] in html_conf

    # Consulta com código errado não vaza existência do protocolo
    resp_err = client.post(
        f"/{orgao.slug}/consultar",
        {"protocolo": comprovante["protocolo"], "codigo_acesso": "ERRADO99"},
    )
    assert resp_err.status_code == 400
    assert "inválidos" in resp_err.content.decode().lower()

    # Consulta válida e envio de complementação quando pendente
    from manifestacoes.models import Manifestacao

    manif = Manifestacao.todos_orgaos.get(orgao=orgao, protocolo=comprovante["protocolo"])
    manif.status = EstadoInterno.PENDENTE
    manif.save(update_fields=["status"])
    Tramite.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manif,
        evento="nota_interna",
        texto="Nota confidencial interna",
        visivel_cidadao=False,
    )

    resp_ok = client.post(
        f"/{orgao.slug}/consultar",
        {"protocolo": comprovante["protocolo"], "codigo_acesso": comprovante["codigo_acesso"]},
    )
    assert resp_ok.status_code == 200
    html_ok = resp_ok.content.decode()
    assert "Nota confidencial interna" not in html_ok
    assert "Enviar complementação" in html_ok

    resp_comp = client.post(
        f"/{orgao.slug}/complementar",
        {
            "protocolo": comprovante["protocolo"],
            "codigo_acesso": comprovante["codigo_acesso"],
            "texto": "Poste fica em frente ao nº 450.",
        },
    )
    assert resp_comp.status_code == 200
    assert "Complementação enviada com sucesso" in resp_comp.content.decode()


@pytest.mark.django_db
def test_api_publica_e_busca_solicitantes_com_isolamento(client):
    """Verifica endpoints JSON públicos de E2 e isolamento na busca autenticada de solicitantes."""
    orgao, assunto = _criar_orgao_base()
    outro_orgao, _ = _criar_orgao_base(slug="camara-b", nome="Câmara B")

    resp_up = client.post(
        f"/api/public/{orgao.slug}/anexos/upload-url",
        data={
            "nome_arquivo": "evidencia.pdf",
            "mime_esperado": "application/pdf",
            "tamanho_bytes": 1024,
        },
        content_type="application/json",
    )
    assert resp_up.status_code == 201
    assert "url_upload" in resp_up.json()

    resp_reg = client.post(
        f"/api/public/{orgao.slug}/manifestacoes",
        data={
            "tipo": "pedido_informacao",
            "assunto": assunto.id,
            "identificacao": "identificada",
            "descricao": "Cópia do contrato 20/2026.",
            "solicitante": {
                "tipo_pessoa": "fisica",
                "nome": "Joana API",
                "cpf": "52998224725",
                "email": "joana@exemplo.com",
                "aceite_lgpd": True,
            },
        },
        content_type="application/json",
    )
    assert resp_reg.status_code == 201
    dados = resp_reg.json()
    assert dados["fluxo"] == "lai"

    resp_con = client.post(
        f"/api/public/{orgao.slug}/consulta",
        data={"protocolo": dados["protocolo"], "codigo_acesso": dados["codigo_acesso"]},
        content_type="application/json",
    )
    assert resp_con.status_code == 200
    assert resp_con.json()["protocolo"] == dados["protocolo"]

    # Busca de solicitantes exige usuário autenticado com lotação no órgão
    assert client.get("/api/solicitantes/buscar?q=Joana").status_code == 401

    User = get_user_model()
    user = User.objects.create_user(
        username="atendente",
        email="atendente@exemplo.gov.br",
        password="SenhaForte!2026",
    )
    pessoa = Pessoa.objects.create(nome="Atendente", email="atendente@exemplo.gov.br", user=user)
    unidade = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    Lotacao.todos_orgaos.create(
        orgao=orgao,
        pessoa=pessoa,
        unidade=unidade,
        papel=Papel.OUVIDOR,
        inicio=timezone.now(),
    )

    client.force_login(user)
    session = client.session
    session["orgao_id"] = orgao.id
    session.save()

    resp_busca = client.get("/api/solicitantes/buscar?q=Joana")
    assert resp_busca.status_code == 200
    resultados = resp_busca.json()["resultados"]
    assert len(resultados) == 1
    assert resultados[0]["nome"] == "Joana API"

    # Tentativa de consultar outro órgão na sessão retorna 403
    session["orgao_id"] = outro_orgao.id
    session.save()
    assert client.get("/api/solicitantes/buscar?q=Joana").status_code == 403
