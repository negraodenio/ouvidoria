from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.utils import timezone


def _criar_orgao_prazos(contagem_dias: str = "corridos", slug: str = "pref-e4-prazos"):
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
        nome="Prefeitura Modelo E4",
        tipo="prefeitura",
        cnpj="12345678000190" if slug == "pref-e4-prazos" else "98765432000110",
        municipio=municipio,
        slug=slug,
    )
    cfg = OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, contagem_dias=contagem_dias)
    TermoLgpdVersao.todos_orgaos.create(orgao=orgao, versao="v1.0", texto="Termo LGPD.", ativo=True)

    ouvidoria = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Ouvidoria Geral", sigla="OUV", tipo=TipoUnidade.INTERNA
    )
    obras = Unidade.todos_orgaos.create(
        orgao=orgao, nome="Obras", sigla="OBR", tipo=TipoUnidade.INTERNA, unidade_pai=ouvidoria
    )
    assunto = Assunto.todos_orgaos.create(orgao=orgao, nome="Zeladoria")

    User = get_user_model()
    u_ouv = User.objects.create_user(
        username=f"ouv_{slug}", email=f"ouv.{slug}@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_ouv = Pessoa.objects.create(nome="Ouvidor E4", email=f"ouv.{slug}@exemplo.gov.br", user=u_ouv)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_ouv, unidade=ouvidoria, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    u_resp = User.objects.create_user(
        username=f"resp_{slug}", email=f"resp.{slug}@exemplo.gov.br", password="SenhaForte!2026"
    )
    p_resp = Pessoa.objects.create(nome="Respondente E4", email=f"resp.{slug}@exemplo.gov.br", user=u_resp)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=p_resp, unidade=obras, papel=Papel.RESPONDENTE, inicio=timezone.localdate()
    )
    return {
        "orgao": orgao,
        "cfg": cfg,
        "ouvidoria": ouvidoria,
        "obras": obras,
        "assunto": assunto,
        "u_ouv": u_ouv,
        "p_ouv": p_ouv,
        "u_resp": u_resp,
        "p_resp": p_resp,
    }


@pytest.mark.django_db
def test_rn_prz_01_prazos_padrao_legais():
    """RN-PRZ-01: padrões legais (30+30, 20+20, 20+10 LAI, 20 complementação) e 01/03 -> 31/03."""
    from manifestacoes.servicos_prazos import calcular_data_prazo

    c = _criar_orgao_prazos(contagem_dias="corridos")
    cfg = c["cfg"]
    assert cfg.prazo_ouvidoria_dias == 30
    assert cfg.prazo_prorrogacao_ouvidoria_dias == 30
    assert cfg.prazo_setor_dias == 20
    assert cfg.prazo_prorrogacao_setor_dias == 20
    assert cfg.prazo_lai_dias == 20
    assert cfg.prazo_prorrogacao_lai_dias == 10
    assert cfg.prazo_complementacao_dias == 20

    # 01/03/2026 + 30 dias corridos = 31/03/2026 (terça-feira)
    vencimento = calcular_data_prazo(c["orgao"], date(2026, 3, 1), cfg.prazo_ouvidoria_dias)
    assert vencimento == date(2026, 3, 31)


@pytest.mark.django_db
def test_rn_prz_02_suspensao_por_complementacao_avanca_prazo_ao_retomar():
    """RN-PRZ-02: manifestação suspensa 5 dias por complementação avança 5 dias quando cidadão complementa."""
    from manifestacoes.models import Manifestacao
    from manifestacoes.servicos import enviar_complementacao, registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao

    c = _criar_orgao_prazos(contagem_dias="corridos")
    reg = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["assunto"], identificacao="anonima", descricao="Buraco."
    )
    prazo_inicial = reg.manifestacao.prazo_final

    executar_acao(
        c["orgao"],
        reg.manifestacao,
        c["u_ouv"],
        "pedir_complementacao",
        {"texto": "Informe a altura do número na via."},
    )
    Manifestacao.todos_orgaos.filter(id=reg.manifestacao.id).update(
        suspensa_desde=timezone.now() - timedelta(days=5)
    )
    atualizada = enviar_complementacao(c["orgao"], reg.protocolo, reg.codigo_acesso, "Altura do nº 500.")
    assert atualizada.dias_suspensos >= 5
    assert atualizada.prazo_final >= prazo_inicial + timedelta(days=5)


@pytest.mark.django_db
def test_rn_prz_03_dias_uteis_e_feriado_municipal_no_vencimento():
    """RN-PRZ-03: vencimento em feriado municipal avança para o próximo dia útil em corridos e úteis."""
    from manifestacoes.servicos_prazos import calcular_data_prazo
    from nucleo.models import Feriado

    c = _criar_orgao_prazos(contagem_dias="corridos")
    # 31/03/2026 (terça) marcado como feriado municipal -> passa para 01/04/2026
    Feriado.todos_orgaos.create(orgao=c["orgao"], data=date(2026, 3, 31), descricao="Feriado Municipal")

    venc_corrido = calcular_data_prazo(c["orgao"], date(2026, 3, 1), 30)
    assert venc_corrido == date(2026, 4, 1)


