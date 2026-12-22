import pytest
from django.core.exceptions import ValidationError


@pytest.mark.django_db
def test_rf_por_06_anexo_executavel_disfarcado_de_pdf_recusado():
    """RF-POR-06: recusa .exe renomeado para .pdf e > 10 MB; emite URL assinada para válidos."""
    from manifestacoes.servicos_anexos import (
        TAMANHO_MAXIMO_ANEXO_BYTES,
        gerar_url_upload_assinada,
        validar_conteudo_anexo,
    )
    from nucleo.models import UF, Municipio, Orgao

    with pytest.raises(ValidationError):
        validar_conteudo_anexo("comprovante.pdf", b"MZ\x90\x00\x03\x00\x00\x00")

    with pytest.raises(ValidationError):
        validar_conteudo_anexo("grande.pdf", b"%PDF-1.4\n" + (b"0" * TAMANHO_MAXIMO_ANEXO_BYTES))

    mime = validar_conteudo_anexo("comprovante.pdf", b"%PDF-1.4\n%conteudo valido")
    assert mime == "application/pdf"

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    assinado = gerar_url_upload_assinada(
        orgao=orgao,
        nome_arquivo="comprovante.pdf",
        mime_esperado="application/pdf",
        tamanho_bytes=1024,
    )
    assert "url_upload" in assinado and "token" in assinado


@pytest.mark.django_db
def test_rnf_por_08_abuso_acima_de_20_registros_por_ip_em_10_min(client):
    """RNF-POR-08: mais de 20 registros do mesmo IP em 10 minutos são recusados."""
    from manifestacoes.protecao import LimiteRequisicoesExcedido, verificar_e_registrar_limite_ip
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
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Zeladoria")

    for _ in range(20):
        verificar_e_registrar_limite_ip("203.0.113.42", escopo="registro_publico")

    with pytest.raises(LimiteRequisicoesExcedido):
        verificar_e_registrar_limite_ip("203.0.113.42", escopo="registro_publico")

    resp = client.post(
        f"/api/public/{orgao.slug}/manifestacoes",
        data={
            "tipo": "reclamacao",
            "assunto": assunto.id,
            "identificacao": "anonima",
            "descricao": "Tentativa excedente",
            "captcha_token": "ok",
        },
        content_type="application/json",
        REMOTE_ADDR="203.0.113.42",
    )
    assert resp.status_code == 429


@pytest.mark.django_db
def test_rf_por_10_portal_exibe_link_carta_de_servicos(client):
    """RF-POR-10: portal do órgão exibe link para a Carta de Serviços publicada."""
    from nucleo.models import UF, Municipio, Orgao, OrgaoConfiguracao

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(
        orgao=orgao, link_carta_servicos="https://prefeitura.exemplo.gov.br/carta-de-servicos"
    )

    resp = client.get(f"/{orgao.slug}/")
    assert resp.status_code == 200
    html = resp.content.decode()
    assert "Carta de Serviços" in html
    assert "https://prefeitura.exemplo.gov.br/carta-de-servicos" in html


@pytest.mark.django_db
def test_rf_por_11_solicitante_pessoa_juridica_cnpj_validado():
    """RF-POR-11: solicitante pode ser pessoa jurídica com CNPJ validado."""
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
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Alvarás")

    with pytest.raises(ValidationError):
        registrar_manifestacao(
            orgao=orgao,
            fluxo="ouvidoria",
            tipo="reclamacao",
            assunto=assunto,
            identificacao="identificada",
            descricao="Demora no alvará.",
            dados_solicitante={
                "tipo_pessoa": "juridica",
                "nome": "Comércio Esperança Ltda",
                "cnpj": "11222333000100",
                "email": "contato@empresa.com",
                "aceite_lgpd": True,
            },
        )

    resultado = registrar_manifestacao(
        orgao=orgao,
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto,
        identificacao="identificada",
        descricao="Demora no alvará.",
        dados_solicitante={
            "tipo_pessoa": "juridica",
            "nome": "Comércio Esperança Ltda",
            "cnpj": "11.222.333/0001-81",
            "email": "contato@empresa.com",
            "aceite_lgpd": True,
        },
    )
    assert resultado.manifestacao.solicitante.tipo_pessoa == "juridica"
    assert resultado.manifestacao.solicitante.cnpj == "11222333000181"


@pytest.mark.django_db
def test_rf_por_12_solicitante_recorrente_sugerido_no_registro_interno():
    """RF-POR-12: registro interno sugere solicitante existente pelo CPF com total de manifestações."""
    from manifestacoes.models import TermoLgpdVersao
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_solicitante import buscar_solicitantes_existentes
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
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Saúde")

    for idx in range(3):
        registrar_manifestacao(
            orgao=orgao,
            fluxo="ouvidoria",
            tipo="solicitacao",
            assunto=assunto,
            identificacao="identificada",
            canal="presencial",
            descricao=f"Demanda {idx + 1}",
            dados_solicitante={
                "tipo_pessoa": "fisica",
                "nome": "Carlos Recorrente",
                "cpf": "52998224725",
                "email": "carlos@exemplo.com",
                "aceite_lgpd": True,
            },
        )

    sugestoes = buscar_solicitantes_existentes(orgao, "52998224725")
    assert len(sugestoes) == 1
    assert sugestoes[0]["nome"] == "Carlos Recorrente"
    assert sugestoes[0]["total_manifestacoes"] == 3


