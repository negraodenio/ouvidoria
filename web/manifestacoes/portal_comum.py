import re

from django.core.exceptions import ValidationError
from django.http import Http404
from django.urls import reverse

from nucleo.models import Orgao
from nucleo.servicos_configuracao import obter_configuracao_orgao
from nucleo.servicos_endereco import buscar_ou_criar_endereco

MAXIMO_ANEXOS_ENVIO = 5


def carregar_orgao_ativo(slug: str) -> Orgao:
    """Busca um órgão ativo pelo slug público ou devolve HTTP 404."""
    orgao = Orgao.todos_orgaos.select_related("municipio__uf").filter(slug=slug, ativo=True).first()
    if orgao is None:
        raise Http404("Portal do órgão não encontrado.")
    return orgao


def _gerar_sigla(nome: str) -> str:
    iniciais = "".join(parte[0] for parte in str(nome or "").split() if parte and parte[0].isalnum())
    return (iniciais[:3] or str(nome or "OV")[:2]).upper()


def construir_contexto_portal(orgao: Orgao, pagina_ativa: str = "") -> dict:
    """Monta identidade visual, cabeçalho e menu do portal público do órgão."""
    config = obter_configuracao_orgao(orgao)
    nome_exibicao = config.nome_exibicao or orgao.nome
    cor_primaria = config.cor_primaria or "#1351b4"
    cor_secundaria = config.cor_secundaria or "#0c326f"
    estilo_orgao = f"--marca: {cor_primaria}; --marca-escura: {cor_secundaria};"

    url_carta = config.link_carta_servicos or reverse("portal_carta_servicos", kwargs={"slug": orgao.slug})
    menu = [
        {
            "texto": "Início",
            "href": reverse("portal_orgao", kwargs={"slug": orgao.slug}),
            "ativo": pagina_ativa == "inicio",
        },
        {
            "texto": "Nova manifestação",
            "href": reverse("portal_nova_manifestacao", kwargs={"slug": orgao.slug}),
            "ativo": pagina_ativa == "nova",
        },
        {
            "texto": "Consultar protocolo",
            "href": reverse("portal_consultar", kwargs={"slug": orgao.slug}),
            "ativo": pagina_ativa == "consultar",
        },
        {
            "texto": "Carta de Serviços",
            "href": url_carta,
            "ativo": pagina_ativa == "carta",
        },
        {
            "texto": "Mapa do bairro",
            "href": reverse("portal_mapa_transparencia", kwargs={"slug": orgao.slug}),
            "ativo": pagina_ativa == "mapa",
        },
    ]

    orgao_visivel = {
        "sigla": _gerar_sigla(nome_exibicao),
        "nome": nome_exibicao,
        "subtitulo": "Ouvidoria Pública e Acesso à Informação (LAI)",
        "endereco": f"{orgao.municipio.nome}/{orgao.municipio.uf_id}",
        "horario": "Atendimento eletrônico 24h · Acompanhamento por protocolo",
        "brasao_url": config.brasao_url,
    }
    return {
        "orgao_objeto": orgao,
        "orgao": orgao_visivel,
        "config": config,
        "estilo_orgao": estilo_orgao,
        "menu": menu,
        "url_carta_servicos": url_carta,
    }


def resolver_endereco_opcional(cep: str, logradouro: str = ""):
    """Normaliza endereço pelo CEP quando informado pelo cidadão."""
    digitos = re.sub(r"\D", "", str(cep or ""))
    if not digitos:
        return None
    if len(digitos) != 8:
        raise ValidationError("Informe um CEP válido com 8 dígitos ou deixe o campo em branco.")
    return buscar_ou_criar_endereco(digitos, logradouro=str(logradouro or "").strip() or None)


def extrair_arquivos_upload(request) -> list[dict]:
    """Extrai até 5 anexos enviados no multipart para validação pelo serviço."""
    arquivos = request.FILES.getlist("anexos")
    if len(arquivos) > MAXIMO_ANEXOS_ENVIO:
        raise ValidationError(f"Envie no máximo {MAXIMO_ANEXOS_ENVIO} arquivos por vez.")
    return [{"nome": arq.name, "conteudo": arq.read()} for arq in arquivos]
