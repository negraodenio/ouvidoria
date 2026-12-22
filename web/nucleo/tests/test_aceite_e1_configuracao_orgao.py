from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.db import connection


@pytest.mark.django_db
def test_rf_cfg_01_status_renomeado():
    """RF-CFG-01: órgão renomeia `em_analise` para 'Em apuração' sem mudar estado nem regras internas."""
    from nucleo.models import UF, Municipio, Orgao, OrgaoConfiguracao
    from nucleo.servicos_configuracao import definir_status_exibicao, obter_nome_status

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    config = OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)

    definir_status_exibicao(orgao, estado_interno="em_analise", nome_exibido="Em apuração", cor="#1351b4")

    assert obter_nome_status(orgao, "em_analise") == "Em apuração"
    config.refresh_from_db()
    assert config.prazo_ouvidoria_dias == 30


@pytest.mark.django_db
def test_rf_cfg_02_campo_condicional():
    """RF-CFG-02: campo extra condicionado ao assunto Saúde só aparece quando Saúde é escolhido."""
    from nucleo.models import UF, Assunto, Municipio, Orgao
    from nucleo.servicos_configuracao import criar_campo_formulario, listar_campos_formulario

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    assunto_saude = Assunto.todos_orgaos.create(orgao=orgao, nome="Saúde")
    assunto_educacao = Assunto.todos_orgaos.create(orgao=orgao, nome="Educação")

    criar_campo_formulario(
        orgao=orgao,
        chave="unidade_saude",
        rotulo="Unidade de saúde",
        tipo="texto",
        condicao_assunto=assunto_saude,
    )

    chaves_saude = [c.chave for c in listar_campos_formulario(orgao, assunto=assunto_saude)]
    chaves_educacao = [c.chave for c in listar_campos_formulario(orgao, assunto=assunto_educacao)]

    assert "unidade_saude" in chaves_saude
    assert "unidade_saude" not in chaves_educacao


@pytest.mark.django_db
def test_rf_cfg_02_campo_legal_nao_removivel():
    """RF-CFG-02: sistema impede remover campo legal fixo como o relato."""
    from nucleo.models import UF, CampoFormulario, Municipio, Orgao
    from nucleo.servicos_configuracao import garantir_campos_legais_orgao, remover_campo_formulario

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    garantir_campos_legais_orgao(orgao)
    campo_relato = CampoFormulario.todos_orgaos.get(orgao=orgao, chave="relato")

    with pytest.raises(ValidationError):
        remover_campo_formulario(campo_relato)

    campo_relato.refresh_from_db()
    assert campo_relato.ativo is True


@pytest.mark.django_db
def test_rn_cfg_03_registro_imutavel_tentativa_edicao():
    """RN-CFG-03: relato registrado é imutável; tentativa é recusada indicando nota/reclassificação."""
    from nucleo.servicos_imutabilidade import validar_edicao_relato_registrado

    with pytest.raises(ValidationError) as exc:
        validar_edicao_relato_registrado(registrada=True)

    mensagem = str(exc.value).lower()
    assert "nota" in mensagem or "reclassifica" in mensagem

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT EXISTS (SELECT 1 FROM pg_proc WHERE proname = 'nucleo_impedir_edicao_registro_imutavel')"
        )
        assert cursor.fetchone()[0] is True


@pytest.mark.django_db
def test_rf_cfg_04_prazos_municipio_regra_propria():
    """RF-CFG-04: órgão define 15 dias para o setor e feriado próprio sobre os padrões legais."""
    from nucleo.models import UF, Feriado, Municipio, Orgao, OrgaoConfiguracao
    from nucleo.servicos_configuracao import listar_feriados_orgao, obter_prazo_setor_dias

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, prazo_setor_dias=15)
    Feriado.todos_orgaos.create(orgao=None, data=date(2026, 9, 7), descricao="Independência")
    Feriado.todos_orgaos.create(orgao=orgao, data=date(2026, 1, 25), descricao="Aniversário da cidade")

    assert obter_prazo_setor_dias(orgao) == 15
    datas = {f.data for f in listar_feriados_orgao(orgao)}
    assert datas == {date(2026, 9, 7), date(2026, 1, 25)}


@pytest.mark.django_db
def test_rf_cfg_05_identidade_visual_cor_baixo_contraste():
    """RF-CFG-05: cor primária com contraste abaixo de WCAG AA é recusada sem sobrescrever a atual."""
    from nucleo.models import UF, Municipio, Orgao, OrgaoConfiguracao
    from nucleo.servicos_configuracao import atualizar_identidade_visual

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    config = OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, cor_primaria="#1351b4", cor_fundo="#ffffff")

    with pytest.raises(ValidationError):
        atualizar_identidade_visual(orgao, cor_primaria="#ffffcc", cor_fundo="#ffffff")

    config.refresh_from_db()
    assert config.cor_primaria == "#1351b4"
