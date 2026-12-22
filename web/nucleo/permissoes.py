from enum import StrEnum

from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.utils import timezone

from nucleo.models import Lotacao


class Papel(StrEnum):
    """Papéis funcionais autorizados dentro de um órgão (RN-ACE-02)."""

    CIDADAO = "cidadao"
    OUVIDOR = "ouvidor"
    RESPONDENTE = "respondente"
    AUTORIDADE_RECURSO = "autoridade_recurso"
    GESTOR = "gestor"
    ADMIN_ORGAO = "admin_orgao"
    RESPONDENTE_EXTERNO = "respondente_externo"


PAPEIS_EXIGEM_TOTP = frozenset({Papel.ADMIN_ORGAO, Papel.OUVIDOR})

_ACOES_OUVIDOR = frozenset(
    {
        "visualizar_todas_manifestacoes",
        "triar_manifestacao",
        "encaminhar_manifestacao",
        "reclassificar_manifestacao",
        "juntar_duplicadas",
        "arquivar_manifestacao",
        "prorrogar_prazo",
        "solicitar_complementacao",
        "responder_intermediaria",
        "responder_cidadao",
        "encerrar_manifestacao",
        "reabrir_manifestacao",
        "vincular_manifestacao",
        "revelar_dado_pessoal",
        "registrar_atendimento_interno",
        "gerenciar_modelos_resposta",
        "confirmar_encaminhamento_automatico",
        "enviar_mensagem_interna",
        "registrar_nota_interna",
        "visualizar_relatorios",
        "exportar_relatorios",
    }
)

_ACOES_GESTOR = frozenset(
    {
        "visualizar_todas_manifestacoes",
        "visualizar_relatorios",
        "exportar_relatorios",
    }
)

_ACOES_ADMIN_EXCLUSIVAS = frozenset(
    {
        "configurar_orgao",
        "gerenciar_unidades",
        "gerenciar_pessoas",
        "gerenciar_formulario",
        "gerenciar_prazos",
        "gerenciar_identidade_visual",
        "visualizar_auditoria",
    }
)

PERMISSOES_POR_PAPEL: dict[Papel, frozenset[str]] = {
    Papel.CIDADAO: frozenset(
        {
            "registrar_manifestacao",
            "consultar_propria_manifestacao",
            "complementar_manifestacao",
            "interpor_recurso_lai",
            "responder_pesquisa_satisfacao",
        }
    ),
    Papel.RESPONDENTE: frozenset(
        {
            "visualizar_manifestacao_unidade",
            "registrar_parecer",
            "devolver_manifestacao",
            "reencaminhar_manifestacao",
            "enviar_mensagem_interna",
            "solicitar_prorrogacao",
        }
    ),
    Papel.RESPONDENTE_EXTERNO: frozenset(
        {
            "visualizar_manifestacao_unidade",
            "registrar_parecer",
            "devolver_manifestacao",
            "solicitar_prorrogacao",
        }
    ),
    Papel.OUVIDOR: _ACOES_OUVIDOR,
    Papel.AUTORIDADE_RECURSO: frozenset(
        {
            "visualizar_recursos_lai",
            "decidir_recurso_lai",
            "registrar_nota_interna",
        }
    ),
    Papel.GESTOR: _ACOES_GESTOR,
    Papel.ADMIN_ORGAO: _ACOES_OUVIDOR | _ACOES_GESTOR | _ACOES_ADMIN_EXCLUSIVAS,
}


def normalizar_papel(papel: Papel | str) -> Papel:
    """Converte string ou Papel para o enum Papel, recusando valores desconhecidos."""
    if isinstance(papel, Papel):
        return papel
    try:
        return Papel(str(papel).strip())
    except ValueError as exc:
        raise PermissionDenied(f"Papel desconhecido: {papel!r}.") from exc


def pode_executar(papel: Papel | str, acao: str) -> bool:
    """Retorna True se o papel tem autorização para executar a ação informada."""
    papel_norm = normalizar_papel(papel)
    return acao in PERMISSOES_POR_PAPEL.get(papel_norm, frozenset())


def exigir_permissao(papel: Papel | str, acao: str) -> None:
    """Valida autorização para a ação e lança PermissionDenied quando negada."""
    if not pode_executar(papel, acao):
        raise PermissionDenied(f"O papel '{papel}' não possui permissão para '{acao}'.")


def papeis_ativos_usuario_no_orgao(user, orgao_id: int) -> set[Papel]:
    """Lista os papéis vigentes do usuário em um órgão específico."""
    if not user or not getattr(user, "is_authenticated", False):
        return set()
    hoje = timezone.localdate()
    papeis = (
        Lotacao.todos_orgaos.filter(
            orgao_id=orgao_id,
            pessoa__user=user,
            inicio__lte=hoje,
        )
        .filter(Q(fim__isnull=True) | Q(fim__gt=hoje))
        .values_list("papel", flat=True)
    )
    return {normalizar_papel(p) for p in papeis}


def usuario_exige_totp(user, orgao_id: int | None = None) -> bool:
    """Indica se o usuário ocupa papel que exige segundo fator TOTP obrigatório (RF-ACE-04)."""
    if not user:
        return False
    if getattr(user, "is_superuser", False):
        return True

    hoje = timezone.localdate()
    qs = Lotacao.todos_orgaos.filter(
        pessoa__user=user,
        inicio__lte=hoje,
        papel__in=[p.value for p in PAPEIS_EXIGEM_TOTP],
    ).filter(Q(fim__isnull=True) | Q(fim__gt=hoje))
    if orgao_id is not None:
        qs = qs.filter(orgao_id=orgao_id)
    return qs.exists()
