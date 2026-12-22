import pytest
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.utils import timezone

from manifestacoes.models import Manifestacao, Solicitante, Tramite
from nucleo.contexto import contexto_orgao
from nucleo.models import UF, Assunto, Municipio, Orgao


def _criar_orgaos_e_assuntos():
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Prefeitura A", tipo="prefeitura", cnpj="11111111000111", municipio=municipio, slug="pref-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Prefeitura B", tipo="prefeitura", cnpj="22222222000122", municipio=municipio, slug="pref-b"
    )
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Saúde A")
    assunto_b = Assunto.todos_orgaos.create(orgao=orgao_b, nome="Saúde B")
    return orgao_a, orgao_b, assunto_a, assunto_b


@pytest.mark.django_db
def test_rls_isolamento_manifestacoes_e_solicitantes():
    """RN-ACE-01: RLS sob ouvidoria_app e OrgaoManager isolam manifestacoes, solicitantes e tramites."""
    orgao_a, orgao_b, assunto_a, assunto_b = _criar_orgaos_e_assuntos()
    sol_a = Solicitante.todos_orgaos.create(orgao=orgao_a, tipo_pessoa="fisica", nome="Pessoa A")
    sol_b = Solicitante.todos_orgaos.create(orgao=orgao_b, tipo_pessoa="fisica", nome="Pessoa B")
    manif_a = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000001",
        codigo_acesso_hash="h1",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_a,
        identificacao="identificada",
        solicitante=sol_a,
        descricao="Relato A",
        prazo_final=timezone.localdate(),
    )
    manif_b = Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026000001",
        codigo_acesso_hash="h2",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_b,
        identificacao="identificada",
        solicitante=sol_b,
        descricao="Relato B",
        prazo_final=timezone.localdate(),
    )
    Tramite.todos_orgaos.create(
        orgao=orgao_a, manifestacao=manif_a, evento="registro", texto="A", visivel_cidadao=True
    )
    Tramite.todos_orgaos.create(
        orgao=orgao_b, manifestacao=manif_b, evento="registro", texto="B", visivel_cidadao=True
    )

    with contexto_orgao(orgao_a.id):
        assert list(Manifestacao.objects.values_list("id", flat=True)) == [manif_a.id]
        assert list(Solicitante.objects.values_list("id", flat=True)) == [sol_a.id]
        assert list(Tramite.objects.values_list("manifestacao_id", flat=True)) == [manif_a.id]

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        cursor.execute("SELECT id FROM manifestacoes")
        assert [r[0] for r in cursor.fetchall()] == [manif_a.id]
        cursor.execute("SELECT nome_exibido FROM vw_solicitantes_mascarados")
        assert [r[0] for r in cursor.fetchall()] == ["Pessoa A"]


@pytest.mark.django_db
def test_funcao_protocolo_e_constraints_imutabilidade():
    """RF-POR-01, RN-POR-03, RN-CFG-03: protocolo atômico, bloqueio LAI anônima e imutabilidade no banco."""
    orgao_a, orgao_b, assunto_a, _ = _criar_orgaos_e_assuntos()

    with connection.cursor() as cursor:
        cursor.execute("SELECT public.manifestacoes_gerar_protocolo(%s, %s::smallint)", [orgao_a.id, 2026])
        p1 = cursor.fetchone()[0]
        cursor.execute("SELECT public.manifestacoes_gerar_protocolo(%s, %s::smallint)", [orgao_a.id, 2026])
        p2 = cursor.fetchone()[0]
        cursor.execute("SELECT public.manifestacoes_gerar_protocolo(%s, %s::smallint)", [orgao_b.id, 2026])
        pb1 = cursor.fetchone()[0]

    assert p1 == "2026000001"
    assert p2 == "2026000002"
    assert pb1 == "2026000001"

    with pytest.raises(IntegrityError), transaction.atomic():
        Manifestacao.todos_orgaos.create(
            orgao=orgao_a,
            protocolo="2026000099",
            codigo_acesso_hash="h",
            fluxo="lai",
            tipo="pedido_informacao",
            assunto=assunto_a,
            identificacao="anonima",
            descricao="LAI anônima bloqueada",
            prazo_final=timezone.localdate(),
        )

    manif = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo=p1,
        codigo_acesso_hash="h",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_a,
        identificacao="anonima",
        descricao="Texto original imutável",
        prazo_final=timezone.localdate(),
    )
    tramite = Tramite.todos_orgaos.create(
        orgao=orgao_a, manifestacao=manif, evento="registro", texto="Criada", visivel_cidadao=True
    )

    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("UPDATE manifestacoes SET descricao = 'Alterado' WHERE id = %s", [manif.id])

    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("UPDATE tramites SET texto = 'Alterado' WHERE id = %s", [tramite.id])
