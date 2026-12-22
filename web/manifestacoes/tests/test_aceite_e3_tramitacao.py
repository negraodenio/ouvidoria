from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.utils import timezone


def _montar_orgao_tramitacao():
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
        nome="Prefeitura Tramitação",
        tipo="prefeitura",
        cnpj="44444444000144",
        municipio=municipio,
        slug="pref-tramitacao",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, prazo_setor_dias=10)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)

    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria Geral", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    obras = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Obras", sigla="OBR", tipo=TipoUnidade.INTERNA, unidade_pai=ouvidoria
    )
    energia = Unidade.todos_orgaos.create(
        orgao=orgao,
        nome="Companhia de Energia",
        sigla="ENE",
        tipo=TipoUnidade.EXTERNA,
        natureza="concessionaria",
        email="energia@concessionaria.com",
    )
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação")

    User = get_user_model()
    user_ouv = User.objects.create_user(
        username="ouv_tra", email="ouv.tra@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidora", email="ouv.tra@exemplo.gov.br", user=user_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    user_obras = User.objects.create_user(
        username="resp_obras_tra", email="obras.tra@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_ana = Pessoa.objects.create(nome="Ana Obras", email="obras.tra@exemplo.gov.br", user=user_obras)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ana, unidade=obras, papel=Papel.RESPONDENTE, inicio=timezone.localdate()
    )

    user_ext = User.objects.create_user(
        username="tec_energia", email="tecnico@energia.com", password="SenhaForte!2026"
    )
    p_ext = Pessoa.objects.create(nome="Técnico Energia", email="tecnico@energia.com", user=user_ext)
    Lotacao.todos_orgaos.create(
        orgao=orgao,
        pessoa=p_ext,
        unidade=energia,
        papel=Papel.RESPONDENTE_EXTERNO,
        inicio=timezone.localdate(),
    )

    return {
        "orgao": orgao,
        "ouvidoria": ouvidoria,
        "obras": obras,
        "energia": energia,
        "assunto": assunto,
        "user_ouv": user_ouv,
        "p_ouv": p_ouv,
        "user_obras": user_obras,
        "p_ana": p_ana,
        "user_ext": user_ext,
        "p_ext": p_ext,
    }


@pytest.mark.django_db
def test_rf_tra_01_encaminhamento_simultaneo_tres_destinos():
    """RF-TRA-01: encaminhar para unidade interna, pessoa e ente externo gera 3 encaminhamentos."""
    from manifestacoes.models import Encaminhamento, Tramite
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_tramitacao import encaminhar_manifestacao

    c = _montar_orgao_tramitacao()
    reg = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["assunto"], identificacao="anonima", descricao="Poste."
    )
    res = encaminhar_manifestacao(
        c["orgao"],
        reg.manifestacao,
        c["p_ouv"],
        destinos=[
            {"unidade": c["obras"]},
            {"unidade": c["obras"], "pessoa": c["p_ana"]},
            {"unidade": c["energia"]},
        ],
        despacho="Atuação coordenada entre obras, servidora Ana e energia.",
    )
    assert len(res["encaminhamentos"]) == 3
    assert Encaminhamento.todos_orgaos.filter(manifestacao=reg.manifestacao).count() == 3
    assert Tramite.todos_orgaos.filter(manifestacao=reg.manifestacao, evento="encaminhamento").count() == 3


@pytest.mark.django_db
def test_rn_tra_02_prazo_proprio_encaminhamento_nao_muda_manifestacao():
    """RN-TRA-02: encaminhamento de 10 dias vence sem alterar o prazo da manifestação."""
    from manifestacoes.models import SituacaoEncaminhamento
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_tramitacao import (
        atualizar_encaminhamentos_vencidos,
        encaminhar_manifestacao,
    )

    c = _montar_orgao_tramitacao()
    reg = registrar_manifestacao(
        c["orgao"], tipo="solicitacao", assunto=c["assunto"], identificacao="anonima", descricao="Troca."
    )
    prazo_manif = reg.manifestacao.prazo_final
    res = encaminhar_manifestacao(
        c["orgao"],
        reg.manifestacao,
        c["p_ouv"],
        destinos=[{"unidade": c["obras"]}],
        despacho="Prazo de 10 dias.",
        prazo_dias=10,
    )
    enc = res["encaminhamentos"][0]
    vencidos = atualizar_encaminhamentos_vencidos(c["orgao"], referencia=enc.prazo_final + timedelta(days=1))
    enc.refresh_from_db()
    reg.manifestacao.refresh_from_db()
    assert enc.situacao == SituacaoEncaminhamento.VENCIDO
    assert enc in vencidos
    assert reg.manifestacao.prazo_final == prazo_manif


