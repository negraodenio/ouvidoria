import hashlib
import os
import secrets
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ValidationError
from django.utils import timezone

from manifestacoes.models import UploadAssinado
from nucleo.models import Orgao

TAMANHO_MAXIMO_ANEXO_BYTES = 10 * 1024 * 1024  # 10 MB (RF-POR-06)

MIMES_PERMITIDOS = frozenset(
    {
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/webp",
        "image/gif",
        "video/mp4",
        "video/webm",
    }
)


def detectar_mime_por_conteudo(conteudo: bytes) -> str | None:
    """Identifica o tipo MIME real pelos magic bytes, ignorando extensão falsificada (RF-POR-06)."""
    if not conteudo:
        return None
    if conteudo.startswith(b"%PDF-"):
        return "application/pdf"
    if conteudo.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if conteudo.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if conteudo.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if len(conteudo) >= 12 and conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "image/webp"
    if len(conteudo) >= 12 and conteudo[4:8] == b"ftyp":
        return "video/mp4"
    if conteudo.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    return None


def validar_conteudo_anexo(nome_arquivo: str, conteudo: bytes) -> str:
    """Valida tamanho máximo (10 MB) e assinatura binária permitida para anexos (RF-POR-06)."""
    if not isinstance(conteudo, bytes | bytearray) or len(conteudo) == 0:
        raise ValidationError(f"O anexo '{nome_arquivo}' está vazio.")
    if len(conteudo) > TAMANHO_MAXIMO_ANEXO_BYTES:
        raise ValidationError(
            f"O anexo '{nome_arquivo}' excede o limite máximo de 10 MB ({len(conteudo)} bytes)."
        )

    mime_real = detectar_mime_por_conteudo(bytes(conteudo))
    if mime_real not in MIMES_PERMITIDOS:
        raise ValidationError(
            f"Tipo de conteúdo não permitido para '{nome_arquivo}'. "
            "Envie apenas PDF, imagem ou vídeo curto válido."
        )
    return mime_real


def _nome_seguro(nome_arquivo: str) -> str:
    base = Path(str(nome_arquivo or "anexo")).name
    return "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in base)[:120]


def gerar_url_upload_assinada(
    orgao: Orgao,
    nome_arquivo: str,
    mime_esperado: str,
    tamanho_bytes: int,
    validade_minutos: int = 10,
) -> dict:
    """Emite URL assinada temporária para upload privado em storage Brasil/S3 (RF-POR-06, RNF-PLA-04)."""
    if mime_esperado not in MIMES_PERMITIDOS:
        raise ValidationError(f"Tipo MIME não permitido para upload: {mime_esperado!r}.")
    if tamanho_bytes <= 0 or tamanho_bytes > TAMANHO_MAXIMO_ANEXO_BYTES:
        raise ValidationError("Tamanho do anexo deve estar entre 1 byte e 10 MB.")

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    agora = timezone.now()
    expira_em = agora + timedelta(minutes=validade_minutos)
    storage_path = (
        f"orgaos/{orgao.id}/anexos/{agora:%Y/%m}/{secrets.token_hex(12)}-{_nome_seguro(nome_arquivo)}"
    )

    UploadAssinado.todos_orgaos.create(
        orgao=orgao,
        token_hash=token_hash,
        storage_path=storage_path,
        nome_original=_nome_seguro(nome_arquivo),
        mime_esperado=mime_esperado,
        tamanho_max_bytes=TAMANHO_MAXIMO_ANEXO_BYTES,
        expira_em=expira_em,
    )

    bucket = os.environ.get("AWS_STORAGE_BUCKET_NAME", "").strip()
    if bucket:
        import boto3

        cliente_s3 = boto3.client(
            "s3",
            endpoint_url=os.environ.get("AWS_S3_ENDPOINT_URL") or None,
            region_name=os.environ.get("AWS_S3_REGION_NAME", "sa-east-1"),
        )
        url_upload = cliente_s3.generate_presigned_url(
            "put_object",
            Params={"Bucket": bucket, "Key": storage_path, "ContentType": mime_esperado},
            ExpiresIn=validade_minutos * 60,
        )
    else:
        url_upload = f"/api/public/{orgao.slug}/anexos/upload/{token}"

    return {
        "url_upload": url_upload,
        "token": token,
        "storage_path": storage_path,
        "expira_em": expira_em.isoformat(),
    }