@pytest.mark.django_db
def test_rf_por_13_endereco_solicitante_separado_do_local_ocorrencia():
    """RF-POR-13: morador do Centro relata ocorrência em outro bairro mantendo endereços distintos."""
    from manifestacoes.models import TermoLgpdVersao
    from manifestacoes.servicos import registrar_manifestacao
    from nucleo.models import Assunto, Orgao, OrgaoConfiguracao
    from nucleo.servicos_endereco import buscar_ou_criar_endereco

    def stub_cep(cep):
        bairros = {
            "01001000": ("Centro", "Praça da Sé"),
            "01310100": ("Vila Nova", "Rua das Palmeiras"),
        }
        bairro, logradouro = bairros[cep]
        return {
            "cep": cep,
            "uf": "SP",
            "uf_nome": "São Paulo",
            "ibge": "3550308",
            "localidade": "São Paulo",
            "bairro": bairro,
            "logradouro": logradouro,
        }

    end_morador = buscar_ou_criar_endereco("01001000", cliente_cep=stub_cep)
    end_ocorrencia = buscar_ou_criar_endereco("01310100", cliente_cep=stub_cep)

    municipio = end_morador.bairro.municipio
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Pavimentação")

    resultado = registrar_manifestacao(
        orgao=orgao,
        fluxo="ouvidoria",
        tipo="reclamacao",
        assunto=assunto,
        identificacao="identificada",
        descricao="Buraco na via.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Morador do Centro",
            "cpf": "52998224725",
            "email": "morador@exemplo.com",
            "endereco": end_morador,
            "aceite_lgpd": True,
        },
        local_ocorrencia=end_ocorrencia,
    )

    assert resultado.manifestacao.solicitante.endereco.bairro.nome == "Centro"
    assert resultado.manifestacao.local_ocorrencia.bairro.nome == "Vila Nova"


@pytest.mark.django_db
def test_rf_por_16_geocodificacao_reversa_tapa_buraco_precisao_15m():
    """RF-POR-16: localização com precisão de 15 m sugere endereço próximo e grava ponto exato só no local."""
    from manifestacoes.models import TermoLgpdVersao
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_geo import geocodificar_reverso_local
    from nucleo.models import Assunto, Orgao, OrgaoConfiguracao, Regiao
    from nucleo.servicos_endereco import buscar_ou_criar_endereco

    def stub_cep(cep):
        assert cep == "01001000"
        return {
            "cep": "01001000",
            "uf": "SP",
            "uf_nome": "São Paulo",
            "ibge": "3550308",
            "localidade": "São Paulo",
            "bairro": "Centro",
            "logradouro": "Rua das Flores",
            "lat": "-23.550309",
            "lng": "-46.634200",
        }

    end_flores = buscar_ou_criar_endereco("01001000", cliente_cep=stub_cep)
    end_moradia = buscar_ou_criar_endereco("01001000", logradouro="Avenida Paulista", cliente_cep=stub_cep)
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=end_flores.bairro.municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    Regiao.todos_orgaos.create(orgao=orgao, nome="Regional Centro")
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Tapa-buraco")

    geo = geocodificar_reverso_local(orgao, lat=-23.550315, lng=-46.634210, precisao_metros=15)
    assert geo["precisao_valida"] is True
    assert geo["exige_ajuste_mapa"] is False
    assert "Rua das Flores" in geo["confirmacao"]
    assert "Centro" in geo["confirmacao"]

    resultado = registrar_manifestacao(
        orgao=orgao,
        fluxo="ouvidoria",
        tipo="solicitacao",
        assunto=assunto,
        identificacao="identificada",
        descricao="Buraco em frente ao nº 120.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Cidadão Móvel",
            "cpf": "52998224725",
            "email": "movel@exemplo.com",
            "endereco": end_moradia,
            "aceite_lgpd": True,
        },
        local_ocorrencia=geo["endereco"],
        local_lat=-23.550315,
        local_lng=-46.634210,
        local_precisao_metros=15,
    )

    assert resultado.manifestacao.local_ocorrencia_id == end_flores.id
    assert resultado.manifestacao.local_precisao_metros == 15
    assert resultado.manifestacao.solicitante.endereco_id == end_moradia.id


@pytest.mark.django_db
def test_rf_por_16_geocodificacao_reversa_precisao_ruim_300m():
    """RF-POR-16: ponto com precisão de 300 m exige ajuste manual no mapa antes de gravar."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_geo import geocodificar_reverso_local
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
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Tapa-buraco")

    geo = geocodificar_reverso_local(orgao, lat=-23.550315, lng=-46.634210, precisao_metros=300)
    assert geo["precisao_valida"] is False
    assert geo["exige_ajuste_mapa"] is True

    with pytest.raises(ValidationError) as exc:
        registrar_manifestacao(
            orgao=orgao,
            fluxo="ouvidoria",
            tipo="solicitacao",
            assunto=assunto,
            identificacao="anonima",
            descricao="Buraco na rua.",
            local_lat=-23.550315,
            local_lng=-46.634210,
            local_precisao_metros=300,
        )

    assert "mapa" in str(exc.value).lower() or "precis" in str(exc.value).lower()
