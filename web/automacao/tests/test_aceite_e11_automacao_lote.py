from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone


def _preparar_orgao_e11():
    from django.contrib.auth import get_user_model

    from manifestacoes.models import TermoLgpdVersao
    from nucleo.models import (
        UF,
        Assunto,
        DispositivoTotp,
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
        nome="Prefeitura E11",
        tipo="prefeitura",
        cnpj="99993333000155",
        municipio=municipio,
        slug="pref-e11",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)

    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    parques = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Parques e Jardins", sigla="PAR", tipo=TipoUnidade.INTERNA
    )
    obras = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Obras", sigla="OBR", tipo=TipoUnidade.INTERNA
    )
    a_poda = Assunto.todos_orgaos.create(orgao=orgao, nome="Poda de árvore")
    a_buraco = Assunto.todos_orgaos.create(orgao=orgao, nome="Buraco na rua")

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username="ouv_e11", email="ouv.e11@exemplo.gov.br", password="Senha!2026"
    )
    DispositivoTotp.objects.create(
        user=u_ouv, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor E11", email="ouv.e11@exemplo.gov.br", user=u_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    return {
        "orgao": orgao,
        "ouvidoria": ouvidoria,
        "parques": parques,
        "obras": obras,
        "a_poda": a_poda,
        "a_buraco": a_buraco,
        "u_ouv": u_ouv,
        "p_ouv": p_ouv,
    }


@pytest.mark.django_db
def test_rf_aut_01_rn_aut_02_rf_aut_03_regras_quando_se_entao():
    """RF-AUT-01, RN-AUT-02 e RF-AUT-03."""
    from automacao.models import AcaoAutomacao, GatilhoAutomacao
    from automacao.servicos import criar_regra_automacao
    from manifestacoes.models import Encaminhamento, Tramite
    from manifestacoes.servicos import registrar_manifestacao

    ctx = _preparar_orgao_e11()
    orgao = ctx["orgao"]

    # RN-AUT-02: recusa ação que responde ao cidadão automaticamente
    with pytest.raises(ValidationError):
        criar_regra_automacao(
            orgao,
            nome="Resposta proibida",
            gatilho=GatilhoAutomacao.REGISTRO,
            acao="responder_cidadao",
        )

    # RF-AUT-01: regra Poda de árvore -> encaminhar a Parques e Jardins, 10 dias
    criar_regra_automacao(
        orgao,
        nome="Poda de árvore",
        gatilho=GatilhoAutomacao.REGISTRO,
        condicao_assunto=ctx["a_poda"],
        acao=AcaoAutomacao.ENCAMINHAR,
        destino_unidade=ctx["parques"],
        prazo_acao_dias=10,
    )

    reg = registrar_manifestacao(
        orgao=orgao,
        tipo="solicitacao",
        assunto=ctx["a_poda"],
        identificacao="anonima",
        descricao="Solicito poda de árvore na Rua Central.",
    )
    manif = reg.manifestacao

    enc = Encaminhamento.todos_orgaos.get(orgao=orgao, manifestacao=manif)
    assert enc.para_unidade_id == ctx["parques"].id
    assert enc.prazo_final == timezone.localdate() + timedelta(days=10)
    assert enc.automatico is True

    # RF-AUT-03: trâmite explícito com nome da regra
    assert Tramite.todos_orgaos.filter(
        orgao=orgao,
        manifestacao=manif,
        texto__icontains="automático (regra Poda de árvore)",
    ).exists()


@pytest.mark.django_db
def test_rf_lot_01_rf_rei_01_rn_rei_02_lote_e_reiteracao():
    """RF-LOT-01, RF-REI-01 e RN-REI-02."""
    from automacao.models import ReiteracaoManifestacao
    from automacao.servicos import executar_acao_em_lote, reiterar_manifestacao
    from manifestacoes.models import Encaminhamento, Tramite
    from manifestacoes.servicos import registrar_manifestacao

    ctx = _preparar_orgao_e11()
    orgao = ctx["orgao"]

    # RF-LOT-01: 30 reclamações sobre o mesmo buraco encaminhadas em lote para Obras
    manifs = [
        registrar_manifestacao(
            orgao=orgao,
            tipo="reclamacao",
            assunto=ctx["a_buraco"],
            identificacao="anonima",
            descricao=f"Buraco na esquina #{i + 1}.",
        ).manifestacao
        for i in range(30)
    ]

    res_lote = executar_acao_em_lote(
        orgao=orgao,
        manifestacoes_ids=[m.id for m in manifs],
        acao="encaminhar",
        usuario=ctx["u_ouv"],
        pessoa=ctx["p_ouv"],
        unidade_destino=ctx["obras"],
        despacho="Encaminhamento em lote para tapa-buraco.",
    )
    assert res_lote["processadas"] == 30
    assert Encaminhamento.todos_orgaos.filter(orgao=orgao, para_unidade=ctx["obras"]).count() == 30
    for m in manifs:
        assert Tramite.todos_orgaos.filter(orgao=orgao, manifestacao=m).count() >= 2

    # RF-REI-01 e RN-REI-02: reiteração pelo cidadão e escalonamento na 2ª reiteração
    alvo = manifs[0]
    r1 = reiterar_manifestacao(orgao, alvo, canal="web", observacao="Aguardando retorno.")
    assert r1["total_reiteracoes"] == 1
    assert r1["escalada_chefia"] is False

    r2 = reiterar_manifestacao(orgao, alvo, canal="whatsapp", observacao="Segunda cobrança.")
    assert r2["total_reiteracoes"] == 2
    assert r2["escalada_chefia"] is True
    assert ReiteracaoManifestacao.todos_orgaos.filter(
        orgao=orgao, manifestacao=alvo, escalou_chefia=True
    ).exists()
    assert Tramite.todos_orgaos.filter(orgao=orgao, manifestacao=alvo, texto__icontains="chefia").exists()
