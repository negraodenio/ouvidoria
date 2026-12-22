from fastapi.testclient import TestClient

from app.config import config
from app.main import app


def test_sugestoes_exige_chave_e_mascara_dados():
    client = TestClient(app)

    r_sem_chave = client.post("/sugestoes", json={"acao": "resumir", "relato": "Teste"})
    assert r_sem_chave.status_code == 401

    r_resumo = client.post(
        "/sugestoes",
        headers={"X-Chave-Interna": config.chave_interna},
        json={
            "acao": "resumir",
            "relato": "CPF 529.982.247-25 telefone 11988887777. Poste apagado na rua principal.",
            "pareceres": ["Equipe técnica acionada."],
        },
    )
    assert r_resumo.status_code == 200
    dados = r_resumo.json()
    assert "529.982.247-25" not in dados["texto_mascarado"]
    assert "11988887777" not in dados["texto_mascarado"]
    assert len(dados["resultado"].splitlines()) <= 3
