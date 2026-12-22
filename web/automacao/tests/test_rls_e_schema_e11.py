import pytest
from django.db import IntegrityError, connection, transaction


@pytest.mark.django_db
def test_rls_e_schema_tabelas_e11():
    """RN-ACE-01, RNF-DAD-02: RLS sob ouvidoria_app, 3FN e comentários nas tabelas da E11."""
    from datetime import timedelta

    from django.utils import timezone

    from automacao.models import ExecucaoRegra, RegraAutomacao, ReiteracaoManifestacao
    from manifestacoes.models import Manifestacao
    from nucleo.contexto import contexto_orgao
    from nucleo.models import UF, Assunto, Municipio, Orgao, TipoUnidade, Unidade
    from nucleo.verificacoes_schema import (
        listar_colunas_json_nao_autorizadas,
        listar_objetos_sem_comentario,
    )

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Prefeitura E11 A",
        tipo="prefeitura",
        cnpj="33336666000130",
        municipio=municipio,
        slug="pref-e11-a",
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Prefeitura E11 B",
        tipo="prefeitura",
        cnpj="44445555000140",
        municipio=municipio,
        slug="pref-e11-b",
    )
    un_a = Unidade.todos_orgaos.create(orgao=orgao_a, nome="Parques A", sigla="PAR", tipo=TipoUnidade.INTERNA)
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Poda", unidade_padrao=un_a)
    assunto_b = Assunto.todos_orgaos.create(orgao=orgao_b, nome="Obras")
    hoje = timezone.localdate()
    manif_a = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026001101",
        codigo_acesso_hash="ha11",
        fluxo="ouvidoria",
        tipo="solicitacao",
        assunto=assunto_a,
        identificacao="anonima",
        descricao="Poda A",
        prazo_final=hoje + timedelta(days=30),
    )
    manif_b = Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026001101",
        codigo_acesso_hash="hb11",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_b,
        identificacao="anonima",
        descricao="Obras B",
        prazo_final=hoje + timedelta(days=30),
    )

    regra_a = RegraAutomacao.todos_orgaos.create(
        orgao=orgao_a,
        nome="Regra Poda A",
        gatilho="registro",
        condicao_assunto=assunto_a,
        acao="encaminhar",
        destino_unidade=un_a,
        prazo_acao_dias=10,
    )
    RegraAutomacao.todos_orgaos.create(
        orgao=orgao_b,
        nome="Regra B",
        gatilho="registro",
        acao="avisar",
    )
    ExecucaoRegra.todos_orgaos.create(orgao=orgao_a, regra=regra_a, manifestacao=manif_a, detalhe="OK")
    ReiteracaoManifestacao.todos_orgaos.create(orgao=orgao_a, manifestacao=manif_a, canal="web")
    ReiteracaoManifestacao.todos_orgaos.create(orgao=orgao_b, manifestacao=manif_b, canal="web")

    with contexto_orgao(orgao_a.id):
        assert list(RegraAutomacao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]
        assert list(ReiteracaoManifestacao.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        cursor.execute("SELECT DISTINCT orgao_id FROM public.regras_automacao")
        assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]

    with pytest.raises(IntegrityError), transaction.atomic():
        RegraAutomacao.todos_orgaos.create(
            orgao=orgao_a,
            nome="Regra ilegal",
            gatilho="registro",
            acao="responder_cidadao",
        )

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
