from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F
from django.utils import timezone

from denuncias.models import (
    AnexoApuracao,
    ApuracaoDenuncia,
    CategoriaDenuncia,
    ComissaoApuracao,
    CriticidadeDenuncia,
    DecisaoApuracao,
    MembroComissao,
    PapelComissao,
    SituacaoApuracao,
)
from manifestacoes.models import Anexo, Manifestacao, ModeloResposta, VersaoPseudonimizada
from nucleo.models import AcaoAuditoria, Assunto, Auditoria, Orgao, Pessoa, TipoUnidade, Unidade
from nucleo.permissoes import Papel, papeis_ativos_usuario_no_orgao


def _eh_ouvidoria(orgao: Orgao, usuario) -> bool:
    papeis = papeis_ativos_usuario_no_orgao(usuario, orgao.id)
    return bool(papeis & {Papel.OUVIDOR, Papel.ADMIN_ORGAO})


def _eh_membro_comissao(orgao: Orgao, comissao: ComissaoApuracao, pessoa: Pessoa | None) -> bool:
    if pessoa is None:
        return False
    return MembroComissao.todos_orgaos.filter(
        orgao=orgao, comissao=comissao, pessoa=pessoa, ativo=True
    ).exists()


def criar_comissao(orgao: Orgao, nome: str, descricao: str = "") -> ComissaoApuracao:
    """Cria comissão formal de apuração no órgão."""
    nome_limpo = str(nome or "").strip()
    if not nome_limpo:
        raise ValidationError("Nome da comissão é obrigatório.")
    return ComissaoApuracao.todos_orgaos.create(
        orgao=orgao,
        nome=nome_limpo,
        descricao=str(descricao or "").strip(),
    )


def adicionar_membro_comissao(
    orgao: Orgao,
    comissao: ComissaoApuracao,
    pessoa: Pessoa,
    papel_comissao: str = PapelComissao.MEMBRO,
) -> MembroComissao:
    """Adiciona ou reativa membro em uma comissão de apuração."""
    if comissao.orgao_id != orgao.id:
        raise ValidationError("Comissão não pertence ao órgão informado.")
    membro, _ = MembroComissao.todos_orgaos.update_or_create(
        comissao=comissao,
        pessoa=pessoa,
        defaults={"orgao": orgao, "papel_comissao": papel_comissao, "ativo": True},
    )
    return membro


def atribuir_denuncia_comissao(
    orgao: Orgao,
    manifestacao: Manifestacao,
    comissao: ComissaoApuracao,
    categoria: str = CategoriaDenuncia.OUTROS,
    criticidade: str = CriticidadeDenuncia.MEDIA,
    responsavel: Pessoa | None = None,
) -> ApuracaoDenuncia:
    """Atribui denúncia formal a uma comissão de apuração."""
    if manifestacao.orgao_id != orgao.id or comissao.orgao_id != orgao.id:
        raise ValidationError("Manifestação e comissão devem pertencer ao mesmo órgão.")
    if categoria not in CategoriaDenuncia.values:
        raise ValidationError("Categoria de denúncia inválida.")
    if criticidade not in CriticidadeDenuncia.values:
        raise ValidationError("Criticidade inválida.")

    apuracao, _ = ApuracaoDenuncia.todos_orgaos.update_or_create(
        manifestacao=manifestacao,
        defaults={
            "orgao": orgao,
            "comissao": comissao,
            "categoria": categoria,
            "criticidade": criticidade,
            "situacao": SituacaoApuracao.EM_APURACAO,
        },
    )
    return apuracao


def abrir_apuracao_para_ator(
    orgao: Orgao,
    apuracao: ApuracaoDenuncia,
    usuario,
    pessoa: Pessoa | None,
) -> ApuracaoDenuncia:
    """Garante sigilo da apuração: só ouvidoria ou membro da comissão atribuída acessam (RN-DEN-01)."""
    if apuracao.orgao_id != orgao.id:
        raise PermissionDenied("Apuração não pertence ao órgão atual.")
    if _eh_ouvidoria(orgao, usuario) or _eh_membro_comissao(orgao, apuracao.comissao, pessoa):
        return apuracao

    Auditoria.todos_orgaos.create(
        orgao=orgao,
        user=usuario if getattr(usuario, "is_authenticated", False) else None,
        acao=AcaoAuditoria.ACESSO_NEGADO,
        entidade="apuracao_denuncia",
        entidade_id=str(apuracao.id),
    )
    raise PermissionDenied("Acesso restrito aos membros da comissão atribuída e à ouvidoria.")