@pytest.mark.django_db
def test_rn_tra_03_acesso_ente_externo_login_e_link_expirado(client):
    """RN-TRA-03: login externo vê só sua unidade sem dados sigilosos; link expira após uso ou prazo."""
    from manifestacoes.models import ResultadoParecer
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_atendimento import filtrar_fila_manifestacoes
    from manifestacoes.servicos_tramitacao import (
        consumir_acesso_externo,
        encaminhar_manifestacao,
        gerar_link_acesso_externo,
        validar_token_acesso_externo,
    )

    c = _montar_orgao_tramitacao()
    reg_sig = registrar_manifestacao(
        c["orgao"],
        tipo="denuncia",
        assunto=c["assunto"],
        identificacao="sigilosa",
        descricao="Denúncia com CPF 52998224725 envolvido na fiação.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Denunciante Secreto",
            "cpf": "52998224725",
            "email": "sigilo@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    res = encaminhar_manifestacao(
        c["orgao"],
        reg_sig.manifestacao,
        c["p_ouv"],
        destinos=[{"unidade": c["energia"]}],
        despacho="Avaliar risco na rede elétrica.",
    )
    enc = res["encaminhamentos"][0]

    # Login externo vê apenas encaminhamentos da sua unidade e versão pseudonimizada
    fila_ext = filtrar_fila_manifestacoes(c["orgao"], c["user_ext"])
    assert fila_ext["total"] == 1
    assert fila_ext["itens"][0]["nome_solicitante"] == "manifestante sigiloso"

    # Link seguro emitido no encaminhamento funciona 1 vez e recusa reuso
    token = res["links_externos"][0]["token"]
    payload = validar_token_acesso_externo(token)
    assert "Denunciante Secreto" not in payload["texto_pseudonimizado"]

    consumir_acesso_externo(
        token,
        resultado=ResultadoParecer.RESOLVIDO,
        texto="Equipe técnica isolou o cabo.",
    )
    with pytest.raises(ValidationError):
        consumir_acesso_externo(token, resultado=ResultadoParecer.RESOLVIDO, texto="Reenvio.")

    # Ouvidoria pode gerar novo link; se vencer data, nega acesso
    novo = gerar_link_acesso_externo(c["orgao"], enc, validade_dias=0)
    acesso = novo["acesso"]
    acesso.expira_em = timezone.now() - timedelta(minutes=5)
    acesso.save(update_fields=["expira_em"])
    with pytest.raises(ValidationError):
        validar_token_acesso_externo(novo["token"])


@pytest.mark.django_db
def test_rf_tra_04_mensagens_internas_lida_e_invisivel_cidadao():
    """RF-TRA-04: troca de mensagens internas com marcação de lida nunca aparece ao cidadão."""
    from manifestacoes.servicos import consultar_manifestacao_publica, registrar_manifestacao
    from manifestacoes.servicos_atendimento import enviar_mensagem_interna, marcar_mensagem_lida

    c = _montar_orgao_tramitacao()
    reg = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["assunto"], identificacao="anonima", descricao="Luz."
    )
    msg = enviar_mensagem_interna(
        c["orgao"],
        reg.manifestacao,
        c["p_ouv"],
        "Ana, confirme se a equipe já foi a campo.",
        para_unidade=c["obras"],
        para_pessoa=c["p_ana"],
    )
    assert msg.lida_em is None
    marcar_mensagem_lida(c["orgao"], msg, c["p_ana"])
    msg.refresh_from_db()
    assert msg.lida_em is not None

    consulta = consultar_manifestacao_publica(c["orgao"], reg.protocolo, reg.codigo_acesso)
    assert not any("equipe já foi a campo" in t.texto for t in consulta["tramites"])


