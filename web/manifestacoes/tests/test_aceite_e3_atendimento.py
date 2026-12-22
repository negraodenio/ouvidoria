from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone


def _montar_cenario_base():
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
        nome="Prefeitura Modelo E3",
        tipo="prefeitura",
        cnpj="33333333000133",
        municipio=municipio,
        slug="pref-modelo-e3",
    )
    cfg = OrgaoConfiguracao.todos_orgaos.create(orgao=orgao)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)

    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria Geral", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    obras = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Obras", sigla="OBR", tipo=TipoUnidade.INTERNA, unidade_pai=ouvidoria
    )
    saneamento = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Saneamento", sigla="SAN", tipo=TipoUnidade.INTERNA, unidade_pai=ouvidoria
    )
    energia = Unidade.todos_orgaos.create(
        orgao=orgao,
        nome="Companhia de Energia",
        sigla="ENE",
        tipo=TipoUnidade.EXTERNA,
        natureza="concessionaria",
        email="energia@exemplo.com",
    )
    saude = Assunto.todos_orgaos.create(orgao=orgao, nome="Saúde")
    iluminacao = Assunto.todos_orgaos.create(orgao=orgao, nome="Iluminação", unidade_padrao=obras)

    User = get_user_model()
    user_ouv = User.objects.create_user(
        username="ouvidor_e3", email="ouvidor.e3@exemplo.gov.br", password="SenhaForte!2026"
    )
    pessoa_ouv = Pessoa.objects.create(nome="Ouvidor E3", email="ouvidor.e3@exemplo.gov.br", user=user_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=pessoa_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    user_resp = User.objects.create_user(
        username="resp_obras_e3", email="obras.e3@exemplo.gov.br", password="SenhaForte!2026"
    )
    pessoa_resp = Pessoa.objects.create(nome="Carlos Obras", email="obras.e3@exemplo.gov.br", user=user_resp)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=pessoa_resp, unidade=obras, papel=Papel.RESPONDENTE, inicio=timezone.localdate()
    )

    return {
        "orgao": orgao,
        "cfg": cfg,
        "ouvidoria": ouvidoria,
        "obras": obras,
        "saneamento": saneamento,
        "energia": energia,
        "saude": saude,
        "iluminacao": iluminacao,
        "user_ouv": user_ouv,
        "pessoa_ouv": pessoa_ouv,
        "user_resp": user_resp,
        "pessoa_resp": pessoa_resp,
    }


