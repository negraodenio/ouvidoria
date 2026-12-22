from datetime import timedelta

import pytest
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client
from django.utils import timezone


def _preparar_cenario_e5():
    from django.contrib.auth import get_user_model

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
        nome="Prefeitura E5",
        tipo="prefeitura",
        cnpj="11223344000155",
        municipio=municipio,
        slug="pref-e5",
    )
    cfg = OrgaoConfiguracao.todos_orgaos.create(
        orgao=orgao,
        sms_avisos_ativos=True,
        url_base_portal="https://ouvidoria.exemplo.gov.br",
    )
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)
    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    setor = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Secretaria de Obras", sigla="OBR", tipo=TipoUnidade.INTERNA
    )
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Infraestrutura")

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username="ouv_e5", email="ouv.e5@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor E5", email="ouv.e5@exemplo.gov.br", user=u_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    u_aut = User.objects.create_user(
        username="aut_e5", email="aut.e5@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_aut = Pessoa.objects.create(nome="Autoridade E5", email="aut.e5@exemplo.gov.br", user=u_aut)
    Lotacao.todos_orgaos.create(
        orgao=orgao,
        pessoa=p_aut,
        unidade=ouvidoria,
        papel=Papel.AUTORIDADE_RECURSO,
        inicio=timezone.localdate(),
    )

    return {
        "orgao": orgao,
        "cfg": cfg,
        "setor": setor,
        "assunto": assunto,
        "u_ouv": u_ouv,
        "u_aut": u_aut,
    }


@pytest.mark.django_db
def test_rf_not_01_notificacoes_por_evento_template_orgao_link_e_sms(monkeypatch):
    """RF-NOT-01: cada evento visível ao cidadão enfileira aviso com template do órgão e link."""
    from manifestacoes.servicos import enviar_complementacao, registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from manifestacoes.servicos_recursos import decidir_recurso_lai, interpor_recurso_lai
    from notificacoes.models import (
        CanalNotificacao,
        EventoNotificacao,
        Notificacao,
        StatusNotificacao,
        TemplateNotificacao,
    )
    from notificacoes.servicos import processar_fila_notificacoes

    ctx = _preparar_cenario_e5()
    orgao = ctx["orgao"]

    TemplateNotificacao.todos_orgaos.create(
        orgao=orgao,
        evento=EventoNotificacao.PEDIDO_COMPLEMENTACAO,
        canal=CanalNotificacao.EMAIL,
        assunto="[CUSTOM {orgao}] Complemente {protocolo}",
        corpo="Olá {nome}, seu protocolo {protocolo} precisa de dados: {link_protocolo}",
        ativo=True,
    )

    monkeypatch.setenv("SMS_PROVEDOR", "log")
    monkeypatch.setenv("SMS_CUSTO_CENTAVOS", "15")

    reg = registrar_manifestacao(
        orgao=orgao,
        fluxo="lai",
        tipo="pedido_informacao",
        assunto=ctx["assunto"],
        identificacao="identificada",
        descricao="Solicito relatório de obras.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Carlos Cidadao",
            "cpf": "52998224725",
            "email": "carlos@exemplo.com",
            "contatos": [{"tipo": "telefone", "valor": "11988887777"}],
            "aceite_lgpd": True,
        },
    )
    manif = reg.manifestacao

    # Registro já enviou 1 e-mail imediato (compatibilidade E2) e enfileirou SMS
    notifs_reg = Notificacao.todos_orgaos.filter(manifestacao=manif, evento=EventoNotificacao.REGISTRO)
    assert notifs_reg.filter(canal=CanalNotificacao.EMAIL, status=StatusNotificacao.ENVIADA).exists()
    assert notifs_reg.filter(canal=CanalNotificacao.SMS).exists()
    assert len(mail.outbox) == 1
    assert f"/{orgao.slug}/consultar?protocolo={reg.protocolo}" in mail.outbox[0].body

    # Andamento (encaminhamento), pedido de complementação (template customizado), complementação,
    # prorrogação, resposta intermediária, resposta conclusiva, recurso LAI e decisão de recurso
    executar_acao(
        orgao,
        manif,
        ctx["u_ouv"],
        "encaminhar",
        {"destinos": [{"unidade": ctx["setor"]}], "despacho": "Analisar dados."},
    )
    executar_acao(
        orgao,
        manif,
        ctx["u_ouv"],
        "pedir_complementacao",
        {"texto": "Informe o número da rua."},
    )
    enviar_complementacao(orgao, reg.protocolo, reg.codigo_acesso, "Rua das Flores, 100.")
    executar_acao(
        orgao,
        manif,
        ctx["u_ouv"],
        "prorrogar",
        {"justificativa": "Necessidade de apuração documental."},
    )
    executar_acao(
        orgao,
        manif,
        ctx["u_ouv"],
        "responder_intermediaria",
        {"texto": "Levantamento em curso no setor."},
    )
    res_concl = executar_acao(
        orgao,
        manif,
        ctx["u_ouv"],
        "responder_conclusiva",
        {
            "texto": "Acesso negado parcialmente por sigilo fiscal.",
            "justificativa_pendencia": "Consolidação direta pela ouvidoria.",
        },
    )
    assert res_concl.get("pesquisa_token")

    recurso = interpor_recurso_lai(orgao, reg.protocolo, reg.codigo_acesso, "Recorro do indeferimento.")
    decidir_recurso_lai(orgao, recurso, ctx["u_aut"], "deferido", "Recurso provido.")

    eventos_enfileirados = set(
        Notificacao.todos_orgaos.filter(manifestacao=manif, canal=CanalNotificacao.EMAIL).values_list(
            "evento", flat=True
        )
    )
    assert eventos_enfileirados >= {
        EventoNotificacao.REGISTRO,
        EventoNotificacao.ANDAMENTO,
        EventoNotificacao.PEDIDO_COMPLEMENTACAO,
        EventoNotificacao.PRORROGACAO,
        EventoNotificacao.RESPOSTA_INTERMEDIARIA,
        EventoNotificacao.RESPOSTA_CONCLUSIVA,
        EventoNotificacao.RECURSO,
        EventoNotificacao.DECISAO_RECURSO,
    }

    notif_comp = Notificacao.todos_orgaos.get(
        manifestacao=manif,
        evento=EventoNotificacao.PEDIDO_COMPLEMENTACAO,
        canal=CanalNotificacao.EMAIL,
    )
    assert notif_comp.assunto == f"[CUSTOM Prefeitura E5] Complemente {reg.protocolo}"
    assert f"https://ouvidoria.exemplo.gov.br/{orgao.slug}/consultar?protocolo={reg.protocolo}" in (
        notif_comp.corpo
    )

    resumo = processar_fila_notificacoes(orgao=orgao)
    assert resumo["enviadas"] >= 1
    sms_enviado = Notificacao.todos_orgaos.filter(
        manifestacao=manif, canal=CanalNotificacao.SMS, status=StatusNotificacao.ENVIADA
    ).first()
    assert sms_enviado is not None
    assert sms_enviado.custo_centavos == 15

    # Manifestação anônima não gera notificação sem destinatário e não falha
    reg_anon = registrar_manifestacao(
        orgao=orgao,
        tipo="reclamacao",
        assunto=ctx["assunto"],
        identificacao="anonima",
        descricao="Denúncia anônima sem contato.",
    )
    assert not Notificacao.todos_orgaos.filter(manifestacao=reg_anon.manifestacao).exists()


