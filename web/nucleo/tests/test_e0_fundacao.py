import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_health_responde_ok(client):
    r = client.get(reverse("health"))
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["status"] == "ok"
    assert corpo["banco"]["status"] == "ok"


@pytest.mark.django_db
def test_inicio_em_portugues_e_acessivel(client):
    r = client.get(reverse("inicio"))
    assert r.status_code == 200
    html = r.content.decode()
    assert 'lang="pt-br"' in html
    assert "<main" in html


def test_health_so_aceita_get(client):
    assert client.post(reverse("health")).status_code == 405


def test_catalogo_oculto_em_producao(client, settings):
    settings.DEBUG = False
    assert client.get(reverse("componentes")).status_code == 404


def test_catalogo_mostra_componentes_acessiveis(client, settings):
    settings.DEBUG = True
    html = client.get(reverse("componentes")).content.decode()
    assert 'role="alert"' in html and 'role="status"' in html
    assert 'aria-describedby="id_erro-nome-ajuda id_erro-nome-erro"' in html
    assert 'aria-invalid="true"' in html
    assert "(obrigatório)" in html
    assert 'for="id_nome"' in html


@pytest.mark.parametrize("url", ["portal", "nova", "confirmacao", "fila", "detalhe"])
def test_prototipos_abrem_em_desenvolvimento_e_somem_em_producao(client, settings, url):
    settings.DEBUG = True
    assert client.get(f"/prototipos/{url}").status_code == 200
    settings.DEBUG = False
    assert client.get(f"/prototipos/{url}").status_code == 404


def test_detalhe_traz_grafo_tramitacao_e_mensagens(client, settings):
    settings.DEBUG = True
    html = client.get("/prototipos/detalhe").content.decode()
    assert '"arestas"' in html and "2026000098" in html
    assert "Ente externo" in html and "Mensagens internas" in html
    assert "Ver vínculos em lista" in html