@pytest.mark.django_db
def test_rn_ate_01_transicao_invalida_em_encerrada():
    """RN-ATE-01: manifestação encerrada recusa resposta conclusiva sem reabertura prévia."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from nucleo.models import EstadoInterno

    c = _montar_cenario_base()
    reg = registrar_manifestacao(
        c["orgao"],
        tipo="reclamacao",
        assunto=c["saude"],
        identificacao="anonima",
        descricao="Demanda inicial.",
    )
    executar_acao(
        c["orgao"],
        reg.manifestacao,
        c["user_ouv"],
        "arquivar",
        {"justificativa": "Fora da competência municipal."},
    )
    reg.manifestacao.refresh_from_db()
    assert reg.manifestacao.status == EstadoInterno.ENCERRADA

    with pytest.raises((ValidationError, PermissionDenied)):
        executar_acao(
            c["orgao"],
            reg.manifestacao,
            c["user_ouv"],
            "responder_conclusiva",
            {"texto": "Tentativa indevida em manifestação já encerrada."},
        )


@pytest.mark.django_db
def test_rf_ate_02_fila_300_manifestacoes_filtro_combinado():
    """RF-ATE-02: fila de 300 manifestações filtra por Saúde + prazo vencido com paginação."""
    from manifestacoes.models import Manifestacao
    from manifestacoes.servicos_atendimento import filtrar_fila_manifestacoes
    from nucleo.models import Assunto, EstadoInterno

    c = _montar_cenario_base()
    outro_assunto = Assunto.todos_orgaos.create(orgao=c["orgao"], nome="Educação")
    hoje = timezone.localdate()

    lote = []
    for idx in range(300):
        eh_alvo = idx < 12
        lote.append(
            Manifestacao(
                orgao=c["orgao"],
                protocolo=f"2026{idx + 1:06d}",
                codigo_acesso_hash="hash-teste",
                fluxo="ouvidoria",
                tipo="reclamacao",
                assunto=c["saude"] if eh_alvo else outro_assunto,
                canal="web",
                identificacao="anonima",
                descricao=f"Demanda fila #{idx + 1}",
                status=EstadoInterno.ABERTA,
                prazo_final=hoje - timedelta(days=2) if eh_alvo else hoje + timedelta(days=15),
            )
        )
    Manifestacao.todos_orgaos.bulk_create(lote)

    resultado = filtrar_fila_manifestacoes(
        c["orgao"],
        c["user_ouv"],
        assunto_id=c["saude"].id,
        prazo="vencidas",
        pagina=1,
        por_pagina=10,
    )
    assert resultado["total"] == 12
    assert len(resultado["itens"]) == 10
    assert all(item["manifestacao"].assunto_id == c["saude"].id for item in resultado["itens"])


@pytest.mark.django_db
def test_rf_ate_03_triagem_reclassificar_duplicada_e_arquivar():
    """RF-ATE-03: reclassificar preserva original; juntar duplicada aponta para principal com motivo."""
    from manifestacoes.servicos import consultar_manifestacao_publica, registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from nucleo.models import EstadoInterno

    c = _montar_cenario_base()
    m1 = registrar_manifestacao(
        c["orgao"],
        tipo="reclamacao",
        assunto=c["saude"],
        identificacao="anonima",
        descricao="Buraco grande na rua A.",
    )
    m2 = registrar_manifestacao(
        c["orgao"],
        tipo="solicitacao",
        assunto=c["saude"],
        identificacao="anonima",
        descricao="Mesmo buraco na rua A.",
    )

    executar_acao(
        c["orgao"],
        m1.manifestacao,
        c["user_ouv"],
        "reclassificar",
        {
            "tipo": "solicitacao",
            "assunto_id": c["iluminacao"].id,
            "justificativa": "Reclassificada para providência de zeladoria.",
        },
    )
    m1.manifestacao.refresh_from_db()
    assert m1.manifestacao.tipo == "solicitacao"
    assert m1.manifestacao.classificacao_original_tipo == "reclamacao"
    assert m1.manifestacao.classificacao_original_assunto_id == c["saude"].id

    executar_acao(
        c["orgao"],
        m2.manifestacao,
        c["user_ouv"],
        "juntar_duplicada",
        {
            "manifestacao_principal_id": m1.manifestacao.id,
            "justificativa": f"Unificada ao protocolo {m1.protocolo} por tratar do mesmo fato.",
        },
    )
    m2.manifestacao.refresh_from_db()
    assert m2.manifestacao.manifestacao_principal_id == m1.manifestacao.id
    assert m2.manifestacao.status == EstadoInterno.ENCERRADA
    consulta = consultar_manifestacao_publica(c["orgao"], m2.protocolo, m2.codigo_acesso)
    assert any(m1.protocolo in t.texto for t in consulta["tramites"])


@pytest.mark.django_db
def test_rn_ate_04_consolidacao_dois_setores():
    """RN-ATE-04: com 2 setores encaminhados e só 1 respondido, exige justificativa para concluir."""
    from manifestacoes.models import ResultadoParecer
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from manifestacoes.servicos_tramitacao import encaminhar_manifestacao, responder_encaminhamento

    c = _montar_cenario_base()
    reg = registrar_manifestacao(
        c["orgao"],
        tipo="reclamacao",
        assunto=c["saude"],
        identificacao="anonima",
        descricao="Vazamento com risco elétrico.",
    )
    enc = encaminhar_manifestacao(
        c["orgao"],
        reg.manifestacao,
        c["pessoa_ouv"],
        destinos=[{"unidade": c["obras"]}, {"unidade": c["saneamento"]}],
        despacho="Solicitamos vistoria conjunta.",
    )
    responder_encaminhamento(
        c["orgao"], enc["encaminhamentos"][0], c["pessoa_resp"], ResultadoParecer.RESOLVIDO, "Obras atuou."
    )

    with pytest.raises(ValidationError):
        executar_acao(
            c["orgao"],
            reg.manifestacao,
            c["user_ouv"],
            "responder_conclusiva",
            {"texto": "Resposta sem aguardar saneamento."},
        )

    executar_acao(
        c["orgao"],
        reg.manifestacao,
        c["user_ouv"],
        "responder_conclusiva",
        {
            "texto": "Consolidado com retorno de Obras.",
            "justificativa_pendencia": "Saneamento já alinhou atendimento emergencial por ofício.",
        },
    )


@pytest.mark.django_db
def test_rn_ate_05_resposta_intermediaria_nao_encerra_nem_para_prazo():
    """RN-ATE-05: resposta intermediária informa o cidadão e mantém prazo correndo."""
    from manifestacoes.servicos import consultar_manifestacao_publica, registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from nucleo.models import EstadoInterno

    c = _montar_cenario_base()
    reg = registrar_manifestacao(
        c["orgao"],
        tipo="reclamacao",
        assunto=c["saude"],
        identificacao="anonima",
        descricao="Falta de medicamento na UBS.",
    )
    prazo_original = reg.manifestacao.prazo_final

    executar_acao(
        c["orgao"],
        reg.manifestacao,
        c["user_ouv"],
        "responder_intermediaria",
        {"texto": "Secretaria já iniciou compra emergencial."},
    )
    reg.manifestacao.refresh_from_db()
    assert reg.manifestacao.prazo_final == prazo_original
    assert reg.manifestacao.suspensa_desde is None
    assert reg.manifestacao.status != EstadoInterno.ENCERRADA
    assert reg.manifestacao.status != EstadoInterno.RESPONDIDA
    consulta = consultar_manifestacao_publica(c["orgao"], reg.protocolo, reg.codigo_acesso)
    assert any("compra emergencial" in t.texto for t in consulta["tramites"])


@pytest.mark.django_db
def test_rn_ate_06_dados_pessoais_mascarados_para_respondente_setor():
    """RN-ATE-06: respondente do setor vê 'manifestante sigiloso' e nunca vê CPF/e-mail/telefone."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_atendimento import obter_dados_solicitante_painel
    from nucleo.permissoes import Papel

    c = _montar_cenario_base()
    reg_sig = registrar_manifestacao(
        c["orgao"],
        tipo="denuncia",
        assunto=c["saude"],
        identificacao="sigilosa",
        descricao="Irregularidade no atendimento.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Joana Sigilosa",
            "cpf": "52998224725",
            "email": "joana@exemplo.com",
            "contatos": [{"tipo": "telefone", "valor": "11988887777"}],
            "aceite_lgpd": True,
        },
    )
    visao = obter_dados_solicitante_painel(reg_sig.manifestacao, Papel.RESPONDENTE)
    assert visao["nome_exibido"] == "manifestante sigiloso"
    assert visao["pode_revelar"] is False
    assert visao["cpf"] == ""
    assert visao["email"] == ""
    assert visao["contatos"] == []


