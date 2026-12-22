import pytest
from django.db import IntegrityError, connection, transaction


@pytest.mark.django_db
def test_rls_e_schema_tabelas_e12():
    """RN-ACE-01, RNF-DAD-02: RLS sob ouvidoria_app, CHECKs, 3FN e comentários nas tabelas E12."""
    from datetime import timedelta
    from decimal import Decimal

    from django.utils import timezone

    from geointeligencia.models import (
        AlertaCriseTerritorial,
        ApoioGeografico,
        BoletimExecutivo,
        EvidenciaResolucao,
        RotaRegional,
    )
    from manifestacoes.models import Manifestacao
    from nucleo.contexto import contexto_orgao
    from nucleo.models import UF, Assunto, Municipio, Orgao, Regiao, TipoUnidade, Unidade
    from nucleo.verificacoes_schema import (
        listar_colunas_json_nao_autorizadas,
        listar_objetos_sem_comentario,
    )

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Prefeitura E12 A",
        tipo="prefeitura",
        cnpj="12121212000112",
        municipio=municipio,
        slug="pref-e12-a",
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Prefeitura E12 B",
        tipo="prefeitura",
        cnpj="23232323000123",
        municipio=municipio,
        slug="pref-e12-b",
    )
    un_a = Unidade.todos_orgaos.create(orgao=orgao_a, nome="Obras A", sigla="OBRA", tipo=TipoUnidade.INTERNA)
    un_b = Unidade.todos_orgaos.create(orgao=orgao_b, nome="Obras B", sigla="OBRB", tipo=TipoUnidade.INTERNA)
    reg_a = Regiao.todos_orgaos.create(orgao=orgao_a, nome="Zona Sul A")
    reg_b = Regiao.todos_orgaos.create(orgao=orgao_b, nome="Zona Norte B")
    ass_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Buraco", unidade_padrao=un_a)
    ass_b = Assunto.todos_orgaos.create(orgao=orgao_b, nome="Iluminação", unidade_padrao=un_b)

    hoje = timezone.localdate()
    m_a = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026001201",
        codigo_acesso_hash="ha12",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=ass_a,
        identificacao="anonima",
        descricao="Buraco A",
        prazo_final=hoje + timedelta(days=30),
        local_lat=Decimal("-23.550520"),
        local_lng=Decimal("-46.633308"),
    )
    m_b = Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026001201",
        codigo_acesso_hash="hb12",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=ass_b,
        identificacao="anonima",
        descricao="Poste B",
        prazo_final=hoje + timedelta(days=30),
        local_lat=Decimal("-23.550520"),
        local_lng=Decimal("-46.633308"),
    )

    ApoioGeografico.todos_orgaos.create(orgao=orgao_a, manifestacao=m_a, email_contato="a@exemplo.com")
    ApoioGeografico.todos_orgaos.create(orgao=orgao_b, manifestacao=m_b, email_contato="b@exemplo.com")
    AlertaCriseTerritorial.todos_orgaos.create(
        orgao=orgao_a,
        titulo="Alagamento A",
        centro_lat=Decimal("-23.550520"),
        centro_lng=Decimal("-46.633308"),
        raio_metros=300,
        ocorrencias=3,
    )
    AlertaCriseTerritorial.todos_orgaos.create(
        orgao=orgao_b,
        titulo="Alagamento B",
        centro_lat=Decimal("-23.550520"),
        centro_lng=Decimal("-46.633308"),
        raio_metros=300,
        ocorrencias=4,
    )
    RotaRegional.todos_orgaos.create(orgao=orgao_a, regiao=reg_a, assunto=ass_a, unidade=un_a)
    RotaRegional.todos_orgaos.create(orgao=orgao_b, regiao=reg_b, assunto=ass_b, unidade=un_b)
    BoletimExecutivo.todos_orgaos.create(
        orgao=orgao_a,
        periodo_inicio=hoje - timedelta(days=7),
        periodo_fim=hoje,
        titulo="Boletim A",
        resumo_texto="Texto A",
    )
    BoletimExecutivo.todos_orgaos.create(
        orgao=orgao_b,
        periodo_inicio=hoje - timedelta(days=7),
        periodo_fim=hoje,
        titulo="Boletim B",
        resumo_texto="Texto B",
    )
    EvidenciaResolucao.todos_orgaos.create(
        orgao=orgao_a,
        manifestacao=m_a,
        tipo_etapa="antes",
        storage_path="orgaos/a/antes.jpg",
        nome_original="antes.jpg",
    )
    EvidenciaResolucao.todos_orgaos.create(
        orgao=orgao_b,
        manifestacao=m_b,
        tipo_etapa="depois",
        storage_path="orgaos/b/depois.jpg",
        nome_original="depois.jpg",
    )

    with contexto_orgao(orgao_a.id):
        assert list(ApoioGeografico.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(AlertaCriseTerritorial.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(RotaRegional.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(BoletimExecutivo.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(EvidenciaResolucao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        for tabela in (
            "apoios_geograficos",
            "alertas_crise_territorial",
            "rotas_regionais",
            "boletins_executivos",
            "evidencias_resolucao",
        ):
            cursor.execute(f"SELECT DISTINCT orgao_id FROM public.{tabela}")
            assert [r[0] for r in cursor.fetchall()] == [orgao_a.id], tabela

    with pytest.raises(IntegrityError), transaction.atomic():
        EvidenciaResolucao.todos_orgaos.create(
            orgao=orgao_a,
            manifestacao=m_a,
            tipo_etapa="invalido",
            storage_path="orgaos/a/x.jpg",
            nome_original="x.jpg",
        )

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
