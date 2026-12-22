from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.urls import reverse
from django.utils import timezone


@pytest.mark.django_db
def test_rn_ace_01_leitura_cruzada():
    """RN-ACE-01: ouvidor do órgão A não lê dados do órgão B no ORM nem no Postgres (RLS)."""
    from nucleo.contexto import contexto_orgao
    from nucleo.models import UF, Municipio, Orgao, Unidade

    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao_a = Orgao.todos_orgaos.create(
        nome="Prefeitura A", tipo="prefeitura", cnpj="11111111000111", municipio=municipio, slug="pref-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Prefeitura B", tipo="prefeitura", cnpj="22222222000122", municipio=municipio, slug="pref-b"
    )
    unidade_a = Unidade.todos_orgaos.create(orgao=orgao_a, nome="Saúde A", sigla="SAU-A", tipo="interna")
    unidade_b = Unidade.todos_orgaos.create(orgao=orgao_b, nome="Saúde B", sigla="SAU-B", tipo="interna")

    with contexto_orgao(orgao_a.id):
        ids_orm = list(Unidade.objects.values_list("id", flat=True))
        assert ids_orm == [unidade_a.id]
        assert not Unidade.objects.filter(id=unidade_b.id).exists()

    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL ROLE ouvidoria_app")
        cursor.execute("SELECT set_config('app.orgao_id', %s, true)", [str(orgao_a.id)])
        cursor.execute("SELECT id FROM unidades ORDER BY id")
        ids_rls = [row[0] for row in cursor.fetchall()]

    assert ids_rls == [unidade_a.id]


@pytest.mark.django_db
def test_rn_ace_01_gravacao_cruzada():
    """RN-ACE-01: tentativa de alterar setor de outro órgão é recusada e registrada em auditoria."""
    from nucleo.contexto import contexto_requisicao
    from nucleo.models import UF, Auditoria, Lotacao, Municipio, Orgao, Pessoa, Unidade
    from nucleo.permissoes import Papel
    from nucleo.servicos_unidades import atualizar_unidade

    User = get_user_model()
    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao_a = Orgao.todos_orgaos.create(
        nome="Prefeitura A", tipo="prefeitura", cnpj="11111111000111", municipio=municipio, slug="pref-a"
    )
    orgao_b = Orgao.todos_orgaos.create(
        nome="Prefeitura B", tipo="prefeitura", cnpj="22222222000122", municipio=municipio, slug="pref-b"
    )
    unidade_a = Unidade.todos_orgaos.create(orgao=orgao_a, nome="Ouvidoria A", sigla="OUV-A", tipo="interna")
    unidade_b = Unidade.todos_orgaos.create(orgao=orgao_b, nome="Ouvidoria B", sigla="OUV-B", tipo="interna")

    user_a = User.objects.create_user(
        username="ouvidor_a", email="ouvidor@a.gov.br", password="SenhaForte!123"
    )
    pessoa_a = Pessoa.objects.create(nome="Ouvidor A", email="ouvidor@a.gov.br", user=user_a)
    Lotacao.todos_orgaos.create(
        orgao=orgao_a,
        pessoa=pessoa_a,
        unidade=unidade_a,
        papel=Papel.OUVIDOR,
        inicio=timezone.localdate(),
    )

    with contexto_requisicao(orgao_id=orgao_a.id, user_id=user_a.id, ip="192.0.2.50"):
        with pytest.raises(PermissionDenied):
            atualizar_unidade(unidade_id=unidade_b.id, user=user_a, nome="Invasão B")

    assert Auditoria.todos_orgaos.filter(
        acao="ACESSO_NEGADO", entidade="unidades", entidade_id=str(unidade_b.id), user=user_a
    ).exists()


def test_rn_ace_02_respondente_tenta_prorrogar():
    """RN-ACE-02: respondente não pode prorrogar prazo, apenas solicitar prorrogação ao ouvidor."""
    from nucleo.permissoes import Papel, exigir_permissao, pode_executar

    papeis_esperados = {
        "cidadao",
        "ouvidor",
        "respondente",
        "autoridade_recurso",
        "gestor",
        "admin_orgao",
    }
    assert papeis_esperados.issubset({p.value for p in Papel})

    assert pode_executar(Papel.RESPONDENTE, "prorrogar_prazo") is False
    assert pode_executar(Papel.RESPONDENTE, "solicitar_prorrogacao") is True
    assert pode_executar(Papel.OUVIDOR, "prorrogar_prazo") is True

    with pytest.raises(PermissionDenied):
        exigir_permissao(Papel.RESPONDENTE, "prorrogar_prazo")