@pytest.mark.django_db
def test_rf_ate_07_atendimento_presencial_e_telefonico():
    """RF-ATE-07: servidor registra atendimento de balcão/telefone gerando protocolo e canal."""
    from manifestacoes.models import CanalManifestacao
    from manifestacoes.servicos_atendimento import registrar_atendimento_interno

    c = _montar_cenario_base()
    res = registrar_atendimento_interno(
        c["orgao"],
        c["user_ouv"],
        canal=CanalManifestacao.PRESENCIAL,
        tipo="solicitacao",
        assunto=c["saude"],
        identificacao="identificada",
        descricao="Solicitação protocolada no balcão presencial.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Cidadão Balcão",
            "cpf": "52998224725",
            "email": "balcao@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    assert res.manifestacao.canal == CanalManifestacao.PRESENCIAL
    assert len(res.protocolo) == 10


@pytest.mark.django_db
def test_rf_ate_08_modelo_resposta_com_variaveis_automaticas():
    """RF-ATE-08: modelo com {protocolo}, {nome} e {prazo} sai preenchido com dados reais."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_atendimento import criar_modelo_resposta, renderizar_modelo_resposta

    c = _montar_cenario_base()
    reg = registrar_manifestacao(
        c["orgao"],
        tipo="solicitacao",
        assunto=c["saude"],
        identificacao="identificada",
        descricao="Pedido de vistoria.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Marcos Oliveira",
            "cpf": "52998224725",
            "email": "marcos@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    modelo = criar_modelo_resposta(
        c["orgao"],
        titulo="Resposta padrão",
        corpo="Olá {nome}, sobre o protocolo {protocolo}, o prazo final é {prazo}.",
        assunto=c["saude"],
    )
    texto = renderizar_modelo_resposta(modelo, reg.manifestacao, nome_solicitante="Marcos Oliveira")
    assert reg.protocolo in texto
    assert "Marcos Oliveira" in texto
    assert reg.manifestacao.prazo_final.strftime("%d/%m/%Y") in texto


@pytest.mark.django_db
def test_rn_ate_09_reabertura_dentro_e_fora_do_limite():
    """RN-ATE-09: ouvidor reabre em até 30 dias; após 40 dias recusa sugerindo novo registro."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from nucleo.models import EstadoInterno

    c = _montar_cenario_base()
    reg_recente = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["saude"], identificacao="anonima", descricao="Caso 1."
    )
    executar_acao(c["orgao"], reg_recente.manifestacao, c["user_ouv"], "arquivar", {"justificativa": "Fim."})
    executar_acao(
        c["orgao"],
        reg_recente.manifestacao,
        c["user_ouv"],
        "reabrir",
        {"justificativa": "Nova evidência trazida dentro do prazo."},
    )
    reg_recente.manifestacao.refresh_from_db()
    assert reg_recente.manifestacao.status == EstadoInterno.REABERTA

    reg_antiga = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["saude"], identificacao="anonima", descricao="Caso 2."
    )
    executar_acao(c["orgao"], reg_antiga.manifestacao, c["user_ouv"], "arquivar", {"justificativa": "Fim."})
    reg_antiga.manifestacao.encerrada_em = timezone.now() - timedelta(days=40)
    reg_antiga.manifestacao.save(update_fields=["encerrada_em"])

    with pytest.raises(ValidationError) as exc:
        executar_acao(
            c["orgao"],
            reg_antiga.manifestacao,
            c["user_ouv"],
            "reabrir",
            {"justificativa": "Tentativa após 40 dias."},
        )
    assert "novo registro" in str(exc.value).lower()


