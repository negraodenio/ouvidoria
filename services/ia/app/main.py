from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from app.config import config
from app.motor import classificar, resumir, sugerir_destino, sugerir_resposta

app = FastAPI(title="VOX.ia – serviço de IA", version=config.versao)


def exigir_chave(x_chave_interna: str = Header(default="")) -> None:
    """Só a aplicação web chama este serviço, com a chave interna."""
    if x_chave_interna != config.chave_interna:
        raise HTTPException(status_code=401, detail="chave interna inválida")


class PedidoSugestao(BaseModel):
    acao: str
    relato: str = ""
    pareceres: list[str] = Field(default_factory=list)
    modelos: list[str] = Field(default_factory=list)
    assuntos: list[dict] = Field(default_factory=list)
    unidades: list[dict] = Field(default_factory=list)
    unidade_excluida_id: int | None = None


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "versao": config.versao, "provedor": config.provedor}


@app.post("/sugestoes", dependencies=[Depends(exigir_chave)])
def sugestoes(pedido: PedidoSugestao) -> dict:
    if pedido.acao == "classificar":
        return classificar(pedido.relato, pedido.assuntos, pedido.unidades)
    if pedido.acao == "resumir":
        return resumir(pedido.relato, pedido.pareceres)
    if pedido.acao == "sugerir_resposta":
        return sugerir_resposta(pedido.relato, pedido.pareceres, pedido.modelos)
    if pedido.acao == "sugerir_destino":
        return sugerir_destino(pedido.relato, pedido.unidades, pedido.unidade_excluida_id)
    raise HTTPException(status_code=400, detail=f"ação desconhecida: {pedido.acao}")