@pytest.mark.django_db
def test_rf_tra_05_vinculo_manual_aparece_nas_duas_manifestacoes():
    """RF-TRA-05: vínculo manual 'mesmo fato' é consultável em ambas as manifestações."""
    from manifestacoes.models import TipoVinculo
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_tramitacao import listar_vinculos, vincular_manifestacoes

    c = _montar_orgao_tramitacao()
    m1 = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["assunto"], identificacao="anonima", descricao="Fato A."
    )
    m2 = registrar_manifestacao(
        c["orgao"], tipo="denuncia", assunto=c["assunto"], identificacao="anonima", descricao="Fato B."
    )
    vincular_manifestacoes(
        c["orgao"],
        m1.manifestacao,
        m2.manifestacao,
        tipo=TipoVinculo.MESMO_FATO,
        criado_por=c["p_ouv"],
        justificativa="Mesma ocorrência relatada duas vezes.",
    )
    assert len(listar_vinculos(c["orgao"], m1.manifestacao)) == 1
    assert len(listar_vinculos(c["orgao"], m2.manifestacao)) == 1


@pytest.mark.django_db
def test_rf_tra_06_e_rn_tra_07_cadeia_ida_volta_e_devolucao():
    """RF-TRA-06 e RN-TRA-07: Ouvidoria -> Obras -> Energia -> Obras -> Ouvidoria e devolução."""
    from manifestacoes.models import Encaminhamento, ResultadoParecer, SituacaoEncaminhamento
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_tramitacao import (
        devolver_encaminhamento,
        encaminhar_manifestacao,
        reencaminhar_encaminhamento,
        responder_encaminhamento,
    )
    from nucleo.models import EstadoInterno

    c = _montar_orgao_tramitacao()
    reg = registrar_manifestacao(
        c["orgao"],
        tipo="reclamacao",
        assunto=c["assunto"],
        identificacao="anonima",
        descricao="Rede elétrica.",
    )
    res_ouv = encaminhar_manifestacao(
        c["orgao"],
        reg.manifestacao,
        c["p_ouv"],
        destinos=[{"unidade": c["obras"], "pessoa": c["p_ana"]}],
        despacho="Obras: avaliar caso.",
    )
    enc_obras = res_ouv["encaminhamentos"][0]

    enc_energia = reencaminhar_encaminhamento(
        c["orgao"],
        enc_obras,
        de_pessoa=c["p_ana"],
        para_unidade=c["energia"],
        despacho="Competência elétrica da concessionária.",
    )
    assert enc_energia.encaminhamento_origem_id == enc_obras.id
    enc_obras.refresh_from_db()
    assert enc_obras.situacao == SituacaoEncaminhamento.REENCAMINHADO

    # Resposta da energia retorna para Obras antes da Ouvidoria
    responder_encaminhamento(
        c["orgao"], enc_energia, c["p_ext"], ResultadoParecer.RESOLVIDO, "Religação concluída."
    )
    enc_energia.refresh_from_db()
    enc_obras.refresh_from_db()
    assert enc_energia.situacao == SituacaoEncaminhamento.RESPONDIDO
    assert enc_obras.situacao == SituacaoEncaminhamento.EM_TRATAMENTO

    # Obras devolve parecer à Ouvidoria
    responder_encaminhamento(
        c["orgao"], enc_obras, c["p_ana"], ResultadoParecer.RESOLVIDO, "Confirmado em vistoria."
    )
    enc_obras.refresh_from_db()
    assert enc_obras.situacao == SituacaoEncaminhamento.RESPONDIDO

    # Caso adicional: devolução direta por unidade errada retorna à origem/triagem
    reg_dev = registrar_manifestacao(
        c["orgao"], tipo="solicitacao", assunto=c["assunto"], identificacao="anonima", descricao="Erro."
    )
    enc_errado = encaminhar_manifestacao(
        c["orgao"],
        reg_dev.manifestacao,
        c["p_ouv"],
        destinos=[{"unidade": c["obras"]}],
        despacho="Favor analisar.",
    )["encaminhamentos"][0]
    devolver_encaminhamento(
        c["orgao"], enc_errado, c["p_ana"], despacho="Demanda pertence à Secretaria de Educação."
    )
    enc_errado.refresh_from_db()
    reg_dev.manifestacao.refresh_from_db()
    assert enc_errado.situacao == SituacaoEncaminhamento.DEVOLVIDO
    assert reg_dev.manifestacao.status == EstadoInterno.EM_ANALISE
    assert Encaminhamento.todos_orgaos.filter(manifestacao=reg.manifestacao).count() == 2