@pytest.mark.django_db
def test_rn_ate_10_cinco_situacoes_e_atrasada_semaforo_vermelho():
    """RN-ATE-10: cinco situações exibidas configuráveis e atrasada segue Pendente com semáforo vermelho."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_atendimento import filtrar_fila_manifestacoes
    from manifestacoes.servicos_tramitacao import encaminhar_manifestacao
    from nucleo.models import StatusExibicao

    c = _montar_cenario_base()
    StatusExibicao.todos_orgaos.create(
        orgao=c["orgao"], estado_interno="pendente", nome_exibido="Aguardando área externa", cor="#b45309"
    )
    reg = registrar_manifestacao(
        c["orgao"],
        tipo="reclamacao",
        assunto=c["iluminacao"],
        identificacao="anonima",
        descricao="Poste caído.",
    )
    encaminhar_manifestacao(
        c["orgao"],
        reg.manifestacao,
        c["pessoa_ouv"],
        destinos=[{"unidade": c["energia"]}],
        despacho="Verificar poste energizado.",
    )
    reg.manifestacao.prazo_final = timezone.localdate() - timedelta(days=3)
    reg.manifestacao.save(update_fields=["prazo_final"])

    fila = filtrar_fila_manifestacoes(c["orgao"], c["user_ouv"], situacao="pendente")
    assert fila["total"] == 1
    item = fila["itens"][0]
    assert item["situacao"] == "pendente"
    assert item["situacao_exibida"] == "Aguardando área externa"
    assert item["semaforo"] == "vermelho"


@pytest.mark.django_db
def test_rf_ate_11_registro_de_ciencia_na_primeira_abertura():
    """RF-ATE-11: manifestação encaminhada destaca não vista até abrir e grava ciência."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_atendimento import filtrar_fila_manifestacoes, registrar_ciencia
    from manifestacoes.servicos_tramitacao import encaminhar_manifestacao

    c = _montar_cenario_base()
    reg = registrar_manifestacao(
        c["orgao"], tipo="solicitacao", assunto=c["iluminacao"], identificacao="anonima", descricao="Luz."
    )
    encaminhar_manifestacao(
        c["orgao"],
        reg.manifestacao,
        c["pessoa_ouv"],
        destinos=[{"unidade": c["obras"], "pessoa": c["pessoa_resp"]}],
        despacho="Analisar luminária.",
    )

    fila_antes = filtrar_fila_manifestacoes(c["orgao"], c["user_resp"])
    assert fila_antes["itens"][0]["nao_vista"] is True

    ciencia = registrar_ciencia(c["orgao"], reg.manifestacao, c["pessoa_resp"])
    assert ciencia.visto_em is not None

    fila_depois = filtrar_fila_manifestacoes(c["orgao"], c["user_resp"])
    assert fila_depois["itens"][0]["nao_vista"] is False


