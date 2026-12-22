from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone


def _montar_cenario_lai():
    from manifestacoes.models import TermoLgpdVersao
    from nucleo.models import (
        UF,
        Assunto,
        Lotacao,
        Municipio,
        Orgao,
        OrgaoConfiguracao,
        Pessoa,
        TipoUnidade,
        Unidade,
    )
    from nucleo.permissoes import Papel

    uf, _ = UF.objects.get_or_create(sigla="SP", defaults={"nome": "São Paulo"})
    municipio, _ = Municipio.objects.get_or_create(
        codigo_ibge="3550308", defaults={"uf": uf, "nome": "São Paulo"}
    )
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura LAI",
        tipo="prefeitura",
        cnpj="55443322000188",
        municipio=municipio,
        slug="pref-lai-e4",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria Geral", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Contratos Públicos")

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username="ouv_lai", email="ouv.lai@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor LAI", email="ouv.lai@exemplo.gov.br", user=u_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    u_aut = User.objects.create_user(
        username="autoridade_lai", email="aut.lai@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_aut = Pessoa.objects.create(nome="Autoridade de Recurso", email="aut.lai@exemplo.gov.br", user=u_aut)
    Lotacao.todos_orgaos.create(
        orgao=orgao,
        pessoa=p_aut,
        unidade=ouvidoria,
        papel=Papel.AUTORIDADE_RECURSO,
        inicio=timezone.localdate(),
    )

    return {
        "orgao": orgao,
        "assunto": assunto,
        "u_ouv": u_ouv,
        "u_aut": u_aut,
        "p_aut": p_aut,
    }


@pytest.mark.django_db
def test_rn_rec_01_prazo_10_dias_da_ciencia_e_recusa_fora_do_prazo():
    """RN-REC-01: ciência há 11 dias recusa recurso LAI exibindo data limite; dentro do prazo aceita."""
    from manifestacoes.models import Manifestacao
    from manifestacoes.servicos import consultar_manifestacao_publica, registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from manifestacoes.servicos_recursos import interpor_recurso_lai
    from nucleo.models import EstadoInterno

    c = _montar_cenario_lai()
    reg = registrar_manifestacao(
        c["orgao"],
        fluxo="lai",
        tipo="pedido_informacao",
        assunto=c["assunto"],
        identificacao="identificada",
        descricao="Solicito íntegra do contrato 99/2026.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Cidadao LAI",
            "cpf": "52998224725",
            "email": "lai@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    executar_acao(
        c["orgao"],
        reg.manifestacao,
        c["u_ouv"],
        "responder_conclusiva",
        {"texto": "Documento sigiloso negado por decreto municipal."},
    )

    # Primeira consulta registra ciência automática da resposta
    consultar_manifestacao_publica(c["orgao"], reg.protocolo, reg.codigo_acesso)
    reg.manifestacao.refresh_from_db()
    assert reg.manifestacao.ciencia_resposta_em is not None

    # Simula ciência vencida (1 dia após o prazo legal ajustado para dia útil)
    from manifestacoes.servicos_prazos import calcular_data_prazo

    hoje = timezone.localdate()
    ciencia_antiga = timezone.now() - timedelta(days=11)
    Manifestacao.todos_orgaos.filter(id=reg.manifestacao.id).update(ciencia_resposta_em=ciencia_antiga)
    data_apos_limite = calcular_data_prazo(c["orgao"], ciencia_antiga.date(), 10) + timedelta(days=1)
    with pytest.raises(ValidationError) as exc:
        interpor_recurso_lai(
            c["orgao"],
            reg.protocolo,
            reg.codigo_acesso,
            justificativa="Recurso fora do prazo.",
            referencia=data_apos_limite,
        )
    assert "prazo" in str(exc.value).lower()
    assert "/" in str(exc.value)  # contém data limite DD/MM/AAAA

    # Ciência dentro dos 10 dias -> aceita e coloca em EM_RECURSO
    Manifestacao.todos_orgaos.filter(id=reg.manifestacao.id).update(
        ciencia_resposta_em=timezone.now() - timedelta(days=3)
    )
    recurso = interpor_recurso_lai(
        c["orgao"],
        reg.protocolo,
        reg.codigo_acesso,
        justificativa="O contrato é público conforme art. 7º da LAI.",
        referencia=hoje,
    )
    reg.manifestacao.refresh_from_db()
    assert recurso.instancia == 1
    assert reg.manifestacao.status == EstadoInterno.EM_RECURSO


@pytest.mark.django_db
def test_rn_rec_02_decisao_em_duas_instancias_e_autoridade():
    """RN-REC-02: autoridade decide em 5 dias; indeferida 1ª instância, cidadão abre 2ª instância."""
    from manifestacoes.models import SituacaoRecursoLai
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from manifestacoes.servicos_recursos import decidir_recurso_lai, interpor_recurso_lai

    c = _montar_cenario_lai()
    reg = registrar_manifestacao(
        c["orgao"],
        fluxo="lai",
        tipo="pedido_informacao",
        assunto=c["assunto"],
        identificacao="identificada",
        descricao="Planilha de diárias de 2026.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Cidadao Recurso",
            "cpf": "52998224725",
            "email": "rec@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    executar_acao(c["orgao"], reg.manifestacao, c["u_ouv"], "responder_conclusiva", {"texto": "Indeferido."})

    rec1 = interpor_recurso_lai(
        c["orgao"], reg.protocolo, reg.codigo_acesso, justificativa="Solicito revisão de 1ª instância."
    )
    assert rec1.prazo_decisao >= timezone.localdate() + timedelta(days=5)

    # Ouvidor comum não pode decidir recurso LAI
    with pytest.raises(PermissionDenied):
        decidir_recurso_lai(c["orgao"], rec1, c["u_ouv"], SituacaoRecursoLai.INDEFERIDO, "Sem autoridade.")

    rec1_dec = decidir_recurso_lai(
        c["orgao"],
        rec1,
        c["u_aut"],
        SituacaoRecursoLai.INDEFERIDO,
        "Mantida negativa pela autoridade de 1ª instância.",
    )
    assert rec1_dec.situacao == SituacaoRecursoLai.INDEFERIDO
    assert rec1_dec.decidido_em is not None

    rec2 = interpor_recurso_lai(
        c["orgao"], reg.protocolo, reg.codigo_acesso, justificativa="Recurso à 2ª instância."
    )
    assert rec2.instancia == 2
    assert rec2.recurso_anterior_id == rec1.id

    rec2_dec = decidir_recurso_lai(
        c["orgao"],
        rec2,
        c["u_aut"],
        SituacaoRecursoLai.DEFERIDO,
        "Recurso provido em 2ª instância; liberar arquivo.",
    )
    assert rec2_dec.situacao == SituacaoRecursoLai.DEFERIDO

    with pytest.raises(ValidationError):
        interpor_recurso_lai(
            c["orgao"], reg.protocolo, reg.codigo_acesso, justificativa="Tentativa de 3ª instância."
        )