def pseudonimizar_denuncia(
    orgao: Orgao,
    manifestacao: Manifestacao,
    texto_editado: str,
    autor_pessoa: Pessoa,
    ocultar_anexos: bool = True,
) -> VersaoPseudonimizada:
    """Registra versão pseudonimizada do relato e define ocultação de anexos originais (RN-DEN-02)."""
    if manifestacao.orgao_id != orgao.id:
        raise ValidationError("Manifestação não pertence ao órgão.")
    texto_limpo = str(texto_editado or "").strip()
    if not texto_limpo:
        raise ValidationError("O texto pseudonimizado não pode ser vazio.")

    with transaction.atomic():
        versao, _ = VersaoPseudonimizada.todos_orgaos.update_or_create(
            manifestacao=manifestacao,
            defaults={
                "orgao": orgao,
                "texto_editado": texto_limpo,
                "autor_pessoa": autor_pessoa,
            },
        )
        ApuracaoDenuncia.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao).update(
            ocultar_anexos=bool(ocultar_anexos)
        )
    return versao


def obter_visao_relato_para_ator(
    orgao: Orgao,
    manifestacao: Manifestacao,
    usuario,
    pessoa: Pessoa | None,
) -> dict:
    """Retorna relato original à ouvidoria e apenas versão pseudonimizada às áreas (RN-DEN-02)."""
    eh_ouv = _eh_ouvidoria(orgao, usuario)
    versao = VersaoPseudonimizada.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao).first()
    apuracao = ApuracaoDenuncia.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao).first()

    if eh_ouv:
        anexos = list(Anexo.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao).order_by("id"))
        return {"texto": manifestacao.descricao, "pseudonimizada": False, "anexos_visiveis": anexos}

    texto_visivel = versao.texto_editado if versao is not None else manifestacao.descricao
    ocultar = True if (versao is not None and (apuracao is None or apuracao.ocultar_anexos)) else False
    anexos = (
        []
        if ocultar
        else list(Anexo.todos_orgaos.filter(orgao=orgao, manifestacao=manifestacao).order_by("id"))
    )
    return {"texto": texto_visivel, "pseudonimizada": versao is not None, "anexos_visiveis": anexos}


def devolver_apuracao_esclarecimentos(
    orgao: Orgao,
    apuracao: ApuracaoDenuncia,
    autor: Pessoa,
    motivo: str,
) -> ApuracaoDenuncia:
    """Devolve denúncia para esclarecimentos complementares (RF-DEN-03)."""
    if apuracao.orgao_id != orgao.id:
        raise ValidationError("Apuração não pertence ao órgão.")
    motivo_limpo = str(motivo or "").strip()
    if not motivo_limpo:
        raise ValidationError("Informe o motivo da devolução para esclarecimentos.")
    apuracao.situacao = SituacaoApuracao.AGUARDANDO_ESCLARECIMENTOS
    apuracao.devolvida_motivo = motivo_limpo
    apuracao.save(update_fields=["situacao", "devolvida_motivo"])
    return apuracao


def adicionar_anexo_apuracao(
    orgao: Orgao,
    apuracao: ApuracaoDenuncia,
    autor: Pessoa,
    nome_original: str,
    storage_path: str,
    mime_detectado: str,
    tamanho_bytes: int,
) -> AnexoApuracao:
    """Registra anexo próprio da comissão de apuração (RF-DEN-03)."""
    if apuracao.orgao_id != orgao.id:
        raise ValidationError("Apuração não pertence ao órgão.")
    return AnexoApuracao.todos_orgaos.create(
        orgao=orgao,
        apuracao=apuracao,
        autor=autor,
        nome_original=nome_original,
        storage_path=storage_path,
        mime_detectado=mime_detectado,
        tamanho_bytes=tamanho_bytes,
    )


