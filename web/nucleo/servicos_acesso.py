import hashlib
import re
import secrets
from datetime import datetime, timedelta

import pyotp
import segno
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from nucleo.models import (
    BloqueioLogin,
    CodigoRecuperacaoTotp,
    DispositivoTotp,
    Lotacao,
    Orgao,
    TokenRedefinicaoSenha,
)

MAX_TENTATIVAS_LOGIN = 5
MINUTOS_BLOQUEIO_LOGIN = 15
VALIDADE_MAXIMA_REDEFINICAO = timedelta(hours=1)
QUANTIDADE_CODIGOS_RECUPERACAO = 8


def _normalizar_identificador(identificador: str) -> str:
    return str(identificador or "").strip().lower()


def _hash_token(valor: str) -> str:
    return hashlib.sha256(str(valor or "").strip().encode("utf-8")).hexdigest()


def _normalizar_codigo_recuperacao(codigo: str) -> str:
    limpo = re.sub(r"[^A-Za-z0-9]", "", str(codigo or "")).upper()
    return limpo


def _hash_codigo_recuperacao(codigo: str) -> str:
    return _hash_token(_normalizar_codigo_recuperacao(codigo))


def esta_bloqueado(identificador: str) -> tuple[bool, datetime | None]:
    """Verifica se o identificador está dentro da janela de bloqueio de 15 minutos."""
    chave = _normalizar_identificador(identificador)
    if not chave:
        return False, None
    bloqueio = BloqueioLogin.objects.filter(identificador=chave).first()
    if bloqueio and bloqueio.bloqueado_ate and bloqueio.bloqueado_ate > timezone.now():
        return True, bloqueio.bloqueado_ate
    return False, None


def registrar_falha_login(identificador: str) -> BloqueioLogin:
    """Incrementa tentativas inválidas consecutivas e bloqueia por 15 min na 5ª falha."""
    chave = _normalizar_identificador(identificador)
    agora = timezone.now()
    with transaction.atomic():
        bloqueio, _ = BloqueioLogin.objects.select_for_update().get_or_create(identificador=chave)
        if bloqueio.bloqueado_ate and bloqueio.bloqueado_ate <= agora:
            bloqueio.falhas_consecutivas = 0
            bloqueio.bloqueado_ate = None
        bloqueio.falhas_consecutivas += 1
        bloqueio.ultima_falha_em = agora
        if bloqueio.falhas_consecutivas >= MAX_TENTATIVAS_LOGIN:
            bloqueio.bloqueado_ate = agora + timedelta(minutes=MINUTOS_BLOQUEIO_LOGIN)
        bloqueio.save(update_fields=["falhas_consecutivas", "ultima_falha_em", "bloqueado_ate"])
    return bloqueio


def limpar_falhas_login(identificador: str) -> None:
    """Zera o contador de tentativas inválidas após autenticação bem-sucedida."""
    chave = _normalizar_identificador(identificador)
    if not chave:
        return
    BloqueioLogin.objects.filter(identificador=chave).update(falhas_consecutivas=0, bloqueado_ate=None)


def autenticar_servidor(identificador: str, senha: str, orgao_slug: str = ""):
    """Autentica usuário do órgão aplicando bloqueio após 5 falhas (RF-ACE-05)."""
    User = get_user_model()
    chave = _normalizar_identificador(identificador)
    bloqueado, _ = esta_bloqueado(chave)
    if bloqueado:
        raise ValidationError(
            "Conta temporariamente bloqueada por 15 minutos após excesso de tentativas inválidas."
        )

    user = User.objects.filter(Q(email__iexact=chave) | Q(username__iexact=chave)).first()
    if user is None or not user.is_active or not user.check_password(senha):
        registrar_falha_login(chave)
        raise ValidationError("E-mail/usuário ou senha inválidos.")

    hoje = timezone.localdate()
    lotacoes_ativas = Lotacao.todos_orgaos.filter(
        pessoa__user=user,
        inicio__lte=hoje,
        orgao__ativo=True,
    ).filter(Q(fim__isnull=True) | Q(fim__gt=hoje))

    if orgao_slug:
        orgao = Orgao.todos_orgaos.filter(slug=orgao_slug.strip(), ativo=True).first()
        if orgao is None or (not user.is_superuser and not lotacoes_ativas.filter(orgao=orgao).exists()):
            registrar_falha_login(chave)
            raise ValidationError("Usuário sem vínculo ativo no órgão informado.")
    else:
        primeira = lotacoes_ativas.select_related("orgao").first()
        if primeira is not None:
            orgao = primeira.orgao
        elif user.is_superuser:
            orgao = Orgao.todos_orgaos.filter(ativo=True).first()
            if orgao is None:
                raise ValidationError("Nenhum órgão ativo cadastrado.")
        else:
            registrar_falha_login(chave)
            raise ValidationError("Usuário sem vínculo ativo em nenhum órgão.")

    limpar_falhas_login(chave)
    return user, orgao


def usuario_possui_totp_confirmado(user) -> bool:
    """Retorna True se o usuário possui dispositivo TOTP confirmado."""
    if not user or not getattr(user, "pk", None):
        return False
    return DispositivoTotp.objects.filter(user=user, confirmado=True).exists()


