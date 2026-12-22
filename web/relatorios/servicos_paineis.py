from django.core.exceptions import ValidationError

from nucleo.models import Assunto, Orgao, Pessoa, Unidade
from relatorios.models import PainelSalvo


def listar_paineis_salvos(orgao: Orgao) -> list[PainelSalvo]:
    """Lista recortes de indicadores salvos e compartilhados no órgão (RF-REL-01)."""
    return list(
        PainelSalvo.todos_orgaos.select_related("assunto", "unidade", "criado_por")
        .filter(orgao=orgao)
        .order_by("nome")
    )


def salvar_painel_salvo(orgao: Orgao, pessoa: Pessoa, dados: dict) -> PainelSalvo:
    """Cria ou atualiza painel de filtros parametrizado no órgão."""
    nome = str(dados.get("nome") or "").strip()
    if not nome:
        raise ValidationError("Informe um nome para salvar o painel de indicadores.")

    assunto = None
    assunto_id = dados.get("assunto_id") or dados.get("assunto")
    if assunto_id:
        assunto = Assunto.todos_orgaos.filter(orgao=orgao, id=getattr(assunto_id, "id", assunto_id)).first()

    unidade = None
    unidade_id = dados.get("unidade_id") or dados.get("unidade")
    if unidade_id:
        unidade = Unidade.todos_orgaos.filter(orgao=orgao, id=getattr(unidade_id, "id", unidade_id)).first()

    periodo_raw = dados.get("periodo_dias") or 180
    try:
        periodo_dias = max(1, min(3650, int(periodo_raw)))
    except (TypeError, ValueError):
        periodo_dias = 180

    painel, _ = PainelSalvo.todos_orgaos.update_or_create(
        orgao=orgao,
        nome=nome,
        defaults={
            "criado_por": pessoa,
            "fluxo": str(dados.get("fluxo") or "").strip(),
            "tipo": str(dados.get("tipo") or "").strip(),
            "assunto": assunto,
            "unidade": unidade,
            "canal": str(dados.get("canal") or "").strip(),
            "bairro_filtro": str(dados.get("bairro_filtro") or dados.get("bairro") or "").strip(),
            "periodo_dias": periodo_dias,
            "data_inicio": dados.get("data_inicio") or None,
            "data_fim": dados.get("data_fim") or None,
            "compartilhado": bool(dados.get("compartilhado", True)),
        },
    )
    return painel


def excluir_painel_salvo(orgao: Orgao, painel_id: int) -> None:
    """Remove painel salvo pertencente ao órgão."""
    painel = PainelSalvo.todos_orgaos.filter(orgao=orgao, id=painel_id).first()
    if painel is None:
        raise ValidationError("Painel salvo não encontrado neste órgão.")
    painel.delete()
