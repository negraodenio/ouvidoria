import re

from django.core.exceptions import ValidationError

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def validar_cor_hex(cor: str) -> str:
    """Valida e normaliza uma cor hexadecimal #RRGGBB."""
    valor = str(cor or "").strip()
    if not _HEX_RE.match(valor):
        raise ValidationError(f"Cor hexadecimal inválida: {cor!r}. Use o formato #RRGGBB.")
    return valor.lower()


def _canal_linear(componente: int) -> float:
    srgb = componente / 255.0
    if srgb <= 0.04045:
        return srgb / 12.92
    return ((srgb + 0.055) / 1.055) ** 2.4


def calcular_luminancia_relativa(cor_hex: str) -> float:
    """Calcula a luminância relativa WCAG 2.1 para uma cor #RRGGBB."""
    cor = validar_cor_hex(cor_hex)
    r = _canal_linear(int(cor[1:3], 16))
    g = _canal_linear(int(cor[3:5], 16))
    b = _canal_linear(int(cor[5:7], 16))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def calcular_razao_contraste(cor_a: str, cor_b: str) -> float:
    """Calcula a razão de contraste WCAG entre duas cores (de 1.0 a 21.0)."""
    lum_a = calcular_luminancia_relativa(cor_a)
    lum_b = calcular_luminancia_relativa(cor_b)
    clara = max(lum_a, lum_b)
    escura = min(lum_a, lum_b)
    return (clara + 0.05) / (escura + 0.05)


def validar_contraste_wcag_aa(cor_frente: str, cor_fundo: str, minimo: float = 4.5) -> float:
    """Garante contraste mínimo WCAG AA; lança ValidationError se insuficiente (RF-CFG-05)."""
    frente = validar_cor_hex(cor_frente)
    fundo = validar_cor_hex(cor_fundo)
    razao = calcular_razao_contraste(frente, fundo)
    if razao < minimo:
        raise ValidationError(
            f"Contraste insuficiente entre {frente} e {fundo} ({razao:.2f}:1); "
            f"o mínimo WCAG AA é {minimo:.1f}:1."
        )
    return razao
