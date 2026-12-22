import hashlib
import secrets

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from manifestacoes.models import Manifestacao
from notificacoes.models import PesquisaSatisfacao
from nucleo.models import Orgao
from nucleo.servicos_configuracao import obter_configuracao_orgao


def montar_url_pesquisa(orgao: Orgao, token: str) -> str:
    """Compõe a URL única da pesquisa de satisfação respeitando url_base_portal do órgão."""
    config = obter_configuracao_orgao(orgao)
    base = (config.url_base_portal or "").strip().rstrip("/")
    caminho = f"/{orgao.slug}/pesquisa/{token}"
    return f"{base}{caminho}" if base else caminho


def garantir_pesquisa_satisfacao(orgao: Orgao, manifestacao: Manifestacao) -> tuple[PesquisaSatisfacao, str]:
    """Cria (ou renova se não respondida) pesquisa com token único para resposta conclusiva (RF-NOT-04)."""
    existente = PesquisaSatisfacao.todos_orgaos.filter(manifestacao=manifestacao).first()
    if existente is not None and existente.respondido_em is not None:
        return existente, ""

    token = secrets.token_urlsafe(24)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    if existente is None:
        pesquisa = PesquisaSatisfacao.todos_orgaos.create(
            orgao=orgao,
            manifestacao=manifestacao,
            token_hash=token_hash,
        )
        return pesquisa, token

    existente.token_hash = token_hash
    existente.save(update_fields=["token_hash"])
    return existente, token


def obter_pesquisa_por_token(orgao: Orgao, token: str) -> PesquisaSatisfacao | None:
    """Localiza a pesquisa do órgão pelo hash SHA-256 do token único."""
    token_limpo = str(token or "").strip()
    if not token_limpo:
        return None
    token_hash = hashlib.sha256(token_limpo.encode("utf-8")).hexdigest()
    return (
        PesquisaSatisfacao.todos_orgaos.select_related("manifestacao__assunto", "orgao")
        .filter(orgao=orgao, token_hash=token_hash)
        .first()
    )


def responder_pesquisa_satisfacao(
    orgao: Orgao,
    token: str,
    nota: int,
    resolvido: bool,
    comentario: str = "",
) -> PesquisaSatisfacao:
    """Registra avaliação única de satisfação de 1 a 5 bloqueando edições posteriores (RF-NOT-04)."""
    try:
        nota_int = int(nota)
    except (TypeError, ValueError) as exc:
        raise ValidationError("Selecione uma nota válida entre 1 e 5.") from exc
    if nota_int < 1 or nota_int > 5:
        raise ValidationError("A nota da pesquisa deve estar entre 1 e 5.")
    if not isinstance(resolvido, bool):
        raise ValidationError("Informe se sua demanda foi resolvida.")

    token_limpo = str(token or "").strip()
    if not token_limpo:
        raise ValidationError("Pesquisa de satisfação não encontrada.")
    token_hash = hashlib.sha256(token_limpo.encode("utf-8")).hexdigest()

    with transaction.atomic():
        pesquisa = (
            PesquisaSatisfacao.todos_orgaos.select_for_update()
            .filter(orgao=orgao, token_hash=token_hash)
            .first()
        )
        if pesquisa is None:
            raise ValidationError("Pesquisa de satisfação não encontrada ou inválida.")
        if pesquisa.respondido_em is not None:
            raise ValidationError("Esta pesquisa de satisfação já foi respondida e não pode ser alterada.")

        pesquisa.nota = nota_int
        pesquisa.resolvido = resolvido
        pesquisa.comentario = str(comentario or "").strip()
        pesquisa.respondido_em = timezone.now()
        pesquisa.save(update_fields=["nota", "resolvido", "comentario", "respondido_em"])
        return pesquisa
