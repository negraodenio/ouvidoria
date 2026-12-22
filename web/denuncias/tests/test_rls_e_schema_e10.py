import pytest
from django.db import IntegrityError, connection, transaction


@pytest.mark.django_db
def test_rls_e_schema_tabelas_e10():
    """RN-ACE-01, RNF-DAD-02: RLS sob ouvidoria_app, 3FN e comentários nas tabelas da E10."""
    from datetime import timedelta

    from django.utils import timezone

    from denuncias.models import ApuracaoDenuncia, ComissaoApuracao, MembroComissao
    from manifestacoes.models import Manifestacao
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
        nome="Estatal E10 A", tipo="estatal", cnpj="11118888000110", municipio=municipio, slug="est-e10-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Estatal E10 B", tipo="estatal", cnpj="22227777000120", municipio=municipio, slug="est-e10-b"
    )
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Assédio Moral")
    assunto_b = Assunto.todos_orgaos.create(orgao=orgao_b, nome="Fraude")
    hoje = timezone.localdate()
    manif_a = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026001001",
        codigo_acesso_hash="ha10",
        fluxo="ouvidoria",
        tipo="denuncia",
        assunto=assunto_a,
        identificacao="sigilosa",
        descricao="Denúncia A",
        prazo_final=hoje + timedelta(days=30),
    )
    manif_b = Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026001001",
        codigo_acesso_hash="hb10",
        fluxo="ouvidoria",
        tipo="denuncia",
        assunto=assunto_b,
        identificacao="sigilosa",
        descricao="Denúncia B",
        prazo_final=hoje + timedelta(days=30),
    )

    com_a = ComissaoApuracao.todos_orgaos.create(orgao=orgao_a, nome="Comissão A")
    com_b = ComissaoApuracao.todos_orgaos.create(orgao=orgao_b, nome="Comissão B")
    p_a = Pessoa.objects.create(nome="Membro A", email="ma.e10@exemplo.gov.br")
    MembroComissao.todos_orgaos.create(orgao=orgao_a, comissao=com_a, pessoa=p_a, papel_comissao="presidente")

    ApuracaoDenuncia.todos_orgaos.create(
        orgao=orgao_a,
        manifestacao=manif_a,
        comissao=com_a,
        categoria="assedio_moral",
        criticidade="alta",
    )
    ApuracaoDenuncia.todos_orgaos.create(
        orgao=orgao_b,
        manifestacao=manif_b,
        comissao=com_b,
        categoria="fraude_corrupcao",
        criticidade="critica",
    )

    with contexto_orgao(orgao_a.id):
        assert list(ComissaoApuracao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(ApuracaoDenuncia.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        cursor.execute("SELECT DISTINCT orgao_id FROM public.apuracoes_denuncia")
        assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]

    with pytest.raises(IntegrityError), transaction.atomic():
        ApuracaoDenuncia.todos_orgaos.create(
            orgao=orgao_a,
            manifestacao=manif_a,
            comissao=com_a,
            categoria="assedio_moral",
            criticidade="invalida",
        )

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