@pytest.mark.django_db
def test_rf_tra_08_filtro_situacao_encaminhamento_na_fila_da_unidade():
    """RF-TRA-08: respondente filtra apenas encaminhamentos 'pendente' de sua unidade."""
    from manifestacoes.models import ResultadoParecer, SituacaoEncaminhamento
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_atendimento import filtrar_fila_manifestacoes
    from manifestacoes.servicos_tramitacao import encaminhar_manifestacao, responder_encaminhamento

    c = _montar_orgao_tramitacao()
    m_pend = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["assunto"], identificacao="anonima", descricao="Pendente."
    )
    m_resp = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["assunto"], identificacao="anonima", descricao="Respondido."
    )
    encaminhar_manifestacao(
        c["orgao"],
        m_pend.manifestacao,
        c["p_ouv"],
        destinos=[{"unidade": c["obras"]}],
        despacho="Tratar pendente.",
    )
    enc2 = encaminhar_manifestacao(
        c["orgao"],
        m_resp.manifestacao,
        c["p_ouv"],
        destinos=[{"unidade": c["obras"]}],
        despacho="Tratar respondido.",
    )["encaminhamentos"][0]
    responder_encaminhamento(c["orgao"], enc2, c["p_ana"], ResultadoParecer.RESOLVIDO, "Feito.")

    fila = filtrar_fila_manifestacoes(
        c["orgao"], c["user_obras"], situacao_encaminhamento=SituacaoEncaminhamento.PENDENTE
    )
    assert fila["total"] == 1
    assert fila["itens"][0]["manifestacao"].id == m_pend.manifestacao.id


@pytest.mark.django_db
def test_rn_tra_09_despacho_obrigatorio_em_encaminhamento_reencaminhamento_devolucao():
    """RN-TRA-09: encaminhar, reencaminhar e devolver sem despacho escrito é recusado."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_tramitacao import (
        devolver_encaminhamento,
        encaminhar_manifestacao,
        reencaminhar_encaminhamento,
    )

    c = _montar_orgao_tramitacao()
    reg = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["assunto"], identificacao="anonima", descricao="Teste."
    )
    with pytest.raises(ValidationError):
        encaminhar_manifestacao(
            c["orgao"], reg.manifestacao, c["p_ouv"], destinos=[{"unidade": c["obras"]}], despacho="   "
        )

    enc = encaminhar_manifestacao(
        c["orgao"],
        reg.manifestacao,
        c["p_ouv"],
        destinos=[{"unidade": c["obras"]}],
        despacho="Despacho válido.",
    )["encaminhamentos"][0]

    with pytest.raises(ValidationError):
        reencaminhar_encaminhamento(c["orgao"], enc, c["p_ana"], c["energia"], despacho="")

    with pytest.raises(ValidationError):
        devolver_encaminhamento(c["orgao"], enc, c["p_ana"], despacho=" ")


@pytest.mark.django_db
def test_rf_tra_10_parecer_estruturado_fora_da_atribuicao():
    """RF-TRA-10: parecer estruturado 'fora da atribuição' retorna à triagem com resultado salvo."""
    from manifestacoes.models import ResultadoParecer, SituacaoEncaminhamento
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_tramitacao import encaminhar_manifestacao, responder_encaminhamento
    from nucleo.models import EstadoInterno

    c = _montar_orgao_tramitacao()
    reg = registrar_manifestacao(
        c["orgao"], tipo="solicitacao", assunto=c["assunto"], identificacao="anonima", descricao="Rodovia."
    )
    enc = encaminhar_manifestacao(
        c["orgao"],
        reg.manifestacao,
        c["p_ouv"],
        destinos=[{"unidade": c["obras"]}],
        despacho="Avaliar trecho.",
    )["encaminhamentos"][0]

    responder_encaminhamento(
        c["orgao"],
        enc,
        c["p_ana"],
        resultado=ResultadoParecer.FORA_ATRIBUICAO,
        texto="Trecho pertence ao DER estadual.",
    )
    enc.refresh_from_db()
    reg.manifestacao.refresh_from_db()
    assert enc.situacao == SituacaoEncaminhamento.DEVOLVIDO
    assert enc.parecer_resultado == ResultadoParecer.FORA_ATRIBUICAO
    assert reg.manifestacao.status == EstadoInterno.EM_ANALISE
