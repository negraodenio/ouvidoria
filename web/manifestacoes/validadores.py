import re

from django.core.exceptions import ValidationError

from manifestacoes.models import FluxoManifestacao, ModoIdentificacao, TipoManifestacao

DEFINICOES_LEGAIS_TIPOS: dict[str, str] = {
    TipoManifestacao.RECLAMACAO: (
        "Demonstração de insatisfação relativa à prestação de serviço público ou conduta de agente."
    ),
    TipoManifestacao.DENUNCIA: (
        "Comunicação de prática de ato ilícito ou irregularidade cuja solução dependa de apuração."
    ),
    TipoManifestacao.SOLICITACAO: (
        "Requerimento de adoção de providência por parte da administração pública."
    ),
    TipoManifestacao.SUGESTAO: (
        "Proposição de ideia ou formulação de proposta de aprimoramento de políticas e serviços."
    ),
    TipoManifestacao.ELOGIO: (
        "Demonstração de reconhecimento ou satisfação sobre o serviço oferecido ou atendimento."
    ),
    TipoManifestacao.PEDIDO_INFORMACAO: (
        "Pedido de acesso a informação pública regido pela Lei 12.527/2011 (LAI); exige identificação."
    ),
}


def validar_cpf(valor: str) -> str:
    """Valida CPF pelos dois dígitos verificadores e devolve 11 dígitos como texto (RF-POR-11)."""
    digitos = re.sub(r"\D", "", str(valor or ""))
    if len(digitos) != 11 or len(set(digitos)) == 1:
        raise ValidationError("CPF inválido: informe 11 dígitos válidos.")

    soma_1 = sum(int(digitos[i]) * (10 - i) for i in range(9))
    dv_1 = (soma_1 * 10 % 11) % 10
    if dv_1 != int(digitos[9]):
        raise ValidationError("CPF inválido: dígito verificador incorreto.")

    soma_2 = sum(int(digitos[i]) * (11 - i) for i in range(10))
    dv_2 = (soma_2 * 10 % 11) % 10
    if dv_2 != int(digitos[10]):
        raise ValidationError("CPF inválido: dígito verificador incorreto.")

    return digitos


def validar_cnpj(valor: str) -> str:
    """Valida CNPJ pelos dois dígitos verificadores e devolve 14 dígitos como texto (RF-POR-11)."""
    digitos = re.sub(r"\D", "", str(valor or ""))
    if len(digitos) != 14 or len(set(digitos)) == 1:
        raise ValidationError("CNPJ inválido: informe 14 dígitos válidos.")

    pesos_1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    resto_1 = sum(int(digitos[i]) * pesos_1[i] for i in range(12)) % 11
    dv_1 = 0 if resto_1 < 2 else 11 - resto_1
    if dv_1 != int(digitos[12]):
        raise ValidationError("CNPJ inválido: dígito verificador incorreto.")

    pesos_2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    resto_2 = sum(int(digitos[i]) * pesos_2[i] for i in range(13)) % 11
    dv_2 = 0 if resto_2 < 2 else 11 - resto_2
    if dv_2 != int(digitos[13]):
        raise ValidationError("CNPJ inválido: dígito verificador incorreto.")

    return digitos


def validar_tipo_e_fluxo(tipo: str, fluxo: str | None = None) -> tuple[str, str]:
    """Valida o tipo obrigatório (sem valor padrão) e deriva o fluxo legal (RN-POR-14)."""
    tipo_limpo = str(tipo or "").strip()
    if not tipo_limpo or tipo_limpo not in TipoManifestacao.values:
        raise ValidationError("Escolha o tipo da manifestação antes de enviar.")

    fluxo_derivado = (
        FluxoManifestacao.LAI
        if tipo_limpo == TipoManifestacao.PEDIDO_INFORMACAO
        else FluxoManifestacao.OUVIDORIA
    )
    if fluxo is not None:
        fluxo_limpo = str(fluxo).strip()
        if fluxo_limpo not in FluxoManifestacao.values:
            raise ValidationError(f"Fluxo inválido: {fluxo!r}.")
        if fluxo_limpo != fluxo_derivado:
            raise ValidationError("O tipo selecionado não corresponde ao fluxo informado.")

    return tipo_limpo, fluxo_derivado


def validar_modo_identificacao(fluxo: str, identificacao: str) -> str:
    """Valida o modo de identificação e bloqueia pedido LAI anônimo (RN-POR-02, RN-POR-03)."""
    modo = str(identificacao or "").strip()
    if modo not in ModoIdentificacao.values:
        raise ValidationError("Escolha o modo de identificação (identificada, sigilosa ou anônima).")
    if fluxo == FluxoManifestacao.LAI and modo == ModoIdentificacao.ANONIMA:
        raise ValidationError(
            "Pedido de acesso à informação (LAI, Lei 12.527/2011) exige identificação "
            "e não pode ser registrado de forma anônima."
        )
    return modo