@pytest.mark.django_db
def test_rf_ate_13_encaminhamento_automatico_sugerir_e_direto():
    """RF-ATE-13: assunto com unidade padrão sugere ou encaminha direto como automático."""
    from manifestacoes.models import Encaminhamento, Tramite
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_tramitacao import obter_sugestao_encaminhamento
    from nucleo.models import ModoEncaminhamentoAssunto

    c = _montar_cenario_base()
    c["cfg"].modo_encaminhamento_assunto = ModoEncaminhamentoAssunto.SUGERIR
    c["cfg"].save(update_fields=["modo_encaminhamento_assunto"])

    reg_sug = registrar_manifestacao(
        c["orgao"],
        tipo="reclamacao",
        assunto=c["iluminacao"],
        identificacao="anonima",
        descricao="Modo sugerir.",
    )
    assert Encaminhamento.todos_orgaos.filter(manifestacao=reg_sug.manifestacao).count() == 0
    sugestao = obter_sugestao_encaminhamento(c["orgao"], reg_sug.manifestacao)
    assert sugestao["unidade"].id == c["obras"].id

    c["cfg"].modo_encaminhamento_assunto = ModoEncaminhamentoAssunto.DIRETO
    c["cfg"].save(update_fields=["modo_encaminhamento_assunto"])

    reg_dir = registrar_manifestacao(
        c["orgao"],
        tipo="reclamacao",
        assunto=c["iluminacao"],
        identificacao="anonima",
        descricao="Modo direto.",
    )
    enc = Encaminhamento.todos_orgaos.get(manifestacao=reg_dir.manifestacao)
    assert enc.para_unidade_id == c["obras"].id
    assert enc.automatico is True
    assert Tramite.todos_orgaos.filter(
        manifestacao=reg_dir.manifestacao, evento="encaminhamento", texto__icontains="automático"
    ).exists()


@pytest.mark.django_db
def test_rn_ate_12_dado_pessoal_revelado_sob_demanda_com_motivo():
    """RN-ATE-12: dados do solicitante vêm ocultos por padrão e revelar exige motivo auditado."""
    from manifestacoes.models import AcessoDadoPessoal
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_atendimento import (
        obter_dados_solicitante_painel,
        revelar_dados_solicitante,
    )
    from nucleo.permissoes import Papel

    c = _montar_cenario_base()
    reg = registrar_manifestacao(
        c["orgao"],
        tipo="reclamacao",
        assunto=c["saude"],
        identificacao="identificada",
        descricao="Caso com sigilo sob demanda.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Paulo Henrique",
            "cpf": "52998224725",
            "email": "paulo@exemplo.com",
            "aceite_lgpd": True,
        },
    )

    oculto = obter_dados_solicitante_painel(reg.manifestacao, Papel.OUVIDOR)
    assert oculto["oculto_por_padrao"] is True
    assert oculto["pode_revelar"] is True
    assert oculto["cpf"] == ""

    with pytest.raises(ValidationError):
        revelar_dados_solicitante(c["orgao"], reg.manifestacao, c["user_ouv"], motivo="   ")

    revelado = revelar_dados_solicitante(
        c["orgao"],
        reg.manifestacao,
        c["user_ouv"],
        motivo="Contato telefônico para confirmar endereço da vistoria.",
        ip="198.51.100.10",
    )
    assert revelado["nome"] == "Paulo Henrique"
    assert revelado["cpf"] == "52998224725"
    acesso = AcessoDadoPessoal.todos_orgaos.get(manifestacao=reg.manifestacao)
    assert "vistoria" in acesso.motivo
    assert acesso.user_id == c["user_ouv"].id
