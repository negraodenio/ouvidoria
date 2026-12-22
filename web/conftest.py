import pytest


@pytest.fixture(autouse=True)
def _ambiente_de_teste(settings):
    """Produção exige HTTPS e estáticos com manifest (collectstatic); os testes não."""
    settings.SECURE_SSL_REDIRECT = False
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
