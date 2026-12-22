from datetime import date

import pytest
from django.db import DatabaseError, connection, transaction
from django.http import HttpResponse
from django.test import RequestFactory
from django.utils import timezone

from nucleo.contexto import (
    contexto_orgao,
    obter_orgao_id_atual,
    registrar_acesso_negado,
)
from nucleo.middleware import OrgaoMiddleware
from nucleo.models import (
    UF,
    Assunto,
    Auditoria,
    Feriado,
    Municipio,
    Orgao,
    OrgaoConfiguracao,
    StatusExibicao,
    Unidade,
)


def _criar_dois_orgaos():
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
    return orgao_a, orgao_b


@pytest.mark.django_db
def test_manager_fail_closed_sem_orgao_no_contexto():
    """OrgaoManager deve retornar vazio quando não há órgão ativo no contexto."""
    orgao_a, orgao_b = _criar_dois_orgaos()
    Unidade.todos_orgaos.create(orgao=orgao_a, nome="Saúde A", sigla="SAU-A", tipo="interna")
    Assunto.todos_orgaos.create(orgao=orgao_b, nome="Iluminação B")

    assert obter_orgao_id_atual() is None
    assert Orgao.objects.count() == 0
    assert Unidade.objects.count() == 0
    assert Assunto.objects.count() == 0


@pytest.mark.django_db
def test_manager_filtra_por_orgao_e_feriado_nacional():
    """OrgaoManager isola dados do órgão e inclui feriados nacionais no calendário."""
    orgao_a, orgao_b = _criar_dois_orgaos()
    Unidade.todos_orgaos.create(orgao=orgao_a, nome="Saúde A", sigla="SAU-A", tipo="interna")
    Unidade.todos_orgaos.create(orgao=orgao_b, nome="Saúde B", sigla="SAU-B", tipo="interna")
    Feriado.todos_orgaos.create(orgao=None, data=date(2026, 9, 7), descricao="Independência")
    Feriado.todos_orgaos.create(orgao=orgao_a, data=date(2026, 1, 25), descricao="Feriado A")
    Feriado.todos_orgaos.create(orgao=orgao_b, data=date(2026, 3, 19), descricao="Feriado B")

    with contexto_orgao(orgao_a.id):
        assert list(Orgao.objects.values_list("id", flat=True)) == [orgao_a.id]
        assert list(Unidade.objects.values_list("sigla", flat=True)) == ["SAU-A"]
        datas_feriados = set(Feriado.objects.values_list("data", flat=True))
        assert datas_feriados == {date(2026, 9, 7), date(2026, 1, 25)}


@pytest.mark.django_db
def test_middleware_propaga_e_restaura_contexto_orgao():
    """OrgaoMiddleware propaga órgão da sessão para ContextVar/Postgres e limpa ao final."""
    orgao_a, _ = _criar_dois_orgaos()
    rf = RequestFactory()
    request = rf.get("/")
    request.session = {"orgao_id": orgao_a.id}
    capturado = {}

    def view_falsa(_req):
        capturado["contexto"] = obter_orgao_id_atual()
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('app.orgao_id', true)")
            capturado["postgres"] = cursor.fetchone()[0]
        return HttpResponse("ok")

    mw = OrgaoMiddleware(view_falsa)
    resposta = mw(request)

    assert resposta.status_code == 200
    assert capturado == {"contexto": orgao_a.id, "postgres": str(orgao_a.id)}
    assert obter_orgao_id_atual() is None


@pytest.mark.django_db
def test_rls_postgres_bloqueia_leitura_insercao_e_edicao_cruzada():
    """RLS sob papel ouvidoria_app impede SELECT, INSERT e UPDATE de outro órgão."""
    orgao_a, orgao_b = _criar_dois_orgaos()
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao_a)
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao_b)
    unidade_a = Unidade.todos_orgaos.create(orgao=orgao_a, nome="Setor A", sigla="A", tipo="interna")
    unidade_b = Unidade.todos_orgaos.create(orgao=orgao_b, nome="Setor B", sigla="B", tipo="interna")
    StatusExibicao.todos_orgaos.create(orgao=orgao_a, estado_interno="aberta", nome_exibido="Aberta A")
    StatusExibicao.todos_orgaos.create(orgao=orgao_b, estado_interno="aberta", nome_exibido="Aberta B")

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])

        cursor.execute("SELECT id FROM unidades ORDER BY id")
        assert [row[0] for row in cursor.fetchall()] == [unidade_a.id]

        cursor.execute("SELECT orgao_id FROM status_exibicao")
        assert [row[0] for row in cursor.fetchall()] == [orgao_a.id]

        cursor.execute("UPDATE unidades SET nome = 'Alterada' WHERE id = %s", [unidade_b.id])
        assert cursor.rowcount == 0

        with pytest.raises(DatabaseError), transaction.atomic():
            cursor.execute(
                "INSERT INTO assuntos (orgao_id, nome, ativo) VALUES (%s, %s, true)",
                [orgao_b.id, "Invasão RLS"],
            )


@pytest.mark.django_db
def test_auditoria_imutavel_e_registro_acesso_negado():
    """Tabela auditoria bloqueia UPDATE/DELETE por trigger e registra ACESSO_NEGADO via função segura."""
    orgao_a, orgao_b = _criar_dois_orgaos()

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        registrar_acesso_negado("unidades", 999, orgao_id=orgao_a.id, ip="198.51.100.7")

    registro = Auditoria.todos_orgaos.filter(
        orgao=orgao_a, acao="ACESSO_NEGADO", entidade="unidades", entidade_id="999"
    ).last()
    assert registro is not None
    assert registro.ip == "198.51.100.7"
    assert registro.criado_em <= timezone.now()

    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("UPDATE auditoria SET entidade = 'hack' WHERE id = %s", [registro.id])

    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("DELETE FROM auditoria WHERE id = %s", [registro.id])

    assert Auditoria.todos_orgaos.filter(id=registro.id).exists()
    assert orgao_b.id != orgao_a.id
