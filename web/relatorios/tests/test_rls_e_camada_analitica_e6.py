from datetime import timedelta

import pytest
from django.db import DatabaseError, IntegrityError, OperationalError, connection, transaction
from django.db.utils import ProgrammingError
from django.utils import timezone


@pytest.mark.django_db
def test_rnf_rel_06_camada_analitica_sem_dado_pessoal_somente_leitura_isolamento_e_timeout():
    """RNF-REL-06, RN-ACE-01, RNF-DAD-02: schema analitico sem dado pessoal, só leitura, RLS e timeout."""
    from manifestacoes.models import Manifestacao
    from nucleo.contexto import contexto_orgao
    from nucleo.models import UF, Assunto, Municipio, Orgao, Pessoa, TipoUnidade, Unidade
    from nucleo.verificacoes_schema import (
        listar_colunas_json_nao_autorizadas,
        listar_objetos_sem_comentario,
    )
    from relatorios.models import PainelSalvo
    from relatorios.servicos_analiticos import (
        atualizar_camada_analitica,
        executar_consulta_analitica,
    )

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao_a = Orgao.todos_orgaos.create(
        nome="Órgão E6 A", tipo="prefeitura", cnpj="55556666000111", municipio=municipio, slug="org-e6-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Órgão E6 B", tipo="prefeitura", cnpj="66667777000122", municipio=municipio, slug="org-e6-b"
    )
    assunto_a = Assunto.todos_orgaos.create(orgao=orgao_a, nome="Saúde")
    assunto_b = Assunto.todos_orgaos.create(orgao=orgao_b, nome="Obras")
    Unidade.todos_orgaos.create(orgao=orgao_a, nome="Ouvidoria A", sigla="OUVA", tipo=TipoUnidade.INTERNA)
    Unidade.todos_orgaos.create(orgao=orgao_b, nome="Ouvidoria B", sigla="OUVB", tipo=TipoUnidade.INTERNA)
    pessoa_a = Pessoa.objects.create(nome="Gestor A", email="gestor.e6.a@exemplo.gov.br")
    pessoa_b = Pessoa.objects.create(nome="Gestor B", email="gestor.e6.b@exemplo.gov.br")

    hoje = timezone.localdate()
    manif_a = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000101",
        codigo_acesso_hash="ha",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_a,
        identificacao="identificada",
        descricao="Relato sigiloso de A com CPF 52998224725.",
        prazo_final=hoje + timedelta(days=30),
    )
    Manifestacao.todos_orgaos.create(
        orgao=orgao_b,
        protocolo="2026000101",
        codigo_acesso_hash="hb",
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto_b,
        identificacao="identificada",
        descricao="Relato sigiloso de B.",
        prazo_final=hoje + timedelta(days=30),
    )
    PainelSalvo.todos_orgaos.create(orgao=orgao_a, nome="Painel A", criado_por=pessoa_a)
    PainelSalvo.todos_orgaos.create(orgao=orgao_b, nome="Painel B", criado_por=pessoa_b)

    atualizar_camada_analitica()

    # 1. Nenhuma coluna de nenhuma view/MV do schema analitico pode conter dados pessoais
    termos_proibidos = (
        "nome",
        "cpf",
        "cnpj",
        "email",
        "telefone",
        "relato",
        "descricao",
        "comentario",
        "solicitante",
        "logradouro",
        "token",
    )
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT c.relname, a.attname
            FROM pg_catalog.pg_attribute a
            JOIN pg_catalog.pg_class c ON c.oid = a.attrelid
            JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'analitico'
              AND c.relkind IN ('v', 'm')
              AND a.attnum > 0
              AND NOT a.attisdropped
            ORDER BY c.relname, a.attnum
            """
        )
        colunas_analiticas = cursor.fetchall()
    assert len(colunas_analiticas) > 0
    for tabela, coluna in colunas_analiticas:
        col_low = coluna.lower()
        assert not any(termo in col_low for termo in termos_proibidos), (
            f"Coluna analítica proibida encontrada: {tabela}.{coluna}"
        )

    # 2. Isolamento multi-órgão nas views de analitico (sem WHERE explícito)
    linhas_a = executar_consulta_analitica(
        orgao_a.id, "SELECT manifestacao_id, orgao_id FROM analitico.fato_manifestacoes"
    )
    assert [row["orgao_id"] for row in linhas_a] == [orgao_a.id]
    assert [row["manifestacao_id"] for row in linhas_a] == [manif_a.id]

    # 3. Papel ouvidoria_analitico não lê schema public nem executa escrita
    with pytest.raises((ProgrammingError, OperationalError)):
        executar_consulta_analitica(orgao_a.id, "SELECT id FROM public.manifestacoes LIMIT 1")
    with pytest.raises(DatabaseError):
        executar_consulta_analitica(
            orgao_a.id,
            "INSERT INTO public.paineis_salvos (orgao_id, nome, criado_por_id, fluxo, tipo, canal, "
            "bairro_filtro, periodo_dias, compartilhado, criado_em, atualizado_em) "
            "VALUES (1, 'x', 1, '', '', '', '', 30, true, now(), now())",
        )
    with pytest.raises(ProgrammingError), transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_analitico")
        cursor.execute(
            "INSERT INTO public.paineis_salvos (orgao_id, nome, criado_por_id, fluxo, tipo, canal, "
            "bairro_filtro, periodo_dias, compartilhado, criado_em, atualizado_em) "
            "VALUES (1, 'x', 1, '', '', '', '', 30, true, now(), now())"
        )

    # 4. Consulta acima do tempo máximo é interrompida sem afetar transação normal subsequente
    with pytest.raises(OperationalError):
        executar_consulta_analitica(orgao_a.id, "SELECT pg_sleep(0.3) AS pausa", timeout_ms=50)

    manif_extra = Manifestacao.todos_orgaos.create(
        orgao=orgao_a,
        protocolo="2026000102",
        codigo_acesso_hash="ha2",
        fluxo="ouvidoria",
        tipo="elogio",
        assunto=assunto_a,
        identificacao="anonima",
        descricao="Transacional segue normal após timeout analítico.",
        prazo_final=hoje + timedelta(days=30),
    )
    assert Manifestacao.todos_orgaos.filter(id=manif_extra.id).exists()

    # 5. RLS em public.paineis_salvos sob ouvidoria_app + 3FN + comentários SQL em public e analitico
    with contexto_orgao(orgao_a.id):
        assert list(PainelSalvo.objects.values_list("orgao_id", flat=True)) == [orgao_a.id]

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        cursor.execute("SELECT DISTINCT orgao_id FROM public.paineis_salvos")
        assert [r[0] for r in cursor.fetchall()] == [orgao_a.id]

    with pytest.raises(IntegrityError), transaction.atomic():
        PainelSalvo.todos_orgaos.create(orgao=orgao_a, nome="   ", criado_por=pessoa_a)

    assert listar_objetos_sem_comentario() == []
    assert listar_colunas_json_nao_autorizadas() == []
