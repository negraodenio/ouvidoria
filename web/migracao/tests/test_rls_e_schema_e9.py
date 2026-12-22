from datetime import timedelta

import pytest
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.utils import timezone


@pytest.mark.django_db
def test_rls_e_schema_tabelas_e9():
    """RN-ACE-01, RNF-DAD-02, RNF-CON-04: RLS sob ouvidoria_app, imutabilidade de Tramite e comentários E9."""
    from manifestacoes.models import EventoTramite, Manifestacao, Tramite
    from migracao.models import (
        LinhaImportacaoRecusada,
        LoteImportacao,
        ProtocoloDevolucaoExclusao,
    )
    from nucleo.contexto import contexto_orgao
    from nucleo.models import UF, Assunto, Municipio, Orgao, Pessoa
    from nucleo.verificacoes_schema import (
        listar_colunas_json_nao_autorizadas,
        listar_objetos_sem_comentario,
    )

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Órgão E9 A", tipo="prefeitura", cnpj="11119999000111", municipio=municipio, slug="org-e9-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Órgão E9 B", tipo="prefeitura", cnpj="22228888000122", municipio=municipio, slug="org-e9-b"
    )
    pessoa_a = Pessoa.objects.create(nome="Admin E9 A", email="admin.e9.a@exemplo.gov.br")
    pessoa_b = Pessoa.objects.create(nome="Admin E9 B", email="admin.e9.b@exemplo.gov.br")
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Saúde")

    lote_a = LoteImportacao.todos_orgaos.create(
        orgao=orgao_a, criado_por=pessoa_a, arquivo_nome="a.csv", total_linhas=2, importadas=1, recusadas=1
    )
    lote_b = LoteImportacao.todos_orgaos.create(
        orgao=orgao_b, criado_por=pessoa_b, arquivo_nome="b.csv", total_linhas=1, importadas=0, recusadas=1
    )
    LinhaImportacaoRecusada.todos_orgaos.create(
        orgao=orgao_a, lote=lote_a, numero_linha=2, conteudo_resumido="x", motivo="Data ausente."
    )
    LinhaImportacaoRecusada.todos_orgaos.create(
        orgao=orgao_b, lote=lote_b, numero_linha=2, conteudo_resumido="y", motivo="Tipo inválido."
    )
    ProtocoloDevolucaoExclusao.todos_orgaos.create(
        orgao=orgao_a,
        executado_por=pessoa_a,
        exportacao_sha256="a" * 64,
        exportacao_confirmada_em=timezone.now(),
    )
    ProtocoloDevolucaoExclusao.todos_orgaos.create(
        orgao=orgao_b,
        executado_por=pessoa_b,
        exportacao_sha256="b" * 64,
        exportacao_confirmada_em=timezone.now(),
    )

    with contexto_orgao(orgao_a.id):
        assert list(LoteImportacao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(LinhaImportacaoRecusada.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(ProtocoloDevolucaoExclusao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        for tabela in ("lotes_importacao", "linhas_importacao_recusadas", "protocolos_devolucao_exclusao"):
            cursor.execute(f"SELECT DISTINCT orgao_id FROM public.{tabela}")
            assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]

    # RNF-CON-04: Tramite continua imutável contra DELETE comum no banco
    manif = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000099",
        codigo_acesso_hash="h9",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_a,
        identificacao="anonima",
        descricao="Teste imutabilidade trâmite.",
        prazo_final=timezone.localdate() + timedelta(days=30),
    )
    tramite = Tramite.todos_orgaos.create(
        orgao=orgao_a, manifestacao=manif, evento=EventoTramite.REGISTRO, texto="Registro."
    )
    with pytest.raises(DatabaseError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("DELETE FROM public.tramites WHERE id = %s", [tramite.id])

    with pytest.raises(IntegrityError), transaction.atomic():
        LoteImportacao.todos_orgaos.create(orgao=orgao_a, criado_por=pessoa_a, arquivo_nome="   ")

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
