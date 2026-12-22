from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone

from manifestacoes.models import (
    AcessoDadoPessoal,
    CienciaManifestacao,
    Encaminhamento,
    Manifestacao,
    MensagemInterna,
    ModeloResposta,
    SituacaoEncaminhamento,
)
from manifestacoes.servicos import registrar_manifestacao
from manifestacoes.servicos_fluxo import (
    ESTADOS_POR_SITUACAO,
    calcular_semaforo_prazo,
    obter_situacao_manifestacao,
    resolver_contexto_ator,
)
from manifestacoes.servicos_solicitante import decifrar_cpf
from nucleo.models import Assunto, Lotacao, Orgao, Pessoa, Unidade
from nucleo.permissoes import Papel, pode_executar

_PAPEIS_VISAO_AMPLA = frozenset({Papel.ADMIN_ORGAO, Papel.OUVIDOR, Papel.GESTOR})


def _unidades_ativas_usuario(orgao: Orgao, pessoa: Pessoa) -> list[int]:
    hoje = timezone.localdate()
    return list(
        Lotacao.todos_orgaos.filter(
            orgao=orgao,
            pessoa=pessoa,
            inicio__lte=hoje,
        )
        .filter(Q(fim__isnull=True) | Q(fim__gt=hoje))
        .values_list("unidade_id", flat=True)
    )


def filtrar_fila_manifestacoes(
    orgao: Orgao,
    usuario,
    *,
    situacao: str = "",
    status: str = "",
    unidade_id: int | None = None,
    tipo: str = "",
    assunto_id: int | None = None,
    prazo: str = "",
    canal: str = "",
    texto: str = "",
    situacao_encaminhamento: str = "",
    pagina: int = 1,
    por_pagina: int = 25,
) -> dict:
    """Filtra fila de manifestações respeitando escopo de papel, 5 situações e ciência (RF-ATE-02, 10, 11)."""
    pessoa, papeis, papel_principal = resolver_contexto_ator(orgao, usuario)
    visao_ampla = bool(papeis & _PAPEIS_VISAO_AMPLA)
    unidades_usuario = _unidades_ativas_usuario(orgao, pessoa)

    qs = (
        Manifestacao.todos_orgaos.select_related("assunto", "solicitante")
        .filter(orgao=orgao)
        .order_by("-criado_em", "-id")
    )

    if not visao_ampla:
        filtro_enc = Q(encaminhamentos__para_unidade_id__in=unidades_usuario) | Q(
            encaminhamentos__para_pessoa=pessoa
        )
        qs = qs.filter(filtro_enc)

    if situacao_encaminhamento:
        if visao_ampla:
            qs = qs.filter(encaminhamentos__situacao=situacao_encaminhamento)
        else:
            qs = qs.filter(
                encaminhamentos__para_unidade_id__in=unidades_usuario,
                encaminhamentos__situacao=situacao_encaminhamento,
            )

    if situacao and situacao in ESTADOS_POR_SITUACAO:
        qs = qs.filter(status__in=ESTADOS_POR_SITUACAO[situacao])
    elif status:
        qs = qs.filter(status=status)

    if unidade_id:
        qs = qs.filter(encaminhamentos__para_unidade_id=unidade_id)
    if tipo:
        qs = qs.filter(tipo=tipo)
    if assunto_id:
        qs = qs.filter(assunto_id=assunto_id)
    if canal:
        qs = qs.filter(canal=canal)

    hoje = timezone.localdate()
    if prazo == "vencidas":
        qs = qs.filter(prazo_final__lt=hoje)
    elif prazo == "vence_5d":
        qs = qs.filter(prazo_final__gte=hoje, prazo_final__lte=hoje + timedelta(days=5))
    elif prazo == "no_prazo":
        qs = qs.filter(prazo_final__gte=hoje)

    texto_limpo = str(texto or "").strip()
    if texto_limpo:
        filtro_txt = (
            Q(protocolo__icontains=texto_limpo)
            | Q(descricao__icontains=texto_limpo)
            | Q(assunto__nome__icontains=texto_limpo)
        )
        qs = qs.filter(filtro_txt)

    qs = qs.distinct()
    paginador = Paginator(qs, por_pagina)
    pagina_obj = paginador.get_page(pagina)

    ids_pagina = [m.id for m in pagina_obj.object_list]
    vistas = set(
        CienciaManifestacao.todos_orgaos.filter(
            orgao=orgao,
            pessoa=pessoa,
            manifestacao_id__in=ids_pagina,
        ).values_list("manifestacao_id", flat=True)
    )
    encs_por_manif: dict[int, list[Encaminhamento]] = {}
    for enc in (
        Encaminhamento.todos_orgaos.select_related("para_unidade", "para_pessoa")
        .filter(orgao=orgao, manifestacao_id__in=ids_pagina)
        .order_by("criado_em", "id")
    ):
        encs_por_manif.setdefault(enc.manifestacao_id, []).append(enc)

    itens = []
    for manif in pagina_obj.object_list:
        sol_visao = obter_dados_solicitante_painel(manif, papel_principal)
        situacao_info = obter_situacao_manifestacao(orgao, manif)
        semaforo_info = calcular_semaforo_prazo(manif.prazo_final, referencia=hoje)
        encs = encs_por_manif.get(manif.id, [])
        nao_vista = manif.id not in vistas and (
            visao_ampla
            or any(e.para_unidade_id in unidades_usuario or e.para_pessoa_id == pessoa.id for e in encs)
        )
        itens.append(
            {
                "manifestacao": manif,
                "situacao": situacao_info["situacao"],
                "situacao_exibida": situacao_info["nome_exibido"],
                "tom_situacao": situacao_info["tom"],
                "semaforo": semaforo_info["semaforo"],
                "tom_semaforo": semaforo_info["tom"],
                "texto_prazo": semaforo_info["texto"],
                "nao_vista": nao_vista,
                "nome_solicitante": sol_visao["nome_exibido"],
                "encaminhamentos": encs,
            }
        )

    return {
        "total": paginador.count,
        "pagina": pagina_obj.number,
        "total_paginas": paginador.num_pages,
        "itens": itens,
    }


