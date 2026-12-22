import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from manifestacoes.models import TermoLgpdVersao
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


def _criar_painel_base():
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Prefeitura Painel A",
        tipo="prefeitura",
        cnpj="88888888000188",
        municipio=municipio,
        slug="pref-painel-a",
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Prefeitura Painel B",
        tipo="prefeitura",
        cnpj="99999999000199",
        municipio=municipio,
        slug="pref-painel-b",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao_a)
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao_b)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao_a, versao="v1.0", texto="Termo A.", ativo=True)

    ouv_a = Unidade.todos_orgaos.create(
        orgao=orgao_a, nome="Ouvidoria A", sigla="OUVA", tipo=TipoUnidade.INTERNA
    )
    saude_a = Unidade.todos_orgaos.create(
        orgao=orgao_a, nome="Saúde A", sigla="SAUA", tipo=TipoUnidade.INTERNA, unidade_pai=ouv_a
    )
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Saúde")

    User = get_user_model()
    user_ouv = User.objects.create_user(
        username="ouv_api", email="ouv.api@exemplo.gov.br", password="SenhaForte!2026"
    )
    DispositivoTotp.objects.create(
        user=user_ouv,
        segredo="JBSWY3DPEHPK3PXP",
        confirmado=True,
        confirmado_em=timezone.now(),
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor API", email="ouv.api@exemplo.gov.br", user=user_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao_a, pessoa=p_ouv, unidade=ouv_a, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )
    return orgao_a, orgao_b, saude_a, assunto_a, user_ouv


@pytest.mark.django_db
def test_api_interna_manifestacoes_acoes_mensagens_vinculos_e_isolamento(client):
    """RN-ATE-01, RF-ATE-07, RN-ATE-12, RF-TRA-04, RF-TRA-05: API JSON interna e isolamento por sessão."""
    orgao_a, orgao_b, saude_a, assunto_a, user_ouv = _criar_painel_base()

    assert client.get("/api/manifestacoes").status_code == 401

    client.force_login(user_ouv)
    sessao = client.session
    sessao["orgao_id"] = orgao_a.id
    sessao["totp_verificado"] = True
    sessao["ultimo_acesso_ts"] = timezone.now().timestamp()
    sessao.save()

    # Cria dois atendimentos presenciais via POST /api/manifestacoes
    r1 = client.post(
        "/api/manifestacoes",
        data={
            "canal": "presencial",
            "tipo": "reclamacao",
            "assunto": assunto_a.id,
            "identificacao": "identificada",
            "descricao": "Demanda balcão 1.",
            "solicitante": {
                "tipo_pessoa": "fisica",
                "nome": "Joana Presencial",
                "cpf": "52998224725",
                "email": "joana.p@exemplo.com",
                "aceite_lgpd": True,
            },
        },
        content_type="application/json",
    )
    assert r1.status_code == 201
    id1 = r1.json()["id"]

    r2 = client.post(
        "/api/manifestacoes",
        data={
            "canal": "telefone",
            "tipo": "solicitacao",
            "assunto": assunto_a.id,
            "identificacao": "anonima",
            "descricao": "Demanda telefone 2.",
        },
        content_type="application/json",
    )
    assert r2.status_code == 201
    id2 = r2.json()["id"]

    lista = client.get("/api/manifestacoes?canal=presencial")
    assert lista.status_code == 200
    assert lista.json()["total"] == 1

    # Detalhe oculta dados pessoais por padrão; revelar exige motivo
    det = client.get(f"/api/manifestacoes/{id1}")
    assert det.status_code == 200
    assert det.json()["solicitante"]["oculto_por_padrao"] is True

    rev = client.post(
        f"/api/manifestacoes/{id1}/revelar-solicitante",
        data={"motivo": "Conferência de endereço no atendimento."},
        content_type="application/json",
    )
    assert rev.status_code == 200
    assert rev.json()["solicitante"]["cpf"] == "52998224725"

    # Ação encaminhar + mensagem + leitura + vínculo
    acao = client.post(
        f"/api/manifestacoes/{id1}/acoes",
        data={
            "acao": "encaminhar",
            "dados": {"destinos": [{"unidade": saude_a.id}], "despacho": "Analisar na unidade de saúde."},
        },
        content_type="application/json",
    )
    assert acao.status_code == 200
    assert acao.json()["situacao"]["situacao"] == "pendente"

    msg = client.post(
        f"/api/manifestacoes/{id1}/mensagens",
        data={"texto": "Alinhamento interno com a unidade.", "para_unidade_id": saude_a.id},
        content_type="application/json",
    )
    assert msg.status_code == 201
    lida = client.post(f"/api/mensagens/{msg.json()['id']}/ler")
    assert lida.status_code == 200

    vinc = client.post(
        f"/api/manifestacoes/{id1}/vinculos",
        data={"destino_id": id2, "tipo": "mesmo_fato", "justificativa": "Relato duplicado por telefone."},
        content_type="application/json",
    )
    assert vinc.status_code == 201

    # Tentativa em órgão sem lotação retorna 403
    sessao["orgao_id"] = orgao_b.id
    sessao.save()
    assert client.get("/api/manifestacoes").status_code == 403