def concluir_apuracao(
    orgao: Orgao,
    apuracao: ApuracaoDenuncia,
    autor: Pessoa,
    parecer_final: str,
    decisao_final: str,
) -> ApuracaoDenuncia:
    """Registra parecer e decisão final parametrizável da apuração (RF-DEN-03)."""
    if apuracao.orgao_id != orgao.id:
        raise ValidationError("Apuração não pertence ao órgão.")
    if decisao_final not in DecisaoApuracao.values:
        raise ValidationError("Decisão final inválida.")
    parecer_limpo = str(parecer_final or "").strip()
    if not parecer_limpo:
        raise ValidationError("O parecer final é obrigatório.")

    apuracao.parecer_final = parecer_limpo
    apuracao.decisao_final = decisao_final
    apuracao.situacao = SituacaoApuracao.CONCLUIDA
    apuracao.concluida_em = timezone.now()
    apuracao.save(update_fields=["parecer_final", "decisao_final", "situacao", "concluida_em"])
    return apuracao


def ativar_canal_assedio(orgao: Orgao, responsavel: Pessoa | None = None) -> dict:
    """Ativa modelo pronto de canal de denúncias de assédio e discriminação (RF-DEN-04)."""
    unidade_int, _ = Unidade.todos_orgaos.get_or_create(
        orgao=orgao,
        sigla="INT",
        defaults={
            "nome": "Comissão de Integridade e Ética",
            "tipo": TipoUnidade.INTERNA,
        },
    )
    comissao, _ = ComissaoApuracao.todos_orgaos.get_or_create(
        orgao=orgao,
        nome="Comissão Permanente de Prevenção ao Assédio e Discriminação",
        defaults={
            "descricao": "Apuração sigilosa conforme Lei 13.608/2018 e protocolo de proteção ao denunciante.",
            "ativa": True,
        },
    )
    if responsavel is not None:
        adicionar_membro_comissao(orgao, comissao, responsavel, papel_comissao=PapelComissao.PRESIDENTE)

    categorias = [
        "Assédio Moral no Trabalho",
        "Assédio Sexual",
        "Discriminação e Preconceito",
        "Retaliação a Denunciante",
    ]
    criadas = 0
    for nome_cat in categorias:
        _, criada = Assunto.todos_orgaos.get_or_create(
            orgao=orgao,
            nome=nome_cat,
            defaults={"unidade_padrao": unidade_int, "ativo": True},
        )
        if criada:
            criadas += 1

    ModeloResposta.todos_orgaos.get_or_create(
        orgao=orgao,
        titulo="Proteção ao Denunciante (Canal de Assédio)",
        defaults={
            "corpo": (
                "Sua denúncia ({protocolo}) foi recebida sob sigilo absoluto e encaminhada "
                "exclusivamente à Comissão de Integridade. É vedada qualquer retaliação."
            ),
            "ativo": True,
        },
    )
    return {"comissao": comissao, "categorias_criadas": criadas}


def calcular_indicadores_integridade(orgao: Orgao) -> dict:
    """Calcula indicadores de integridade diretamente do banco (RF-REL-05)."""
    qs = ApuracaoDenuncia.todos_orgaos.filter(orgao=orgao)
    total = qs.count()
    procedentes = qs.filter(
        decisao_final__in=[DecisaoApuracao.PROCEDENTE, DecisaoApuracao.PARCIALMENTE_PROCEDENTE]
    ).count()
    improcedentes = qs.filter(decisao_final=DecisaoApuracao.IMPROCEDENTE).count()
    em_apuracao = qs.exclude(situacao=SituacaoApuracao.CONCLUIDA).count()

    por_categoria = {cat: 0 for cat in CategoriaDenuncia.values}
    for row in qs.values("categoria").annotate(qtd=Count("id")):
        por_categoria[row["categoria"]] = row["qtd"]

    media_dur = (
        qs.filter(concluida_em__isnull=False)
        .annotate(dur=ExpressionWrapper(F("concluida_em") - F("iniciada_em"), output_field=DurationField()))
        .aggregate(media=Avg("dur"))["media"]
    )
    tempo_medio_horas = round(media_dur.total_seconds() / 3600.0, 2) if media_dur else 0.0

    return {
        "total": total,
        "procedentes": procedentes,
        "improcedentes": improcedentes,
        "em_apuracao": em_apuracao,
        "por_categoria": por_categoria,
        "tempo_medio_horas": tempo_medio_horas,
    }
