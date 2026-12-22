import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone


@pytest.mark.django_db
def test_rf_uni_01_ente_externo_destino_encaminhamento():
    """RF-UNI-01: unidade cadastrada como externa aparece como destino de encaminhamento."""
    from nucleo.models import UF, Municipio, Orgao
    from nucleo.servicos_unidades import criar_unidade, listar_destinos_encaminhamento

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )

    companhia = criar_unidade(orgao=orgao, nome="Companhia de Energia", sigla="ENERG", tipo="externa")
    destinos = list(listar_destinos_encaminhamento(orgao))
    assert companhia in destinos


@pytest.mark.django_db
def test_rf_uni_02_equipe_do_ente_externo():
    """RF-UNI-02: três técnicos vinculados a um ente externo (e multiunidade) ficam disponíveis."""
    from nucleo.models import UF, Municipio, Orgao
    from nucleo.permissoes import Papel
    from nucleo.servicos_unidades import (
        criar_pessoa_e_lotar,
        criar_unidade,
        listar_destinos_encaminhamento,
        listar_pessoas_ativas_unidade,
    )

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    companhia = criar_unidade(orgao=orgao, nome="Companhia de Energia", sigla="ENERG", tipo="externa")
    saneamento = criar_unidade(orgao=orgao, nome="Companhia de Água", sigla="AGUA", tipo="externa")

    tecnicos = []
    for idx in range(1, 4):
        pessoa, _ = criar_pessoa_e_lotar(
            orgao=orgao,
            unidade=companhia,
            nome=f"Técnico {idx}",
            email=f"tec{idx}@energia.com.br",
            papel=Papel.RESPONDENTE_EXTERNO,
            inicio=timezone.localdate(),
        )
        tecnicos.append(pessoa)

    # Uma mesma pessoa pode atuar em mais de uma unidade.
    criar_pessoa_e_lotar(
        orgao=orgao,
        unidade=saneamento,
        nome=tecnicos[0].nome,
        email=tecnicos[0].email,
        papel=Papel.RESPONDENTE_EXTERNO,
        inicio=timezone.localdate(),
    )

    assert companhia in list(listar_destinos_encaminhamento(orgao))
    assert set(listar_pessoas_ativas_unidade(companhia)) == set(tecnicos)
    assert tecnicos[0] in set(listar_pessoas_ativas_unidade(saneamento))


@pytest.mark.django_db
def test_rn_uni_03_tecnico_desligado_preserva_historico():
    """RN-UNI-03: técnico desligado perde o acesso, sai da fila ativa e preserva histórico."""
    from nucleo.models import UF, Lotacao, Municipio, Orgao, Pessoa
    from nucleo.permissoes import Papel
    from nucleo.servicos_unidades import (
        criar_pessoa_e_lotar,
        criar_unidade,
        encerrar_lotacao,
        listar_pessoas_ativas_unidade,
    )

    User = get_user_model()
    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    companhia = criar_unidade(orgao=orgao, nome="Companhia de Energia", sigla="ENERG", tipo="externa")
    user = User.objects.create_user(username="tec1", email="tec1@energia.com.br", password="SenhaForte!123")
    pessoa, lotacao = criar_pessoa_e_lotar(
        orgao=orgao,
        unidade=companhia,
        nome="Técnico Desligado",
        email="tec1@energia.com.br",
        papel=Papel.RESPONDENTE_EXTERNO,
        inicio=timezone.localdate(),
        user=user,
    )

    encerrar_lotacao(lotacao, data_fim=timezone.localdate())

    user.refresh_from_db()
    assert user.is_active is False
    assert pessoa not in list(listar_pessoas_ativas_unidade(companhia))
    assert Pessoa.objects.filter(id=pessoa.id, nome="Técnico Desligado").exists()
    assert Lotacao.todos_orgaos.filter(id=lotacao.id, fim__isnull=False).exists()
