from datetime import timedelta

import pytest
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from manifestacoes.models import (
    AlertaPrazo,
    DestinatarioAlerta,
    JobAgendado,
    Manifestacao,
    NivelAlertaPrazo,
    RecursoLai,
    StatusJob,
)
from nucleo.contexto import contexto_orgao
from nucleo.models import UF, Assunto, Municipio, Orgao
from nucleo.verificacoes_schema import (
    listar_colunas_json_nao_autorizadas,
    listar_objetos_sem_comentario,
)


@pytest.mark.django_db
def test_rls_e_schema_tabelas_e4():
    """RN-ACE-01, RNF-DAD-02: RLS sob ouvidoria_app, constraints SQL e comentários nas tabelas E4."""
    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Órgão E4 A", tipo="prefeitura", cnpj="11112222000111", municipio=municipio, slug="org-e4-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Órgão E4 B", tipo="prefeitura", cnpj="22223333000122", municipio=municipio, slug="org-e4-b"
    )
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="A")
    assunto_b = Assunto.todos_orgaos.create(orgao=orgao_b, nome="B")

    hoje = timezone.localdate()
    manif_a = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000001",
        codigo_acesso_hash="h1",
        fluxo="lai",
        tipo="pedido_informacao",
        assunto=assunto_a,
        identificacao="identificada",
        descricao="Pedido A",
        prazo_final=hoje + timedelta(days=20),
    )
    manif_b = Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026000001",
        codigo_acesso_hash="h2",
        fluxo="lai",
        tipo="pedido_informacao",
        assunto=assunto_b,
        identificacao="identificada",
        descricao="Pedido B",
        prazo_final=hoje + timedelta(days=20),
    )

    RecursoLai.todos_orgaos.create(
        orgao=orgao_a,
        manifestacao=manif_a,
        instancia=1,
        justificativa="Recurso A",
        prazo_decisao=hoje + timedelta(days=5),
    )
    RecursoLai.todos_orgaos.create(
        orgao=orgao_b,
        manifestacao=manif_b,
        instancia=1,
        justificativa="Recurso B",
        prazo_decisao=hoje + timedelta(days=5),
    )
    AlertaPrazo.todos_orgaos.create(
        orgao=orgao_a,
        manifestacao=manif_a,
        nivel=NivelAlertaPrazo.AMARELO,
        destinatario_tipo=DestinatarioAlerta.OUVIDOR,
        data_referencia=hoje,
        mensagem="Alerta A",
    )
    AlertaPrazo.todos_orgaos.create(
        orgao=orgao_b,
        manifestacao=manif_b,
        nivel=NivelAlertaPrazo.AMARELO,
        destinatario_tipo=DestinatarioAlerta.OUVIDOR,
        data_referencia=hoje,
        mensagem="Alerta B",
    )
    job_a = JobAgendado.todos_orgaos.create(
        orgao=orgao_a, tipo="processar_prazos_diarios", executar_em=timezone.now(), status=StatusJob.CONCLUIDO
    )
    JobAgendado.todos_orgaos.create(
        orgao=orgao_b, tipo="processar_prazos_diarios", executar_em=timezone.now(), status=StatusJob.CONCLUIDO
    )
    job_global = JobAgendado.todos_orgaos.create(
        orgao=None, tipo="processar_prazos_diarios", executar_em=timezone.now(), status=StatusJob.CONCLUIDO
    )

    with contexto_orgao(orgao_a.id):
        assert list(RecursoLai.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(AlertaPrazo.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        ids_job = set(JobAgendado.objects.values_list("id", flat=True))
        assert ids_job == {job_a.id, job_global.id}

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        cursor.execute("SELECT DISTINCT orgao_id FROM public.recursos_lai")
        assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]
        cursor.execute("SELECT DISTINCT orgao_id FROM public.alertas_prazo")
        assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]
        cursor.execute("SELECT id FROM public.jobs")
        assert {r[0] for r in cursor.fetchall()} == {job_a.id, job_global.id}

    with pytest.raises(IntegrityError), transaction.atomic():
        RecursoLai.todos_orgaos.create(
            orgao=orgao_a,
            manifestacao=manif_a,
            instancia=2,
            justificativa="   ",
            prazo_decisao=hoje + timedelta(days=5),
        )

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
