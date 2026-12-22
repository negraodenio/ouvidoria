from collections import deque
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from manifestacoes.models import Manifestacao, OrigemVinculo, TipoVinculo, VinculoManifestacao
from nucleo.models import EstadoInterno, Orgao, Pessoa

_COR_STATUS = {
    EstadoInterno.ABERTA: "#1351b4",
    EstadoInterno.PENDENTE: "#e67e22",
    EstadoInterno.EM_ANALISE: "#0c326f",
    EstadoInterno.RESPONDIDA: "#168821",
    EstadoInterno.ENCERRADA: "#555555",
}


def construir_grafo_vinculos(orgao: Orgao, manifestacao: Manifestacao, profundidade: int = 2) -> dict:
    """Constrói grafo de vínculos até a profundidade informada e lista textual acessível (RF-VIN-01)."""
    if manifestacao.orgao_id != orgao.id:
        raise ValidationError("Manifestação não pertence ao órgão.")

    profundidade = max(1, min(int(profundidade), 2))
    visitados: dict[int, Manifestacao] = {manifestacao.id: manifestacao}
    niveis: dict[int, int] = {manifestacao.id: 0}
    fila = deque([(manifestacao.id, 0)])
    arestas_dict: dict[tuple[int, int, str], dict] = {}

    while fila:
        atual_id, nivel = fila.popleft()
        if nivel >= profundidade:
            continue
        vinculos = (
            VinculoManifestacao.todos_orgaos.select_related("origem", "destino")
            .filter(orgao=orgao)
            .filter(Q(origem_id=atual_id) | Q(destino_id=atual_id))
        )
        for v in vinculos:
            vizinho = v.destino if v.origem_id == atual_id else v.origem
            chave = (min(v.origem_id, v.destino_id), max(v.origem_id, v.destino_id), v.tipo)
            arestas_dict[chave] = {
                "origem": str(v.origem_id),
                "destino": str(v.destino_id),
                "tipo": v.tipo,
                "label": v.get_tipo_display(),
            }
            if vizinho.id not in visitados:
                visitados[vizinho.id] = vizinho
                niveis[vizinho.id] = nivel + 1
                fila.append((vizinho.id, nivel + 1))

    nos = [
        {
            "id": m.id,
            "protocolo": m.protocolo,
            "status": m.status,
            "cor": _COR_STATUS.get(m.status, "#1351b4"),
            "nivel": niveis[m.id],
            "url": f"/painel/manifestacoes/{m.id}",
        }
        for m in visitados.values()
    ]
    arestas = list(arestas_dict.values())
    lista_textual = [
        {
            "id": n["id"],
            "protocolo": n["protocolo"],
            "status": n["status"],
            "nivel": n["nivel"],
            "url": n["url"],
        }
        for n in nos
        if n["id"] != manifestacao.id
    ]
    return {"nos": nos, "arestas": arestas, "lista_textual": lista_textual}


def sugerir_vinculos_manifestacao(orgao: Orgao, manifestacao: Manifestacao) -> list[dict]:
    """Sugere vínculos em 90 dias por manifestante, endereço ou assunto (RF-VIN-02)."""
    if manifestacao.orgao_id != orgao.id:
        raise ValidationError("Manifestação não pertence ao órgão.")

    limite = timezone.now() - timedelta(days=90)
    ja_vinculadas = set(
        VinculoManifestacao.todos_orgaos.filter(orgao=orgao, origem=manifestacao).values_list(
            "destino_id", flat=True
        )
    ) | set(
        VinculoManifestacao.todos_orgaos.filter(orgao=orgao, destino=manifestacao).values_list(
            "origem_id", flat=True
        )
    )
    ja_vinculadas.add(manifestacao.id)

    condicao = Q(assunto_id=manifestacao.assunto_id)
    if manifestacao.solicitante_id:
        condicao |= Q(solicitante_id=manifestacao.solicitante_id)
    endereco_norm = str(manifestacao.local_complemento or "").strip()
    if endereco_norm:
        condicao |= Q(local_complemento__iexact=endereco_norm)

    candidatas = (
        Manifestacao.todos_orgaos.filter(orgao=orgao, criado_em__gte=limite)
        .filter(condicao)
        .exclude(id__in=ja_vinculadas)
        .order_by("-criado_em")[:20]
    )

    sugestoes: list[dict] = []
    for cand in candidatas:
        motivos: list[str] = []
        if manifestacao.solicitante_id and cand.solicitante_id == manifestacao.solicitante_id:
            motivos.append("mesmo manifestante")
        if endereco_norm and str(cand.local_complemento or "").strip().lower() == endereco_norm.lower():
            motivos.append("mesmo endereço")
        if cand.assunto_id == manifestacao.assunto_id:
            motivos.append("mesmo assunto")
        sugestoes.append(
            {
                "manifestacao": cand,
                "motivo": ", ".join(motivos) or "proximidade temática",
                "tipo_sugerido": (
                    TipoVinculo.MESMO_MANIFESTANTE
                    if "mesmo manifestante" in motivos
                    else TipoVinculo.MESMO_FATO
                ),
            }
        )
    return sugestoes


def confirmar_vinculo_sugerido(
    orgao: Orgao,
    origem: Manifestacao,
    destino: Manifestacao,
    tipo: str,
    criado_por: Pessoa,
    justificativa: str = "Vínculo confirmado pelo servidor a partir de sugestão automática.",
) -> VinculoManifestacao:
    """Persiste vínculo sugerido somente após confirmação explícita do servidor (RF-VIN-02)."""
    if origem.orgao_id != orgao.id or destino.orgao_id != orgao.id:
        raise ValidationError("Ambas as manifestações devem pertencer ao mesmo órgão.")
    if origem.id == destino.id:
        raise ValidationError("Não é possível vincular uma manifestação a ela mesma.")
    if tipo not in TipoVinculo.values:
        raise ValidationError(f"Tipo de vínculo inválido: {tipo!r}.")

    return VinculoManifestacao.todos_orgaos.create(
        orgao=orgao,
        origem=origem,
        destino=destino,
        tipo=tipo,
        justificativa=justificativa,
        criado_por=criado_por,
        origem_vinculo=OrigemVinculo.SUGERIDO,
    )
