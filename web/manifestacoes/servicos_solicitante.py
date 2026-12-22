import base64
import hashlib
import hmac
import re
import secrets

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from manifestacoes.models import (
    Manifestacao,
    ModoIdentificacao,
    OrigemSolicitante,
    Solicitante,
    SolicitanteContato,
    TermoLgpdVersao,
    TipoContato,
    TipoPessoa,
)
from manifestacoes.validadores import validar_cnpj, validar_cpf
from nucleo.models import Orgao
from nucleo.permissoes import Papel, normalizar_papel


def _chave_derivada(contexto: bytes) -> bytes:
    return hashlib.sha256(settings.SECRET_KEY.encode("utf-8") + b":" + contexto).digest()


def gerar_hash_cpf(cpf_digitos: str) -> str:
    """Gera HMAC-SHA256 determinístico do CPF para localizar recorrentes sem expor o dado."""
    return hmac.new(_chave_derivada(b"cpf-hash"), cpf_digitos.encode("utf-8"), hashlib.sha256).hexdigest()


def cifrar_cpf(cpf_digitos: str) -> str:
    """Cifra CPF em repouso com chave derivada e autenticação HMAC-SHA256."""
    nonce = secrets.token_bytes(16)
    chave_fluxo = hashlib.sha256(_chave_derivada(b"cpf-enc") + nonce).digest()
    dados = cpf_digitos.encode("utf-8")
    cifrado = bytes(b ^ chave_fluxo[i % len(chave_fluxo)] for i, b in enumerate(dados))
    tag = hmac.new(_chave_derivada(b"cpf-mac"), nonce + cifrado, hashlib.sha256).digest()
    return (
        f"v1:{base64.urlsafe_b64encode(nonce).decode('ascii')}:"
        f"{base64.urlsafe_b64encode(cifrado).decode('ascii')}:"
        f"{base64.urlsafe_b64encode(tag).decode('ascii')}"
    )


def decifrar_cpf(payload: str) -> str:
    """Decifra e autentica CPF cifrado com cifrar_cpf."""
    if not payload:
        return ""
    partes = payload.split(":")
    if len(partes) != 4 or partes[0] != "v1":
        raise ValidationError("Formato de CPF cifrado inválido.")
    nonce = base64.urlsafe_b64decode(partes[1])
    cifrado = base64.urlsafe_b64decode(partes[2])
    tag = base64.urlsafe_b64decode(partes[3])
    tag_esperada = hmac.new(_chave_derivada(b"cpf-mac"), nonce + cifrado, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, tag_esperada):
        raise ValidationError("Falha de integridade ao decifrar CPF.")
    chave_fluxo = hashlib.sha256(_chave_derivada(b"cpf-enc") + nonce).digest()
    return bytes(b ^ chave_fluxo[i % len(chave_fluxo)] for i, b in enumerate(cifrado)).decode("utf-8")


def obter_termo_lgpd_ativo(orgao: Orgao) -> TermoLgpdVersao:
    """Obtém a versão vigente do termo LGPD do órgão (ou cria versão inicial v1.0)."""
    termo = (
        TermoLgpdVersao.todos_orgaos.filter(orgao=orgao, ativo=True).order_by("-publicado_em", "-id").first()
    )
    if termo is not None:
        return termo
    termo, _ = TermoLgpdVersao.todos_orgaos.get_or_create(
        orgao=orgao,
        versao="v1.0",
        defaults={
            "texto": (
                "Autorizo o tratamento dos meus dados pessoais exclusivamente para análise, "
                "tramitação e resposta desta manifestação, nos termos da LGPD (Lei 13.709/2018)."
            ),
            "ativo": True,
        },
    )
    return termo