@pytest.mark.django_db
def test_rnf_not_02_retentativa_ate_3_vezes_e_registro_de_falhas():
    """RNF-NOT-02: provedor indisponível executa 3 retentativas (4 tentativas no total) e registra falhas."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from notificacoes.models import EventoNotificacao, Notificacao, StatusNotificacao, TentativaNotificacao
    from notificacoes.servicos import processar_fila_notificacoes

    ctx = _preparar_cenario_e5()
    ctx["cfg"].sms_avisos_ativos = False
    ctx["cfg"].save(update_fields=["sms_avisos_ativos"])
    orgao = ctx["orgao"]

    reg = registrar_manifestacao(
        orgao=orgao,
        tipo="solicitacao",
        assunto=ctx["assunto"],
        identificacao="identificada",
        descricao="Solicitação de poda de árvore.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Ana Lima",
            "cpf": "52998224725",
            "email": "ana@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    executar_acao(
        orgao,
        reg.manifestacao,
        ctx["u_ouv"],
        "responder_intermediaria",
        {"texto": "Equipe acionada."},
    )
    notif = Notificacao.todos_orgaos.get(
        manifestacao=reg.manifestacao, evento=EventoNotificacao.RESPOSTA_INTERMEDIARIA
    )

    def provedor_indisponivel(destino, assunto, corpo):
        raise RuntimeError("SMTP indisponível no provedor")

    t0 = timezone.now()
    for rodada in range(1, 5):
        momento = t0 + timedelta(hours=rodada)
        processar_fila_notificacoes(orgao=orgao, referencia=momento, provedor_email=provedor_indisponivel)
        notif.refresh_from_db()
        assert notif.tentativas == rodada
        if rodada < 4:
            assert notif.status == StatusNotificacao.FALHA
        else:
            assert notif.status == StatusNotificacao.ESGOTADA

    tentativas = list(
        TentativaNotificacao.todos_orgaos.filter(notificacao=notif).order_by("numero_tentativa")
    )
    assert len(tentativas) == 4
    assert [t.numero_tentativa for t in tentativas] == [1, 2, 3, 4]
    assert all(not t.sucesso and "SMTP indisponível" in t.erro for t in tentativas)

    # Novo evento: falha na 1ª tentativa e recupera na 2ª usando comando processar_notificacoes
    executar_acao(
        orgao,
        reg.manifestacao,
        ctx["u_ouv"],
        "responder_conclusiva",
        {"texto": "Poda concluída."},
    )
    notif_conc = Notificacao.todos_orgaos.get(
        manifestacao=reg.manifestacao, evento=EventoNotificacao.RESPOSTA_CONCLUSIVA
    )
    processar_fila_notificacoes(
        orgao=orgao,
        referencia=timezone.now() + timedelta(seconds=1),
        provedor_email=provedor_indisponivel,
    )
    notif_conc.refresh_from_db()
    assert notif_conc.status == StatusNotificacao.FALHA
    assert notif_conc.tentativas == 1

    notif_conc.proxima_tentativa_em = timezone.now() - timedelta(minutes=1)
    notif_conc.save(update_fields=["proxima_tentativa_em"])
    call_command("processar_notificacoes", orgao=orgao.slug)

    notif_conc.refresh_from_db()
    assert notif_conc.status == StatusNotificacao.ENVIADA
    assert notif_conc.tentativas == 2
    assert notif_conc.enviado_em is not None


@pytest.mark.django_db
def test_rf_not_04_pesquisa_satisfacao_link_unico_nao_repetivel():
    """RF-NOT-04: pesquisa criada na resposta conclusiva aceita 1 envio e exibe avaliação salva ao reabrir."""
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from notificacoes.models import EventoNotificacao, Notificacao, PesquisaSatisfacao
    from notificacoes.servicos_pesquisa import responder_pesquisa_satisfacao

    ctx = _preparar_cenario_e5()
    orgao = ctx["orgao"]

    reg = registrar_manifestacao(
        orgao=orgao,
        tipo="elogio",
        assunto=ctx["assunto"],
        identificacao="identificada",
        descricao="Atendimento cordial no posto.",
        dados_solicitante={
            "tipo_pessoa": "fisica",
            "nome": "Joao Souza",
            "cpf": "52998224725",
            "email": "joao@exemplo.com",
            "aceite_lgpd": True,
        },
    )
    res = executar_acao(
        orgao,
        reg.manifestacao,
        ctx["u_ouv"],
        "responder_conclusiva",
        {"texto": "Agradecemos o elogio."},
    )
    token = res["pesquisa_token"]
    assert token

    pesquisa = PesquisaSatisfacao.todos_orgaos.get(manifestacao=reg.manifestacao)
    assert pesquisa.respondido_em is None
    assert token not in pesquisa.token_hash

    notif = Notificacao.todos_orgaos.get(
        manifestacao=reg.manifestacao, evento=EventoNotificacao.RESPOSTA_CONCLUSIVA, canal="email"
    )
    assert f"/{orgao.slug}/pesquisa/{token}" in notif.corpo

    client = Client()
    resp_api = client.post(
        f"/api/public/{orgao.slug}/pesquisa/{token}",
        data='{"nota": 5, "resolvido": true, "comentario": "Excelente retorno."}',
        content_type="application/json",
    )
    assert resp_api.status_code == 200
    assert resp_api.json()["nota"] == 5

    # Segunda tentativa de resposta bloqueada via API (409) e via serviço (ValidationError)
    resp_repetido = client.post(
        f"/api/public/{orgao.slug}/pesquisa/{token}",
        data='{"nota": 1, "resolvido": false, "comentario": "Tentativa alteracao."}',
        content_type="application/json",
    )
    assert resp_repetido.status_code == 409

    with pytest.raises(ValidationError):
        responder_pesquisa_satisfacao(orgao, token, nota=2, resolvido=False, comentario="Duplicada")

    pesquisa.refresh_from_db()
    assert pesquisa.nota == 5
    assert pesquisa.resolvido is True
    assert pesquisa.comentario == "Excelente retorno."

    # Reabrir link pelo navegador exibe avaliação salva e sem formulário de envio
    resp_get = client.get(f"/{orgao.slug}/pesquisa/{token}")
    assert resp_get.status_code == 200
    html = resp_get.content.decode("utf-8")
    assert "Excelente retorno." in html
    assert "5" in html
    assert "form" not in html.lower() or "data-pesquisa-respondida" in html