def gerar_ou_obter_dispositivo_totp_pendente(user) -> tuple[DispositivoTotp, str, str]:
    """Cria ou reutiliza segredo TOTP pendente e devolve URI + QR Code SVG."""
    dispositivo = DispositivoTotp.objects.filter(user=user).first()
    if dispositivo is None or dispositivo.confirmado:
        segredo = pyotp.random_base32()
        dispositivo, _ = DispositivoTotp.objects.update_or_create(
            user=user,
            defaults={"segredo": segredo, "confirmado": False, "confirmado_em": None},
        )
    rotulo = user.email or user.username
    uri = pyotp.TOTP(dispositivo.segredo).provisioning_uri(name=rotulo, issuer_name="VOX.ia")
    qr_svg = segno.make(uri).svg_inline(scale=4)
    return dispositivo, uri, qr_svg


def gerar_codigos_recuperacao(user, quantidade: int = QUANTIDADE_CODIGOS_RECUPERACAO) -> list[str]:
    """Gera novos códigos de recuperação de uso único e salva apenas seus hashes."""
    alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    codigos: list[str] = []
    registros: list[CodigoRecuperacaoTotp] = []

    for _ in range(quantidade):
        parte_a = "".join(secrets.choice(alfabeto) for _ in range(4))
        parte_b = "".join(secrets.choice(alfabeto) for _ in range(4))
        codigo = f"{parte_a}-{parte_b}"
        codigos.append(codigo)
        registros.append(
            CodigoRecuperacaoTotp(
                user=user,
                codigo_hash=_hash_codigo_recuperacao(codigo),
            )
        )

    with transaction.atomic():
        CodigoRecuperacaoTotp.objects.filter(user=user, usado_em__isnull=True).delete()
        CodigoRecuperacaoTotp.objects.bulk_create(registros)

    return codigos


def confirmar_dispositivo_totp(user, codigo: str) -> list[str]:
    """Valida o primeiro código do aplicativo autenticador e ativa o 2FA."""
    dispositivo = DispositivoTotp.objects.filter(user=user).first()
    if dispositivo is None:
        raise ValidationError("Nenhum dispositivo TOTP iniciado para este usuário.")

    codigo_limpo = re.sub(r"[\s-]", "", str(codigo or ""))
    if not pyotp.TOTP(dispositivo.segredo).verify(codigo_limpo, valid_window=1):
        raise ValidationError("Código autenticador inválido ou expirado.")

    dispositivo.confirmado = True
    dispositivo.confirmado_em = timezone.now()
    dispositivo.save(update_fields=["confirmado", "confirmado_em"])
    return gerar_codigos_recuperacao(user)


def configurar_totp_confirmado(user) -> list[str]:
    """Configura e confirma o dispositivo TOTP do usuário, retornando códigos de recuperação."""
    DispositivoTotp.objects.update_or_create(
        user=user,
        defaults={
            "segredo": pyotp.random_base32(),
            "confirmado": True,
            "confirmado_em": timezone.now(),
        },
    )
    return gerar_codigos_recuperacao(user)


def verificar_segundo_fator(user, codigo: str) -> bool:
    """Valida código TOTP atual ou consome atomicamente um código de recuperação."""
    dispositivo = DispositivoTotp.objects.filter(user=user, confirmado=True).first()
    if dispositivo is None:
        return False

    codigo_totp = re.sub(r"[\s-]", "", str(codigo or ""))
    if codigo_totp.isdigit() and len(codigo_totp) == 6:
        if pyotp.TOTP(dispositivo.segredo).verify(codigo_totp, valid_window=1):
            return True

    hash_recup = _hash_codigo_recuperacao(codigo)
    if not hash_recup:
        return False

    atualizados = CodigoRecuperacaoTotp.objects.filter(
        user=user,
        codigo_hash=hash_recup,
        usado_em__isnull=True,
    ).update(usado_em=timezone.now())
    return atualizados == 1


def criar_token_redefinicao_senha(
    user, validade: timedelta = VALIDADE_MAXIMA_REDEFINICAO
) -> tuple[str, TokenRedefinicaoSenha]:
    """Emite token de redefinição de senha de uso único válido por no máximo 1 hora."""
    if validade <= timedelta(0) or validade > VALIDADE_MAXIMA_REDEFINICAO:
        validade = VALIDADE_MAXIMA_REDEFINICAO

    token_bruto = secrets.token_urlsafe(32)
    agora = timezone.now()
    registro = TokenRedefinicaoSenha.objects.create(
        user=user,
        token_hash=_hash_token(token_bruto),
        expira_em=agora + validade,
    )
    return token_bruto, registro


def validar_token_redefinicao_senha(token_bruto: str) -> TokenRedefinicaoSenha:
    """Garante que o link de redefinição existe, não foi usado e está dentro do prazo de 1h."""
    registro = (
        TokenRedefinicaoSenha.objects.select_related("user")
        .filter(token_hash=_hash_token(token_bruto))
        .first()
    )
    if registro is None or registro.usado_em is not None or registro.expira_em <= timezone.now():
        raise ValidationError("Este link de redefinição já foi utilizado ou expirou. Solicite um novo link.")
    return registro


def consumir_token_redefinicao_senha(token_bruto: str, nova_senha: str):
    """Consome o token em transação atômica e altera a senha do usuário."""
    agora = timezone.now()
    with transaction.atomic():
        registro = (
            TokenRedefinicaoSenha.objects.select_for_update()
            .select_related("user")
            .filter(token_hash=_hash_token(token_bruto))
            .first()
        )
        if registro is None or registro.usado_em is not None or registro.expira_em <= agora:
            raise ValidationError(
                "Este link de redefinição já foi utilizado ou expirou. Solicite um novo link."
            )

        validate_password(nova_senha, user=registro.user)
        registro.user.set_password(nova_senha)
        registro.user.save(update_fields=["password"])
        registro.usado_em = agora
        registro.save(update_fields=["usado_em"])
        return registro.user