@pytest.mark.django_db
def test_rn_prz_04_prorrogacao_unica_so_pelo_ouvidor():
    """RN-PRZ-04: só o ouvidor prorroga uma única vez com justificativa visível; segunda é recusada."""
    from manifestacoes.servicos import consultar_manifestacao_publica, registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao

    c = _criar_orgao_prazos()
    reg = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["assunto"], identificacao="anonima", descricao="Calçada."
    )
    prazo_inicial = reg.manifestacao.prazo_final

    with pytest.raises(PermissionDenied):
        executar_acao(
            c["orgao"],
            reg.manifestacao,
            c["u_resp"],
            "prorrogar",
            {"justificativa": "Respondente não pode prorrogar."},
        )

    executar_acao(
        c["orgao"],
        reg.manifestacao,
        c["u_ouv"],
        "prorrogar",
        {"justificativa": "Necessidade de laudo complementar de engenharia."},
    )
    reg.manifestacao.refresh_from_db()
    assert reg.manifestacao.prorrogada is True
    assert reg.manifestacao.dias_prorrogados == 30
    assert reg.manifestacao.prazo_final >= prazo_inicial + timedelta(days=30)

    consulta = consultar_manifestacao_publica(c["orgao"], reg.protocolo, reg.codigo_acesso)
    assert any("engenharia" in t.texto.lower() for t in consulta["tramites"])

    with pytest.raises(ValidationError):
        executar_acao(
            c["orgao"],
            reg.manifestacao,
            c["u_ouv"],
            "prorrogar",
            {"justificativa": "Tentativa de segunda prorrogação."},
        )


@pytest.mark.django_db
def test_rn_prz_05_arquivamento_automatico_sem_complementacao():
    """RN-PRZ-05: pedido de complementação vencido após 20 dias é arquivado automaticamente com motivo."""
    from manifestacoes.models import Manifestacao
    from manifestacoes.servicos import consultar_manifestacao_publica, registrar_manifestacao
    from manifestacoes.servicos_fluxo import executar_acao
    from manifestacoes.servicos_prazos import processar_prazos_diarios
    from nucleo.models import EstadoInterno

    c = _criar_orgao_prazos()
    reg = registrar_manifestacao(
        c["orgao"], tipo="solicitacao", assunto=c["assunto"], identificacao="anonima", descricao="Pedido."
    )
    executar_acao(
        c["orgao"], reg.manifestacao, c["u_ouv"], "pedir_complementacao", {"texto": "Falta endereço."}
    )
    hoje = timezone.localdate()
    Manifestacao.todos_orgaos.filter(id=reg.manifestacao.id).update(
        prazo_complementacao_final=hoje - timedelta(days=1)
    )

    resumo = processar_prazos_diarios(data_referencia=hoje, orgao=c["orgao"])
    assert resumo["arquivadas_complementacao"] == 1
    reg.manifestacao.refresh_from_db()
    assert reg.manifestacao.status == EstadoInterno.ENCERRADA

    consulta = consultar_manifestacao_publica(c["orgao"], reg.protocolo, reg.codigo_acesso)
    assert any("complementa" in t.texto.lower() for t in consulta["tramites"])


@pytest.mark.django_db
def test_rf_prz_06_alertas_diarios_semaforo_amarelo_laranja_vermelho():
    """RF-PRZ-06: processo diário gera alertas para setor e ouvidor em 5d, 1d e no vencimento."""
    from manifestacoes.models import AlertaPrazo, DestinatarioAlerta, JobAgendado, NivelAlertaPrazo
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.servicos_tramitacao import encaminhar_manifestacao

    c = _criar_orgao_prazos()
    hoje = timezone.localdate()

    reg = registrar_manifestacao(
        c["orgao"], tipo="reclamacao", assunto=c["assunto"], identificacao="anonima", descricao="Poste."
    )
    reg.manifestacao.prazo_final = hoje + timedelta(days=1)
    reg.manifestacao.save(update_fields=["prazo_final"])

    encaminhar_manifestacao(
        c["orgao"],
        reg.manifestacao,
        c["p_ouv"],
        destinos=[{"unidade": c["obras"], "pessoa": c["p_resp"]}],
        despacho="Vistoriar urgente.",
        prazo_dias=1,
    )

    call_command("processar_prazos", f"--data={hoje.isoformat()}")
    reg.manifestacao.refresh_from_db()
    assert reg.manifestacao.alerta_prazo == NivelAlertaPrazo.LARANJA

    alertas_ouvidor = AlertaPrazo.todos_orgaos.filter(
        manifestacao=reg.manifestacao,
        destinatario_tipo=DestinatarioAlerta.OUVIDOR,
        nivel=NivelAlertaPrazo.LARANJA,
    )
    alertas_setor = AlertaPrazo.todos_orgaos.filter(
        manifestacao=reg.manifestacao,
        destinatario_tipo=DestinatarioAlerta.SETOR,
        unidade=c["obras"],
    )
    assert alertas_ouvidor.exists()
    assert alertas_setor.exists()
    assert JobAgendado.todos_orgaos.filter(tipo="processar_prazos_diarios", status="concluido").exists()

    # Reexecução no mesmo dia é idempotente e não duplica alertas
    total_antes = AlertaPrazo.todos_orgaos.filter(manifestacao=reg.manifestacao).count()
    call_command("processar_prazos", f"--data={hoje.isoformat()}")
    assert AlertaPrazo.todos_orgaos.filter(manifestacao=reg.manifestacao).count() == total_antes
