from contextlib import contextmanager
from contextvars import ContextVar

from django.db import connection

_orgao_id: ContextVar[int | None] = ContextVar("orgao_id", default=None)
_user_id: ContextVar[int | None] = ContextVar("user_id", default=None)
_ip: ContextVar[str | None] = ContextVar("ip", default=None)


def obter_orgao_id_atual() -> int | None:
    """Retorna o identificador do órgão ativo no contexto da requisição."""
    return _orgao_id.get()


def obter_user_id_atual() -> int | None:
    """Retorna o identificador do usuário ativo no contexto da requisição."""
    return _user_id.get()


def obter_ip_atual() -> str | None:
    """Retorna o endereço IP do cliente ativo no contexto da requisição."""
    return _ip.get()


def sincronizar_contexto_banco(
    orgao_id: int | None,
    user_id: int | None,
    ip: str | None,
) -> None:
    """Grava app.orgao_id, app.user_id e app.ip na sessão/transação do PostgreSQL."""
    if connection.vendor != "postgresql":
        return
    if connection.connection is None and orgao_id is None and user_id is None:
        return

    local_tx = connection.in_atomic_block
    valor_orgao = "" if orgao_id is None else str(orgao_id)
    valor_user = "" if user_id is None else str(user_id)
    valor_ip = "" if not ip else str(ip)

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT "
            "set_config('app.orgao_id', %s, %s), "
            "set_config('app.user_id', %s, %s), "
            "set_config('app.ip', %s, %s)",
            [valor_orgao, local_tx, valor_user, local_tx, valor_ip, local_tx],
        )


@contextmanager
def contexto_requisicao(
    orgao_id: int | None = None,
    user_id: int | None = None,
    ip: str | None = None,
):
    """Define o contexto multi-órgão e de auditoria na aplicação e no PostgreSQL."""
    orgao_anterior = _orgao_id.get()
    user_anterior = _user_id.get()
    ip_anterior = _ip.get()

    token_orgao = _orgao_id.set(orgao_id)
    token_user = _user_id.set(user_id)
    token_ip = _ip.set(ip)

    try:
        sincronizar_contexto_banco(orgao_id, user_id, ip)
        yield
    finally:
        _orgao_id.reset(token_orgao)
        _user_id.reset(token_user)
        _ip.reset(token_ip)
        sincronizar_contexto_banco(orgao_anterior, user_anterior, ip_anterior)


@contextmanager
def contexto_orgao(orgao_id: int | None):
    """Atalho para definir apenas o órgão ativo mantendo usuário e IP correntes."""
    with contexto_requisicao(
        orgao_id=orgao_id,
        user_id=obter_user_id_atual(),
        ip=obter_ip_atual(),
    ):
        yield


def registrar_acesso_negado(
    entidade: str,
    entidade_id: object,
    user=None,
    orgao_id: int | None = None,
    ip: str | None = None,
) -> None:
    """Registra tentativa de acesso cruzado/indevido em auditoria via função SECURITY DEFINER."""
    orgao_resolvido = obter_orgao_id_atual() if orgao_id is None else orgao_id
    user_resolvido = user.id if user is not None else obter_user_id_atual()
    ip_resolvido = obter_ip_atual() if ip is None else ip

    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT public.nucleo_registrar_tentativa_cruzada(%s, %s, %s, %s, %s)",
                [orgao_resolvido, user_resolvido, str(entidade), str(entidade_id), ip_resolvido],
            )
        return

    from nucleo.models import AcaoAuditoria, Auditoria

    Auditoria.todos_orgaos.create(
        orgao_id=orgao_resolvido,
        user_id=user_resolvido,
        acao=AcaoAuditoria.ACESSO_NEGADO,
        entidade=str(entidade),
        entidade_id=str(entidade_id),
        ip=ip_resolvido,
    )
