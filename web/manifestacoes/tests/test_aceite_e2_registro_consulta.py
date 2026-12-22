import re
from datetime import timedelta

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection
from django.utils import timezone


@pytest.mark.django_db
def test_rf_por_01_registro_identificado_protocolo_codigo_email():
    """RF-POR-01: registro identificado gera protocolo único, código de acesso e envia e-mail."""
    from manifestacoes.models import Manifestacao, TermoLgpdVersao
    from manifestacoes.servicos import registrar_manifestacao
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD oficial.", ativo=True)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação Pública")

    resultado = registrar_manifestacao(
        orgao=orgao,
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto,
        identificacao="identificada",
        descricao="Poste apagado na esquina principal.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Maria Silva",
            "cpf": "52998224725",
            "email": "maria@exemplo.com",
            "aceite_lgpd": True,
        },
    )

    assert re.fullmatch(r"\d{10}", resultado.protocolo)
    assert len(resultado.codigo_acesso) == 8
    manif = Manifestacao.todos_orgaos.get(id=resultado.manifestacao.id)
    assert resultado.codigo_acesso not in manif.codigo_acesso_hash
    assert len(mail.outbox) == 1
    assert resultado.protocolo in mail.outbox[0].body
    assert resultado.codigo_acesso in mail.outbox[0].body


@pytest.mark.django_db
def test_rn_por_02_manifestacao_anonima_sem_dados_pessoais():
    """RN-POR-02: manifestação anônima não coleta nem grava solicitante."""
    from manifestacoes.models import Manifestacao, Solicitante
    from manifestacoes.servicos import registrar_manifestacao
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Limpeza Urbana")

    resultado = registrar_manifestacao(
        orgao=orgao,
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto,
        identificacao="anonima",
        descricao="Entulho descartado na calçada.",
    )

    assert resultado.manifestacao.solicitante is None
    assert Solicitante.todos_orgaos.count() == 0

    solicitante = Solicitante.todos_orgaos.create(orgao=orgao, tipo_pessoa="fisica", nome="Teste")
    with pytest.raises(IntegrityError):
        Manifestacao.todos_orgaos.create(
            orgao=orgao,
            protocolo="2026999901",
            codigo_acesso_hash="hash",
            fluxo="ouvidoria",
            tipo="reclamacao",
            assunto=assunto,
            canal="web",
            identificacao="anonima",
            solicitante=solicitante,
            descricao="Bloqueada no banco",
            prazo_final=timezone.localdate(),
        )


@pytest.mark.django_db
def test_rn_por_02_manifestacao_sigilosa_mascarada_para_setor():
    """RN-POR-02: setor vê 'manifestante sigiloso' e só o ouvidor vê a identidade."""
    from manifestacoes.models import TermoLgpdVersao
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_solicitante import obter_solicitante_para_papel
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao
    from nucleo.permissoes import Papel

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD oficial.", ativo=True)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Atendimento")

    resultado = registrar_manifestacao(
        orgao=orgao,
        fluxo="ouvidoria",
        tipo="denuncia",
        assunto=assunto,
        identificacao="sigilosa",
        descricao="Conduta irregular no balcão.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "João Sigiloso",
            "cpf": "52998224725",
            "email": "joao@exemplo.com",
            "aceite_lgpd": True,
        },
    )

    visao_setor = obter_solicitante_para_papel(resultado.manifestacao, Papel.RESPONDENTE)
    assert visao_setor["visivel"] is False
    assert visao_setor["nome"] == "manifestante sigiloso"

    visao_ouvidor = obter_solicitante_para_papel(resultado.manifestacao, Papel.OUVIDOR)
    assert visao_ouvidor["visivel"] is True
    assert visao_ouvidor["nome"] == "João Sigiloso"

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT nome_exibido FROM public.vw_solicitantes_mascarados WHERE manifestacao_id = %s",
            [resultado.manifestacao.id],
        )
        assert cursor.fetchone()[0] == "manifestante sigiloso"


@pytest.mark.django_db
def test_rn_por_03_pedido_lai_nao_pode_ser_anonimo(client):
    """RN-POR-03: pedido de acesso à informação (LAI) não permite envio anônimo."""
    from manifestacoes.servicos import registrar_manifestacao
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Contratos")

    with pytest.raises(ValidationError) as exc:
        registrar_manifestacao(
            orgao=orgao,
            fluxo="lai",
            tipo="pedido_informacao",
            assunto=assunto,
            identificacao="anonima",
            descricao="Cópia do contrato 10/2026.",
        )

    assert "12.527" in str(exc.value) or "lai" in str(exc.value).lower()

    resp = client.get(f"/{orgao.slug}/nova?tipo=pedido_informacao")
    assert resp.status_code == 200
    html = resp.content.decode()
    assert "Lei 12.527" in html or "LAI" in html


