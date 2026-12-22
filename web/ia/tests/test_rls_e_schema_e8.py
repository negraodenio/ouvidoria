import pytest
from django.db import IntegrityError, connection, transaction


@pytest.mark.django_db
def test_rls_e_schema_tabelas_e8():
    """RN-ACE-01, RNF-DAD-02: RLS sob ouvidoria_app, 3FN e comentários em ia_sugestoes."""
    from datetime import timedelta

    from django.utils import timezone

    from ia.models import IaSugestao
    from manifestacoes.models import Manifestacao
    from nucleo.contexto import contexto_orgao
    from nucleo.models import UF, Assunto, Municipio, Orgao
    from nucleo.verificacoes_schema import (
        listar_colunas_json_nao_autorizadas,
        listar_objetos_sem_comentario,
    )

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Órgão E8 A", tipo="prefeitura", cnpj="55559999000111", municipio=municipio, slug="org-e8-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Órgão E8 B", tipo="prefeitura", cnpj="66668888000122", municipio=municipio, slug="org-e8-b"
    )
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Saúde")
    assunto_b = Assunto.todos_orgaos.create(orgao=orgao_b, nome="Obras")
    hoje = timezone.localdate()
    manif_a = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000801",
        codigo_acesso_hash="ha8",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_a,
        identificacao="anonima",
        descricao="Demanda A",
        prazo_final=hoje + timedelta(days=30),
    )
    manif_b = Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026000801",
        codigo_acesso_hash="hb8",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_b,
        identificacao="anonima",
        descricao="Demanda B",
        prazo_final=hoje + timedelta(days=30),
    )

    IaSugestao.todos_orgaos.create(
        orgao=orgao_a,
        manifestacao=manif_a,
        tipo_sugestao="resumo",
        conteudo_sugerido="Resumo A",
        texto_enviado_mascarado="Demanda A",
    )
    IaSugestao.todos_orgaos.create(
        orgao=orgao_b,
        manifestacao=manif_b,
        tipo_sugestao="resumo",
        conteudo_sugerido="Resumo B",
        texto_enviado_mascarado="Demanda B",
    )

    with contexto_orgao(orgao_a.id):
        assert list(IaSugestao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        cursor.execute("SELECT DISTINCT orgao_id FROM public.ia_sugestoes")
        assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]

    with pytest.raises(IntegrityError), transaction.atomic():
        IaSugestao.todos_orgaos.create(
            orgao=orgao_a,
            manifestacao=manif_a,
            tipo_sugestao="resumo",
            conteudo_sugerido="Resumo inválido",
            decisao="invalida",
        )

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