def registrar_ciencia(orgao: Orgao, manifestacao: Manifestacao, pessoa: Pessoa) -> CienciaManifestacao:
    """Registra primeira visualização da manifestação e dos encaminhamentos do responsável (RF-ATE-11)."""
    ciencia, _ = CienciaManifestacao.todos_orgaos.get_or_create(
        orgao=orgao,
        manifestacao=manifestacao,
        pessoa=pessoa,
    )
    unidades = _unidades_ativas_usuario(orgao, pessoa)
    agora = timezone.now()
    Encaminhamento.todos_orgaos.filter(
        orgao=orgao,
        manifestacao=manifestacao,
        visto_em__isnull=True,
    ).filter(Q(para_pessoa=pessoa) | Q(para_unidade_id__in=unidades)).update(
        visto_em=agora,
        visto_por=pessoa,
        situacao=SituacaoEncaminhamento.EM_TRATAMENTO,
    )
    return ciencia


def enviar_mensagem_interna(
    orgao: Orgao,
    manifestacao: Manifestacao,
    de_pessoa: Pessoa,
    texto: str,
    para_unidade: Unidade | None = None,
    para_pessoa: Pessoa | None = None,
) -> MensagemInterna:
    """Envia mensagem interna entre setores/pessoas (sempre oculta ao cidadão, RF-TRA-04)."""
    if manifestacao.orgao_id != orgao.id:
        raise ValidationError("Manifestação não pertence ao órgão.")
    texto_limpo = str(texto or "").strip()
    if not texto_limpo:
        raise ValidationError("Informe o texto da mensagem interna.")
    if para_unidade is not None and para_unidade.orgao_id != orgao.id:
        raise ValidationError("Unidade destinatária inválida neste órgão.")

    return MensagemInterna.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manifestacao,
        de_pessoa=de_pessoa,
        para_unidade=para_unidade,
        para_pessoa=para_pessoa,
        texto=texto_limpo,
    )


def marcar_mensagem_lida(orgao: Orgao, mensagem: MensagemInterna, pessoa: Pessoa) -> MensagemInterna:
    """Marca mensagem interna como lida registrando autor e horário (RF-TRA-04)."""
    if mensagem.orgao_id != orgao.id:
        raise ValidationError("Mensagem não pertence ao órgão.")
    if mensagem.lida_em is None:
        mensagem.lida_em = timezone.now()
        mensagem.lida_por = pessoa
        mensagem.save(update_fields=["lida_em", "lida_por"])
    return mensagem


def criar_modelo_resposta(
    orgao: Orgao,
    *,
    titulo: str,
    corpo: str,
    assunto: Assunto | None = None,
) -> ModeloResposta:
    """Cadastra modelo de resposta padronizado por órgão (RF-ATE-08)."""
    titulo_limpo = str(titulo or "").strip()
    corpo_limpo = str(corpo or "").strip()
    if not titulo_limpo or not corpo_limpo:
        raise ValidationError("Título e corpo do modelo de resposta são obrigatórios.")
    if assunto is not None and assunto.orgao_id != orgao.id:
        raise ValidationError("O assunto do modelo não pertence ao órgão.")
    return ModeloResposta.todos_orgaos.create(
        orgao=orgao,
        assunto=assunto,
        titulo=titulo_limpo,
        corpo=corpo_limpo,
    )


