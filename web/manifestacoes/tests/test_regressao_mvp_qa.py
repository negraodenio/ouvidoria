from datetime import UTC, datetime
from unittest.mock import patch

import pytest
from django.core.management import call_command
from django.utils import timezone


@pytest.mark.django_db
def test_nova_manifestacao_com_campos_extras_e_condicionais_seed(client):
    """Regressão MVP QA #1 e #2: /nova não dá erro 500, não duplica fixos e condiciona extras."""
    from manifestacoes.forms import FormularioNovaManifestacao
    from nucleo.models import Assunto, CampoFormulario, Orgao

    call_command("seed_desenvolvimento")
    orgao = Orgao.todos_orgaos.get(slug="prefeitura-modelo-a")
    assunto_saude = Assunto.todos_orgaos.get(orgao=orgao, nome="Saúde")
    assunto_outro = Assunto.todos_orgaos.filter(orgao=orgao, ativo=True).exclude(id=assunto_saude.id).first()

    resp = client.get(f"/{orgao.slug}/nova")
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    # Campos legais fixos não podem aparecer duplicados como dinamico__*
    chaves_fixas = list(
        CampoFormulario.todos_orgaos.filter(orgao=orgao, campo_legal_fixo=True).values_list(
            "chave", flat=True
        )
    )
    assert chaves_fixas
    for chave in chaves_fixas:
        assert f'name="dinamico__{chave}"' not in html

    # Campo extra "Unidade de saúde" deve ter diretiva condicional vinculada ao assunto Saúde
    assert "Unidade de saúde" in html
    assert f"x-show=\"assunto === '{assunto_saude.id}'\"" in html

    # extrair_valores_dinamicos descarta campo condicional quando outro assunto é selecionado
    campo_saude = CampoFormulario.todos_orgaos.get(orgao=orgao, rotulo="Unidade de saúde")
    dados_outro = {
        "tipo": "reclamacao",
        "assunto": str(assunto_outro.id),
        "identificacao": "anonima",
        "perfil_manifestante": "municipe",
        "descricao": "Relato sobre outro assunto sem relação com saúde.",
        f"dinamico__{campo_saude.chave}": "UBS Centro",
    }
    form_outro = FormularioNovaManifestacao(dados_outro, orgao=orgao)
    assert form_outro.is_valid(), form_outro.errors
    assert campo_saude.chave not in form_outro.extrair_valores_dinamicos()

    dados_saude = {**dados_outro, "assunto": str(assunto_saude.id)}
    form_saude = FormularioNovaManifestacao(dados_saude, orgao=orgao)
    assert form_saude.is_valid(), form_saude.errors
    assert form_saude.extrair_valores_dinamicos()[campo_saude.chave] == "UBS Centro"


@pytest.mark.django_db
def test_linha_tempo_formata_horario_local_brasilia(client):
    """Regressão MVP QA #3: portal e painel exibem horário local (America/Sao_Paulo), não UTC."""
    from django.contrib.auth import get_user_model

    from manifestacoes.models import MensagemInterna, Tramite
    from manifestacoes.servicos import registrar_manifestacao
    from manifestacoes.views_portal import _montar_eventos_timeline
    from nucleo.models import Assunto, DispositivoTotp, Lotacao, Orgao, Pessoa
    from nucleo.permissoes import Papel

    call_command("seed_desenvolvimento")
    orgao = Orgao.todos_orgaos.get(slug="prefeitura-modelo-a")
    assunto = Assunto.todos_orgaos.filter(orgao=orgao, ativo=True).first()
    # 19:16 UTC corresponde a 16:16 em America/Sao_Paulo (-03:00)
    instante_utc = datetime(2026, 12, 22, 19, 16, 0, tzinfo=UTC)
    with patch("django.utils.timezone.now", return_value=instante_utc):
        reg = registrar_manifestacao(
            orgao=orgao,
            tipo="reclamacao",
            assunto=assunto,
            identificacao="anonima",
            descricao="Teste de fuso horário na linha do tempo.",
        )
    manif = reg.manifestacao

    tramite = Tramite.todos_orgaos.filter(manifestacao=manif).first()
    eventos_portal = _montar_eventos_timeline([tramite])
    assert eventos_portal[0]["data"] == "22/12/2026 16:16"

    User = get_user_model()
    user = User.objects.create_user(username="ouv_tz", email="ouv.tz@exemplo.gov.br", password="Senha!2026")
    DispositivoTotp.objects.create(
        user=user, segredo="JBSWY3DPEHPK3PXP", confirmado=True, confirmado_em=timezone.now()
    )
    pessoa = Pessoa.objects.create(nome="Ouvidor TZ", email="ouv.tz@exemplo.gov.br", user=user)
    un = assunto.unidade_padrao
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=pessoa, unidade=un, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )
    with patch("django.utils.timezone.now", return_value=instante_utc):
        MensagemInterna.todos_orgaos.create(
            orgao=orgao, manifestacao=manif, de_pessoa=pessoa, texto="Aviso interno TZ."
        )

    client.force_login(user)
    sess = client.session
    sess["orgao_id"] = orgao.id
    sess["totp_verificado"] = True
    sess.save()

    resp = client.get(f"/painel/manifestacoes/{manif.id}")
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "22/12/2026 16:16" in html
    assert "22/12 16:16" in html
    assert "19:16" not in html


@pytest.mark.django_db
def test_prazo_recurso_lai_prorroga_feriado_2027():
    """Ponto 4 MVP QA: prazo de recurso LAI que cai em 01/01/2027 passa para 04/01/2027."""
    from datetime import date

    from manifestacoes.servicos_prazos import calcular_data_prazo
    from nucleo.models import Orgao

    call_command("seed_desenvolvimento")
    orgao = Orgao.todos_orgaos.get(slug="prefeitura-modelo-a")

    limite = calcular_data_prazo(orgao, date(2026, 12, 22), 10)
    assert limite == date(2027, 1, 4)