def obter_ou_criar_solicitante(
    orgao: Orgao,
    dados: dict,
    origem: str = OrigemSolicitante.PORTAL,
) -> Solicitante:
    """Valida aceite LGPD + CPF/CNPJ e cria ou reaproveita o solicitante do órgão (RN-POR-07, RF-POR-11)."""
    if not dados or dados.get("aceite_lgpd") is not True:
        raise ValidationError("É obrigatório registrar o aceite do termo LGPD para envio com identificação.")

    tipo_pessoa = str(dados.get("tipo_pessoa") or TipoPessoa.FISICA).strip()
    if tipo_pessoa not in TipoPessoa.values:
        raise ValidationError(f"Tipo de pessoa inválido: {tipo_pessoa!r}.")

    nome = str(dados.get("nome") or "").strip()
    if not nome:
        raise ValidationError("Informe o nome completo ou razão social do solicitante.")

    email = str(dados.get("email") or "").strip()
    endereco = dados.get("endereco")
    cpf_hash = ""
    cpf_cifrado = ""
    cnpj_limpo = ""

    if tipo_pessoa == TipoPessoa.FISICA:
        cpf_informado = str(dados.get("cpf") or "").strip()
        if cpf_informado:
            cpf_digitos = validar_cpf(cpf_informado)
            cpf_hash = gerar_hash_cpf(cpf_digitos)
            cpf_cifrado = cifrar_cpf(cpf_digitos)
    else:
        cnpj_limpo = validar_cnpj(str(dados.get("cnpj") or ""))

    termo_ativo = obter_termo_lgpd_ativo(orgao)
    agora = timezone.now()

    with transaction.atomic():
        solicitante = None
        if cpf_hash:
            solicitante = Solicitante.todos_orgaos.filter(orgao=orgao, cpf_hash=cpf_hash).first()
        elif cnpj_limpo:
            solicitante = Solicitante.todos_orgaos.filter(orgao=orgao, cnpj=cnpj_limpo).first()

        if solicitante is None:
            solicitante = Solicitante.todos_orgaos.create(
                orgao=orgao,
                tipo_pessoa=tipo_pessoa,
                nome=nome,
                cpf_cifrado=cpf_cifrado,
                cpf_hash=cpf_hash,
                cnpj=cnpj_limpo,
                email=email,
                endereco=endereco,
                termo_lgpd_versao=termo_ativo,
                consentimento_em=agora,
                origem=origem,
            )
        else:
            campos_atualizar = ["nome", "termo_lgpd_versao", "consentimento_em"]
            solicitante.nome = nome
            solicitante.termo_lgpd_versao = termo_ativo
            solicitante.consentimento_em = agora
            if email:
                solicitante.email = email
                campos_atualizar.append("email")
            if endereco is not None:
                solicitante.endereco = endereco
                campos_atualizar.append("endereco")
            solicitante.save(update_fields=campos_atualizar)

        for contato in dados.get("contatos") or ():
            tipo_c = str(contato.get("tipo") or TipoContato.TELEFONE)
            valor_c = str(contato.get("valor") or "").strip()
            if valor_c and tipo_c in TipoContato.values:
                SolicitanteContato.todos_orgaos.get_or_create(
                    orgao=orgao,
                    solicitante=solicitante,
                    tipo=tipo_c,
                    valor=valor_c,
                )

    return solicitante


def buscar_solicitantes_existentes(orgao: Orgao, termo: str, limite: int = 10) -> list[dict]:
    """Sugere solicitantes já cadastrados no órgão por nome, CPF, CNPJ ou telefone (RF-POR-12)."""
    consulta = str(termo or "").strip()
    if not consulta:
        return []

    digitos = re.sub(r"\D", "", consulta)
    filtro = Q(nome__icontains=consulta) | Q(contatos__valor__icontains=consulta)
    if len(digitos) == 11:
        filtro |= Q(cpf_hash=gerar_hash_cpf(digitos))
    elif len(digitos) == 14:
        filtro |= Q(cnpj=digitos)

    solicitantes = (
        Solicitante.todos_orgaos.filter(orgao=orgao)
        .filter(filtro)
        .annotate(total_manifestacoes=Count("manifestacoes", distinct=True))
        .distinct()
        .order_by("nome")[:limite]
    )

    resultado: list[dict] = []
    for sol in solicitantes:
        protocolos = list(
            Manifestacao.todos_orgaos.filter(orgao=orgao, solicitante=sol)
            .order_by("-criado_em")
            .values_list("protocolo", flat=True)[:5]
        )
        resultado.append(
            {
                "id": sol.id,
                "nome": sol.nome,
                "tipo_pessoa": sol.tipo_pessoa,
                "email": sol.email,
                "total_manifestacoes": int(sol.total_manifestacoes),
                "protocolos_recentes": protocolos,
            }
        )
    return resultado


def obter_solicitante_para_papel(manifestacao: Manifestacao, papel: Papel | str) -> dict:
    """Aplica sigilo de identidade para setores respondentes (RN-POR-02)."""
    papel_norm = normalizar_papel(papel)
    if manifestacao.identificacao == ModoIdentificacao.ANONIMA or manifestacao.solicitante is None:
        return {"visivel": False, "nome": "manifestante anônimo", "email": None, "tipo_pessoa": None}

    if manifestacao.identificacao == ModoIdentificacao.SIGILOSA and papel_norm not in {
        Papel.OUVIDOR,
        Papel.ADMIN_ORGAO,
    }:
        return {"visivel": False, "nome": "manifestante sigiloso", "email": None, "tipo_pessoa": None}

    sol = manifestacao.solicitante
    return {
        "visivel": True,
        "nome": sol.nome,
        "email": sol.email,
        "tipo_pessoa": sol.tipo_pessoa,
    }