def renderizar_modelo_resposta(
    modelo: ModeloResposta,
    manifestacao: Manifestacao,
    nome_solicitante: str = "",
) -> str:
    """Substitui variáveis {nome}, {protocolo} e {prazo} (e variantes {{...}}) com dados reais (RF-ATE-08)."""
    nome = nome_solicitante.strip() or (
        manifestacao.solicitante.nome
        if manifestacao.solicitante_id and manifestacao.identificacao == "identificada"
        else "Cidadão(ã)"
    )
    prazo_fmt = manifestacao.prazo_final.strftime("%d/%m/%Y")
    substituicoes = {
        "{{protocolo}}": manifestacao.protocolo,
        "{protocolo}": manifestacao.protocolo,
        "{{nome}}": nome,
        "{nome}": nome,
        "{{prazo}}": prazo_fmt,
        "{prazo}": prazo_fmt,
    }
    texto = modelo.corpo
    for chave, valor in substituicoes.items():
        texto = texto.replace(chave, valor)
    return texto


def registrar_atendimento_interno(
    orgao: Orgao,
    usuario,
    *,
    canal: str,
    tipo: str,
    assunto: Assunto,
    identificacao: str,
    descricao: str,
    dados_solicitante: dict | None = None,
    **kwargs,
):
    """Registra atendimento de balcão (presencial) ou telefone feito por servidor autorizado (RF-ATE-07)."""
    if canal not in ("presencial", "telefone"):
        raise ValidationError("O atendimento interno deve ter canal 'presencial' ou 'telefone'.")
    _pessoa, papeis, _principal = resolver_contexto_ator(orgao, usuario, acao=None)
    if not any(pode_executar(p, "registrar_atendimento_interno") for p in papeis):
        raise PermissionDenied("Usuário não possui permissão para registro de atendimento interno.")

    return registrar_manifestacao(
        orgao=orgao,
        tipo=tipo,
        assunto=assunto,
        identificacao=identificacao,
        descricao=descricao,
        canal=canal,
        dados_solicitante=dados_solicitante,
        **kwargs,
    )


def obter_dados_solicitante_painel(manifestacao: Manifestacao, papel: Papel) -> dict:
    """Devolve representação segura do solicitante no painel conforme o papel e identificação."""
    if manifestacao.identificacao == "anonima" or manifestacao.solicitante_id is None:
        return {
            "oculto_por_padrao": False,
            "pode_revelar": False,
            "nome_exibido": "manifestante anônimo",
            "cpf": "",
            "cnpj": "",
            "email": "",
            "contatos": [],
        }

    pode_revelar = pode_executar(papel, "revelar_dado_pessoal")
    if not pode_revelar:
        nome = (
            "manifestante sigiloso"
            if manifestacao.identificacao == "sigilosa"
            else manifestacao.solicitante.nome
        )
        return {
            "oculto_por_padrao": True,
            "pode_revelar": False,
            "nome_exibido": nome,
            "cpf": "",
            "cnpj": "",
            "email": "",
            "contatos": [],
        }

    return {
        "oculto_por_padrao": True,
        "pode_revelar": True,
        "nome_exibido": "Dados pessoais ocultos por padrão (clique em revelar e informe o motivo)",
        "cpf": "",
        "cnpj": "",
        "email": "",
        "contatos": [],
    }


def revelar_dados_solicitante(
    orgao: Orgao,
    manifestacao: Manifestacao,
    usuario,
    motivo: str,
    ip: str | None = None,
) -> dict:
    """Revela nome, documentos e contatos do solicitante após registrar motivo auditável (RN-ATE-12)."""
    pessoa, papeis, _ = resolver_contexto_ator(orgao, usuario)
    if not any(pode_executar(p, "revelar_dado_pessoal") for p in papeis):
        raise PermissionDenied("Seu perfil não tem autorização para revelar dados pessoais.")

    motivo_limpo = str(motivo or "").strip()
    if not motivo_limpo:
        raise ValidationError("Informe o motivo antes de revelar os dados pessoais do solicitante.")
    if manifestacao.orgao_id != orgao.id:
        raise ValidationError("Manifestação não pertence ao órgão.")

    AcessoDadoPessoal.todos_orgaos.create(
        orgao=orgao,
        manifestacao=manifestacao,
        solicitante=manifestacao.solicitante,
        pessoa=pessoa,
        user=usuario,
        motivo=motivo_limpo,
        ip=ip,
    )

    if manifestacao.solicitante_id is None:
        return {"nome": "manifestante anônimo", "cpf": "", "cnpj": "", "email": "", "contatos": []}

    sol = manifestacao.solicitante
    cpf = decifrar_cpf(sol.cpf_cifrado) if sol.cpf_cifrado else ""
    contatos = list(sol.contatos.values("tipo", "valor"))
    return {
        "nome": sol.nome,
        "tipo_pessoa": sol.tipo_pessoa,
        "cpf": cpf,
        "cnpj": sol.cnpj,
        "email": sol.email,
        "contatos": contatos,
    }
