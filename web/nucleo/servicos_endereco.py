import json
import re
from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from urllib.error import URLError
from urllib.request import urlopen

from django.core.exceptions import ValidationError
from django.db import transaction

from nucleo.models import UF, Bairro, Endereco, Municipio

UFS_BRASIL = {
    "AC": "Acre",
    "AL": "Alagoas",
    "AP": "Amapá",
    "AM": "Amazonas",
    "BA": "Bahia",
    "CE": "Ceará",
    "DF": "Distrito Federal",
    "ES": "Espírito Santo",
    "GO": "Goiás",
    "MA": "Maranhão",
    "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul",
    "MG": "Minas Gerais",
    "PA": "Pará",
    "PB": "Paraíba",
    "PR": "Paraná",
    "PE": "Pernambuco",
    "PI": "Piauí",
    "RJ": "Rio de Janeiro",
    "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul",
    "RO": "Rondônia",
    "RR": "Roraima",
    "SC": "Santa Catarina",
    "SP": "São Paulo",
    "SE": "Sergipe",
    "TO": "Tocantins",
}


def normalizar_cep(cep: str) -> str:
    """Normaliza o CEP para texto com exatamente 8 dígitos, preservando zeros à esquerda."""
    digitos = re.sub(r"\D", "", str(cep or ""))
    if len(digitos) != 8:
        raise ValidationError("CEP inválido: informe exatamente 8 dígitos numéricos.")
    return digitos


def consultar_cep_viacep(cep: str, timeout: float = 5.0) -> dict:
    """Consulta endereço oficial por CEP usando a API pública do ViaCEP."""
    cep_limpo = normalizar_cep(cep)
    url = f"https://viacep.com.br/ws/{cep_limpo}/json/"
    try:
        with urlopen(url, timeout=timeout) as resposta:  # noqa: S310
            dados = json.loads(resposta.read().decode("utf-8"))
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ValidationError("Não foi possível consultar o CEP no serviço externo.") from exc

    if not isinstance(dados, dict) or dados.get("erro"):
        raise ValidationError("CEP não encontrado na base oficial.")
    return dados


def _para_decimal(valor: object) -> Decimal | None:
    if valor in (None, ""):
        return None
    try:
        return Decimal(str(valor))
    except InvalidOperation as exc:
        raise ValidationError(f"Coordenada geográfica inválida: {valor!r}.") from exc


def buscar_ou_criar_endereco(
    cep: str,
    logradouro: str | None = None,
    cliente_cep: Callable[[str], dict] | None = None,
) -> Endereco:
    """Obtém ou cria endereço em 3FN (UF -> Município -> Bairro -> Endereço) sem duplicar linhas."""
    cep_normalizado = normalizar_cep(cep)
    dados = (cliente_cep or consultar_cep_viacep)(cep_normalizado)

    uf_sigla = str(dados.get("uf", "")).strip().upper()
    if len(uf_sigla) != 2:
        raise ValidationError("Resposta da API de CEP sem sigla de UF válida.")
    uf_nome = str(dados.get("uf_nome") or UFS_BRASIL.get(uf_sigla, uf_sigla)).strip()

    codigo_ibge = re.sub(r"\D", "", str(dados.get("ibge", "")))
    if len(codigo_ibge) != 7:
        raise ValidationError("Resposta da API de CEP sem código IBGE municipal válido.")
    municipio_nome = str(dados.get("localidade", "")).strip()
    if not municipio_nome:
        raise ValidationError("Resposta da API de CEP sem nome do município.")

    bairro_nome = str(dados.get("bairro", "")).strip() or "Centro"
    logradouro_final = str(logradouro if logradouro is not None else dados.get("logradouro", "")).strip()
    if not logradouro_final:
        raise ValidationError("Informe o logradouro do endereço.")

    lat = _para_decimal(dados.get("lat"))
    lng = _para_decimal(dados.get("lng"))

    with transaction.atomic():
        uf, _ = UF.objects.get_or_create(sigla=uf_sigla, defaults={"nome": uf_nome})
        municipio, _ = Municipio.objects.get_or_create(
            codigo_ibge=codigo_ibge,
            defaults={"uf": uf, "nome": municipio_nome},
        )
        bairro, _ = Bairro.objects.get_or_create(municipio=municipio, nome=bairro_nome)
        endereco, criado = Endereco.objects.get_or_create(
            bairro=bairro,
            cep=cep_normalizado,
            logradouro=logradouro_final,
            defaults={"lat": lat, "lng": lng},
        )
        if not criado and (
            (endereco.lat is None and lat is not None) or (endereco.lng is None and lng is not None)
        ):
            if endereco.lat is None and lat is not None:
                endereco.lat = lat
            if endereco.lng is None and lng is not None:
                endereco.lng = lng
            endereco.save(update_fields=["lat", "lng"])

    return endereco
