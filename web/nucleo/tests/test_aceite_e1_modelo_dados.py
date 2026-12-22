import pytest
from django.core.management import call_command
from django.db import connection


@pytest.mark.django_db
def test_rnf_dad_01_revisao_migracao_3fn_sem_json_nao_autorizado():
    """RNF-DAD-01: nenhuma coluna JSON/JSONB fora das exceções da decisão 0006 é aceita."""
    from nucleo.verificacoes_schema import listar_colunas_json_nao_autorizadas

    assert listar_colunas_json_nao_autorizadas() == []

    with connection.cursor() as cursor:
        cursor.execute("CREATE TEMP TABLE _teste_json_indevido (id bigint, dados jsonb)")
        try:
            infracoes = listar_colunas_json_nao_autorizadas(incluir_temporarias=True)
        finally:
            cursor.execute("DROP TABLE _teste_json_indevido")

    assert any("_teste_json_indevido" in item and "dados" in item for item in infracoes)


@pytest.mark.django_db
def test_rnf_dad_02_todo_objeto_banco_comentado():
    """RNF-DAD-02: toda tabela, coluna, view e função do projeto possui comentário em português."""
    from nucleo.verificacoes_schema import listar_objetos_sem_comentario

    assert listar_objetos_sem_comentario() == []

    with connection.cursor() as cursor:
        cursor.execute("CREATE TABLE public._tmp_sem_comentario (id bigint, campo_teste text)")
        try:
            faltando = listar_objetos_sem_comentario()
        finally:
            cursor.execute("DROP TABLE public._tmp_sem_comentario")

    assert any("_tmp_sem_comentario" in item and "campo_teste" in item for item in faltando)


@pytest.mark.django_db
def test_rnf_dad_03_glossario_gerado_do_banco(tmp_path):
    """RNF-DAD-03: comando de glossário lê os comentários do Postgres e gera docs/glossario-dados.md."""
    destino = tmp_path / "glossario-dados.md"
    call_command("gerar_glossario_dados", output=str(destino))

    conteudo = destino.read_text(encoding="utf-8")
    assert "orgaos" in conteudo
    assert "orgao_configuracao" in conteudo
    assert "unidades" in conteudo


@pytest.mark.django_db
def test_rnf_dad_04_endereco_repetido_reaproveita_id():
    """RNF-DAD-04: endereço repetido com mesmo CEP e logradouro reaproveita o mesmo id."""
    from nucleo.models import Endereco
    from nucleo.servicos_endereco import buscar_ou_criar_endereco

    def cliente_stub(cep):
        assert cep == "70040010"
        return {
            "cep": "70040010",
            "uf": "DF",
            "uf_nome": "Distrito Federal",
            "ibge": "5300108",
            "localidade": "Brasília",
            "bairro": "Asa Sul",
            "logradouro": "SBS Quadra 2",
            "lat": "-15.799765",
            "lng": "-47.881234",
        }

    end_1 = buscar_ou_criar_endereco(cep="70040010", logradouro="SBS Quadra 2", cliente_cep=cliente_stub)
    end_2 = buscar_ou_criar_endereco(cep="70040-010", logradouro="SBS Quadra 2", cliente_cep=cliente_stub)

    assert end_1.id == end_2.id
    assert Endereco.objects.filter(cep="70040010", logradouro="SBS Quadra 2").count() == 1


@pytest.mark.django_db
def test_rnf_dad_04_cep_com_zero_inicial_preservado():
    """RNF-DAD-04: CEP 01001000 mantém os 8 dígitos e o zero à esquerda ao gravar e reler."""
    from nucleo.models import Endereco
    from nucleo.servicos_endereco import buscar_ou_criar_endereco

    def cliente_stub(cep):
        assert cep == "01001000"
        return {
            "cep": "01001000",
            "uf": "SP",
            "uf_nome": "São Paulo",
            "ibge": "3550308",
            "localidade": "São Paulo",
            "bairro": "Sé",
            "logradouro": "Praça da Sé",
            "lat": "-23.550309",
            "lng": "-46.634200",
        }

    end = buscar_ou_criar_endereco(cep="01001000", logradouro="Praça da Sé", cliente_cep=cliente_stub)
    recarregado = Endereco.objects.get(id=end.id)

    assert recarregado.cep == "01001000"
    assert len(recarregado.cep) == 8