@pytest.mark.django_db
def test_rf_por_04_consulta_codigo_errado_mesma_mensagem_inexistente():
    """RF-POR-04: código errado e protocolo inexistente retornam a mesma mensagem."""
    from manifestacoes.models import TermoLgpdVersao, Tramite
    from manifestacoes.servicos import consultar_manifestacao_publica, registrar_manifestacao
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD oficial.", ativo=True)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Transporte")

    resultado = registrar_manifestacao(
        orgao=orgao,
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto,
        identificacao="anonima",
        descricao="Ônibus atrasado.",
    )
    Tramite.todos_orgaos.create(
        orgao=orgao,
        manifestacao=resultado.manifestacao,
        evento="nota_interna",
        texto="Nota sigilosa interna",
        visivel_cidadao=False,
    )

    with pytest.raises(ValidationError) as erro_codigo:
        consultar_manifestacao_publica(orgao, resultado.protocolo, "ERRADO99")

    with pytest.raises(ValidationError) as erro_inexistente:
        consultar_manifestacao_publica(orgao, "2026999999", "ERRADO99")

    assert erro_codigo.value.messages == erro_inexistente.value.messages

    consulta = consultar_manifestacao_publica(orgao, resultado.protocolo, resultado.codigo_acesso)
    assert consulta["manifestacao"].id == resultado.manifestacao.id
    assert all(t.visivel_cidadao for t in consulta["tramites"])
    assert not any(t.texto == "Nota sigilosa interna" for t in consulta["tramites"])


@pytest.mark.django_db
def test_rf_por_05_complementacao_retoma_analise_e_prazo():
    """RF-POR-05: envio de complementação pelo cidadão retorna status para em_analise e retoma o prazo."""
    from manifestacoes.models import Manifestacao
    from manifestacoes.servicos import enviar_complementacao, registrar_manifestacao
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Obras")

    resultado = registrar_manifestacao(
        orgao=orgao,
        fluxo="ouvidoria",
        tipo="solicitacao",
        assunto=assunto,
        identificacao="anonima",
        descricao="Calçada danificada.",
    )
    manif = resultado.manifestacao
    prazo_antes = manif.prazo_final
    Manifestacao.todos_orgaos.filter(id=manif.id).update(
        status="pendente",
        suspensa_desde=timezone.now() - timedelta(days=3),
    )

    atualizada = enviar_complementacao(
        orgao=orgao,
        protocolo=resultado.protocolo,
        codigo_acesso=resultado.codigo_acesso,
        texto="Segue foto e número exato da casa: 120.",
    )

    assert atualizada.status == "em_analise"
    assert atualizada.suspensa_desde is None
    assert atualizada.dias_suspensos >= 3
    assert atualizada.prazo_final >= prazo_antes + timedelta(days=3)
    assert atualizada.tramites.filter(evento="complementacao_recebida", visivel_cidadao=True).exists()


@pytest.mark.django_db
def test_rn_por_07_consentimento_lgpd_registrado_com_data_e_versao():
    """RN-POR-07: registro identificado exige aceite LGPD e guarda data, hora e versão do termo."""
    from manifestacoes.models import TermoLgpdVersao
    from manifestacoes.servicos import registrar_manifestacao
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(
        orgao=orgao, versao="v1.0", texto="Termo de tratamento LGPD.", ativo=True
    )
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Educação")

    with pytest.raises(ValidationError):
        registrar_manifestacao(
            orgao=orgao,
            fluxo="ouvidoria",
            tipo="elogio",
            assunto=assunto,
            identificacao="identificada",
            descricao="Bom atendimento na creche.",
            dados_solicitante={
                "tipo_pessoa": "fisica",
                "nome": "Ana Clara",
                "cpf": "52998224725",
                "email": "ana@exemplo.com",
                "aceite_lgpd": False,
            },
        )

    resultado = registrar_manifestacao(
        orgao=orgao,
        fluxo="ouvidoria",
        tipo="elogio",
        assunto=assunto,
        identificacao="identificada",
        descricao="Bom atendimento na creche.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Ana Clara",
            "cpf": "52998224725",
            "email": "ana@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    solicitante = resultado.manifestacao.solicitante
    assert solicitante.consentimento_em is not None
    assert solicitante.termo_lgpd_versao.versao == "v1.0"


@pytest.mark.django_db
def test_rn_por_14_tipo_sem_valor_padrao_e_definicoes_legais(client):
    """RN-POR-14: tipo não vem pré-selecionado, exibe definições legais e recusa envio sem escolha."""
    from nucleo.models import UF, Assunto, Municipio, Orgao, OrgaoConfiguracao

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Saúde")

    resp_get = client.get(f"/{orgao.slug}/nova")
    assert resp_get.status_code == 200
    html_get = resp_get.content.decode()
    assert 'name="tipo"' in html_get
    assert not re.search(r"<input[^>]*\bchecked\b", html_get)
    assert "Reclamação" in html_get and "Denúncia" in html_get and "Solicitação" in html_get

    resp_post = client.post(
        f"/{orgao.slug}/nova",
        {
            "assunto": assunto.id,
            "identificacao": "anonima",
            "descricao": "Relato sem tipo escolhido.",
        },
    )
    assert resp_post.status_code == 400
    html_post = resp_post.content.decode()
    assert "Reclamação" in html_post and "Denúncia" in html_post