@pytest.mark.django_db
def test_rn_ace_03_auditoria_alteracao_de_prazo():
    """RN-ACE-03: alteração de cadastro gera auditoria com usuário, data, IP e antes/depois."""
    from nucleo.contexto import contexto_requisicao
    from nucleo.models import UF, Auditoria, Municipio, Orgao, OrgaoConfiguracao

    User = get_user_model()
    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    config = OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, prazo_lai_dias=20)
    admin_user = User.objects.create_user(
        username="admin_a", email="admin@a.gov.br", password="SenhaForte!123"
    )

    with contexto_requisicao(orgao_id=orgao.id, user_id=admin_user.id, ip="192.0.2.10"):
        config.prazo_lai_dias = 15
        config.save(update_fields=["prazo_lai_dias"])

    registro = Auditoria.todos_orgaos.filter(
        acao="UPDATE", entidade="orgao_configuracao", entidade_id=str(config.id)
    ).last()
    assert registro is not None
    assert registro.user_id == admin_user.id
    assert registro.ip == "192.0.2.10"
    assert registro.criado_em is not None
    assert registro.antes["prazo_lai_dias"] == 20
    assert registro.depois["prazo_lai_dias"] == 15


@pytest.mark.django_db
def test_rf_ace_04_ouvidor_sem_segundo_fator(client):
    """RF-ACE-04: ouvidor sem TOTP configurado é obrigado a configurá-lo antes de abrir o painel."""
    from nucleo.models import UF, Lotacao, Municipio, Orgao, OrgaoConfiguracao, Pessoa, Unidade
    from nucleo.permissoes import Papel

    User = get_user_model()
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
    unidade = Unidade.todos_orgaos.create(orgao=orgao, nome="Ouvidoria", sigla="OUV", tipo="interna")
    user = User.objects.create_user(
        username="ouvidor1", email="ouvidor1@pref.gov.br", password="SenhaForte!123"
    )
    pessoa = Pessoa.objects.create(nome="Ouvidor 1", email="ouvidor1@pref.gov.br", user=user)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=pessoa, unidade=unidade, papel=Papel.OUVIDOR, inicio=timezone.localdate()
    )

    resp_login = client.post(
        reverse("login"),
        {"identificador": "ouvidor1@pref.gov.br", "senha": "SenhaForte!123", "orgao": orgao.slug},
    )
    assert resp_login.status_code == 302
    assert resp_login.url.endswith(reverse("totp_configurar"))

    resp_painel = client.get(reverse("painel_inicio"))
    assert resp_painel.status_code == 302
    assert resp_painel.url.endswith(reverse("totp_configurar"))


@pytest.mark.django_db
def test_rf_ace_04_codigo_de_recuperacao(client):
    """RF-ACE-04: código de recuperação válido autentica admin e deixa de valer após o primeiro uso."""
    from nucleo.models import UF, Lotacao, Municipio, Orgao, OrgaoConfiguracao, Pessoa, Unidade
    from nucleo.permissoes import Papel
    from nucleo.servicos_acesso import configurar_totp_confirmado

    User = get_user_model()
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
    unidade = Unidade.todos_orgaos.create(orgao=orgao, nome="Admin", sigla="ADM", tipo="interna")
    admin_user = User.objects.create_user(
        username="admin1", email="admin1@pref.gov.br", password="SenhaForte!123"
    )
    pessoa = Pessoa.objects.create(nome="Admin 1", email="admin1@pref.gov.br", user=admin_user)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=pessoa, unidade=unidade, papel=Papel.ADMIN_ORGAO, inicio=timezone.localdate()
    )
    codigos = configurar_totp_confirmado(admin_user)
    codigo_unico = codigos[0]

    resp_login = client.post(
        reverse("login"),
        {"identificador": "admin1@pref.gov.br", "senha": "SenhaForte!123", "orgao": orgao.slug},
    )
    assert resp_login.status_code == 302
    assert resp_login.url.endswith(reverse("totp_verificar"))

    resp_ok = client.post(reverse("totp_verificar"), {"codigo": codigo_unico})
    assert resp_ok.status_code == 302
    assert resp_ok.url.endswith(reverse("painel_inicio"))

    client.post(reverse("logout"))
    client.post(
        reverse("login"),
        {"identificador": "admin1@pref.gov.br", "senha": "SenhaForte!123", "orgao": orgao.slug},
    )
    resp_reuso = client.post(reverse("totp_verificar"), {"codigo": codigo_unico})
    assert resp_reuso.status_code in (200, 400, 403)
    assert not resp_reuso.wsgi_request.user.is_authenticated


