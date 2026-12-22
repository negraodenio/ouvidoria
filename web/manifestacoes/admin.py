from django.contrib import admin

from manifestacoes.models import (
    AcessoDadoPessoal,
    AcessoEncaminhamento,
    AlertaPrazo,
    Anexo,
    CienciaManifestacao,
    Encaminhamento,
    JobAgendado,
    LimiteRequisicaoIp,
    Manifestacao,
    MensagemInterna,
    ModeloResposta,
    RecursoLai,
    Resposta,
    SequenciaProtocolo,
    Solicitante,
    SolicitanteContato,
    TermoLgpdVersao,
    Tramite,
    UploadAssinado,
    ValorCampoFormulario,
    VersaoPseudonimizada,
    VinculoManifestacao,
)


class _AdminTodosOrgaosMixin:
    """Garante que o Django Admin utilize todos_orgaos sem depender do ContextVar web."""

    def get_queryset(self, request):
        return self.model.todos_orgaos.get_queryset()


@admin.register(TermoLgpdVersao)
class TermoLgpdVersaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("orgao", "versao", "ativo", "publicado_em")
    list_filter = ("orgao", "ativo")
    search_fields = ("versao", "texto")


@admin.register(Solicitante)
class SolicitanteAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("nome", "tipo_pessoa", "orgao", "email", "origem", "criado_em")
    list_filter = ("orgao", "tipo_pessoa", "origem")
    search_fields = ("nome", "email", "cnpj")


@admin.register(SolicitanteContato)
class SolicitanteContatoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("solicitante", "tipo", "valor", "orgao")
    list_filter = ("orgao", "tipo")
    search_fields = ("valor", "solicitante__nome")


@admin.register(SequenciaProtocolo)
class SequenciaProtocoloAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("orgao", "ano", "ultimo_numero")
    list_filter = ("orgao", "ano")


@admin.register(Manifestacao)
class ManifestacaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = (
        "protocolo",
        "orgao",
        "fluxo",
        "tipo",
        "identificacao",
        "status",
        "prazo_final",
        "criado_em",
    )
    list_filter = ("orgao", "fluxo", "tipo", "identificacao", "status")
    search_fields = ("protocolo", "descricao")
    readonly_fields = ("protocolo", "codigo_acesso_hash", "criado_em")


@admin.register(ValorCampoFormulario)
class ValorCampoFormularioAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("manifestacao", "campo", "orgao", "valor_texto", "valor_data", "opcao")
    list_filter = ("orgao", "campo")


@admin.register(Tramite)
class TramiteAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = (
        "criado_em",
        "orgao",
        "manifestacao",
        "evento",
        "encaminhamento",
        "visivel_cidadao",
        "autor_pessoa",
    )
    list_filter = ("orgao", "evento", "visivel_cidadao")
    search_fields = ("manifestacao__protocolo", "texto")
    readonly_fields = (
        "orgao",
        "manifestacao",
        "evento",
        "encaminhamento",
        "autor_pessoa",
        "texto",
        "visivel_cidadao",
        "criado_em",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Anexo)
class AnexoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("nome_original", "manifestacao", "orgao", "mime_detectado", "tamanho_bytes", "origem")
    list_filter = ("orgao", "origem", "mime_detectado")
    search_fields = ("nome_original", "manifestacao__protocolo")


@admin.register(UploadAssinado)
class UploadAssinadoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("nome_original", "orgao", "mime_esperado", "expira_em", "usado_em")
    list_filter = ("orgao", "mime_esperado")


@admin.register(LimiteRequisicaoIp)
class LimiteRequisicaoIpAdmin(admin.ModelAdmin):
    list_display = ("ip", "escopo", "criado_em")
    list_filter = ("escopo",)
    search_fields = ("ip",)


@admin.register(Encaminhamento)
class EncaminhamentoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("id", "orgao", "manifestacao", "para_unidade", "para_pessoa", "situacao", "prazo_final")
    list_filter = ("orgao", "situacao", "automatico")
    search_fields = ("manifestacao__protocolo", "despacho")


@admin.register(AcessoEncaminhamento)
class AcessoEncaminhamentoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("id", "orgao", "encaminhamento", "expira_em", "usado_em")
    list_filter = ("orgao",)


@admin.register(Resposta)
class RespostaAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("id", "orgao", "manifestacao", "tipo", "meio", "autor_pessoa", "enviada_em")
    list_filter = ("orgao", "tipo", "meio")
    search_fields = ("manifestacao__protocolo", "texto")


@admin.register(ModeloResposta)
class ModeloRespostaAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("titulo", "orgao", "assunto", "ativo", "criado_em")
    list_filter = ("orgao", "ativo")
    search_fields = ("titulo", "corpo")


@admin.register(MensagemInterna)
class MensagemInternaAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("id", "orgao", "manifestacao", "de_pessoa", "para_unidade", "lida_em", "criado_em")
    list_filter = ("orgao",)
    search_fields = ("manifestacao__protocolo", "texto")


@admin.register(VinculoManifestacao)
class VinculoManifestacaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("id", "orgao", "origem", "destino", "tipo", "origem_vinculo", "criado_em")
    list_filter = ("orgao", "tipo", "origem_vinculo")


@admin.register(CienciaManifestacao)
class CienciaManifestacaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("orgao", "manifestacao", "pessoa", "visto_em")
    list_filter = ("orgao",)


@admin.register(AcessoDadoPessoal)
class AcessoDadoPessoalAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("criado_em", "orgao", "manifestacao", "user", "motivo", "ip")
    list_filter = ("orgao",)
    search_fields = ("manifestacao__protocolo", "motivo", "user__username")
    readonly_fields = ("orgao", "manifestacao", "solicitante", "pessoa", "user", "motivo", "ip", "criado_em")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(VersaoPseudonimizada)
class VersaoPseudonimizadaAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("orgao", "manifestacao", "autor_pessoa", "atualizado_em")
    list_filter = ("orgao",)


@admin.register(RecursoLai)
class RecursoLaiAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("id", "orgao", "manifestacao", "instancia", "situacao", "prazo_decisao", "decidido_em")
    list_filter = ("orgao", "instancia", "situacao")
    search_fields = ("manifestacao__protocolo", "justificativa")


@admin.register(AlertaPrazo)
class AlertaPrazoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("data_referencia", "orgao", "manifestacao", "nivel", "destinatario_tipo", "unidade")
    list_filter = ("orgao", "nivel", "destinatario_tipo", "data_referencia")


@admin.register(JobAgendado)
class JobAgendadoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("tipo", "referencia", "orgao", "status", "tentativas", "executado_em")
    list_filter = ("tipo", "status")
