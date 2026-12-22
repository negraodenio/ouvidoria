import pytest


@pytest.mark.django_db
def test_rnf_vis_01_catalogo_componentes_acessivel_axe(live_server, settings):
    """RNF-VIS-01: o catálogo /componentes publicado em modo de inspeção não tem violações no axe-core."""
    from nucleo.tests.acessibilidade import auditar_axe

    settings.DEBUG = True
    resultado = auditar_axe(f"{live_server.url}/componentes")
    assert resultado["violations"] == []


@pytest.mark.django_db
def test_rnf_vis_01_telas_acesso_e1_acessiveis_axe(live_server):
    """RNF-VIS-01: telas de autenticação da E1 (/login e /redefinir-senha) não têm violações no axe-core."""
    from nucleo.tests.acessibilidade import auditar_axe

    for rota in ("/login", "/redefinir-senha"):
        resultado = auditar_axe(f"{live_server.url}{rota}")
        assert resultado["violations"] == [], f"Violações em {rota}: {resultado['violations']}"