@pytest.mark.django_db
def test_rf_ace_05_bloqueio_sexta_tentativa(client):
    """RF-ACE-05: após 5 tentativas erradas seguidas, a 6ª com senha certa é bloqueada por 15 min."""
    from nucleo.models import UF, Lotacao, Municipio, Orgao, OrgaoConfiguracao, Pessoa, Unidade
    from nucleo.permissoes import Papel

    User = get_user_model()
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
    unidade = Unidade.todos_orgaos.create(orgao=orgao, nome="Setor", sigla="SET", tipo="interna")
    user = User.objects.create_user(username="resp1", email="resp1@pref.gov.br", password="SenhaForte!123")
    pessoa = Pessoa.objects.create(nome="Respondente 1", email="resp1@pref.gov.br", user=user)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=pessoa, unidade=unidade, papel=Papel.RESPONDENTE, inicio=timezone.localdate()
    )

    for _ in range(5):
        client.post(
            reverse("login"),
            {"identificador": "resp1@pref.gov.br", "senha": "SenhaErrada!999", "orgao": orgao.slug},
        )

    resp_sexta = client.post(
        reverse("login"),
        {"identificador": "resp1@pref.gov.br", "senha": "SenhaForte!123", "orgao": orgao.slug},
    )
    assert resp_sexta.status_code in (200, 403, 429)
    assert not resp_sexta.wsgi_request.user.is_authenticated


@pytest.mark.django_db
def test_rf_ace_06_sessao_expira_por_inatividade(client):
    """RF-ACE-06: usuário parado além do tempo configurado volta ao login sem executar a ação."""
    from nucleo.models import UF, Lotacao, Municipio, Orgao, OrgaoConfiguracao, Pessoa, Unidade
    from nucleo.permissoes import Papel

    User = get_user_model()
    uf = UF.objects.create(sigla="SP", nome="São Paulo")
    municipio = Municipio.objects.create(codigo_ibge="3550308", uf=uf, nome="São Paulo")
    orgao = Orgao.todos_orgaos.create(
        nome="Prefeitura Modelo",
        tipo="prefeitura",
        cnpj="11111111000111",
        municipio=municipio,
        slug="pref-modelo",
    )
    OrgaoConfiguracao.todos_orgaos.create(orgao=orgao, tempo_inatividade_minutos=30)
    unidade = Unidade.todos_orgaos.create(orgao=orgao, nome="Setor", sigla="SET", tipo="interna")
    user = User.objects.create_user(username="resp2", email="resp2@pref.gov.br", password="SenhaForte!123")
    pessoa = Pessoa.objects.create(nome="Respondente 2", email="resp2@pref.gov.br", user=user)
    Lotacao.todos_orgaos.create(
        orgao=orgao, pessoa=pessoa, unidade=unidade, papel=Papel.RESPONDENTE, inicio=timezone.localdate()
    )

    client.force_login(user)
    sessao = client.session
    sessao["orgao_id"] = orgao.id
    sessao["ultimo_acesso_ts"] = (timezone.now() - timedelta(minutes=31)).timestamp()
    sessao.save()

    resp = client.get(reverse("painel_inicio"))
    assert resp.status_code == 302
    assert resp.url.endswith(reverse("login"))
    assert not resp.wsgi_request.user.is_authenticated


@pytest.mark.django_db
def test_rf_ace_07_redefinicao_de_senha_link_reutilizado(client):
    """RF-ACE-07: link de redefinição é válido por no máximo 1h e recusado se reutilizado."""
    from nucleo.servicos_acesso import criar_token_redefinicao_senha

    User = get_user_model()
    user = User.objects.create_user(username="srv1", email="srv1@pref.gov.br", password="SenhaAntiga!123")

    token_bruto, registro = criar_token_redefinicao_senha(user)
    assert registro.expira_em - registro.criado_em <= timedelta(hours=1)

    url = reverse("redefinir_senha_confirmar", args=[token_bruto])
    resp_ok = client.post(
        url, {"nova_senha": "NovaSenhaForte!456", "confirmacao_senha": "NovaSenhaForte!456"}
    )
    assert resp_ok.status_code == 302

    user.refresh_from_db()
    assert user.check_password("NovaSenhaForte!456")

    resp_reuso = client.get(url)
    assert resp_reuso.status_code in (200, 400, 410)
    conteudo = resp_reuso.content.decode().lower()
    assert "novo link" in conteudo or "expirado" in conteudo or "utilizado" in conteudo
