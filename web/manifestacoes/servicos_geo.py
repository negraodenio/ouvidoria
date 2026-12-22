import math
from decimal import Decimal

from django.core.exceptions import ValidationError

from nucleo.models import Endereco, Orgao, Regiao

PRECISAO_MAXIMA_METROS = 100


def validar_precisao_localizacao(precisao_metros: int | None) -> None:
    """Exige ajuste manual do pino no mapa quando a precisão do GPS supera 100 m (RF-POR-16)."""
    if precisao_metros is not None and int(precisao_metros) > PRECISAO_MAXIMA_METROS:
        raise ValidationError(
            f"Precisão da localização insuficiente ({precisao_metros} m). "
            "Ajuste o pino no mapa antes de gravar a ocorrência."
        )


def _distancia_haversine_metros(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    raio_terra = 6_371_000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * raio_terra * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def geocodificar_reverso_local(
    orgao: Orgao,
    lat: float | Decimal,
    lng: float | Decimal,
    precisao_metros: int | None = None,
) -> dict:
    """Localiza o endereço mais próximo no banco a partir de coordenadas do celular (RF-POR-16)."""
    if precisao_metros is not None and int(precisao_metros) > PRECISAO_MAXIMA_METROS:
        return {
            "precisao_valida": False,
            "exige_ajuste_mapa": True,
            "mensagem": (
                f"Precisão de {precisao_metros} m exige ajuste manual do pino no mapa antes de gravar."
            ),
            "endereco": None,
            "municipio": None,
            "regiao": None,
            "distancia_metros": None,
            "confirmacao": "",
        }

    lat_f = float(lat)
    lng_f = float(lng)
    candidatos = list(
        Endereco.objects.select_related("bairro__municipio__uf").filter(
            lat__isnull=False,
            lng__isnull=False,
            bairro__municipio_id=orgao.municipio_id,
        )
    )
    if not candidatos:
        candidatos = list(
            Endereco.objects.select_related("bairro__municipio__uf").filter(
                lat__isnull=False, lng__isnull=False
            )
        )

    if not candidatos:
        raise ValidationError("Nenhum endereço georreferenciado disponível para confirmação local.")

    mais_proximo = min(
        candidatos,
        key=lambda e: _distancia_haversine_metros(lat_f, lng_f, float(e.lat), float(e.lng)),
    )
    distancia = _distancia_haversine_metros(lat_f, lng_f, float(mais_proximo.lat), float(mais_proximo.lng))
    regiao = Regiao.todos_orgaos.filter(orgao=orgao).order_by("id").first()
    bairro = mais_proximo.bairro
    confirmacao = (
        f"{mais_proximo.logradouro}, {bairro.nome} — {bairro.municipio.nome}/{bairro.municipio.uf_id}"
    )

    return {
        "precisao_valida": True,
        "exige_ajuste_mapa": False,
        "mensagem": "Confirme se o local sugerido corresponde ao ponto da ocorrência.",
        "endereco": mais_proximo,
        "municipio": bairro.municipio,
        "regiao": regiao,
        "distancia_metros": round(distancia, 1),
        "confirmacao": confirmacao,
    }
