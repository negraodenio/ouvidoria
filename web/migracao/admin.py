from django.contrib import admin

from migracao.models import LinhaImportacaoRecusada, LoteImportacao, ProtocoloDevolucaoExclusao


class _AdminTodosOrgaosMixin:
    def get_queryset(self, request):
        return self.model.todos_orgaos.get_queryset()


@admin.register(LoteImportacao)
class LoteImportacaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("arquivo_nome", "orgao", "total_linhas", "importadas", "recusadas", "criado_em")
    list_filter = ("orgao",)
    search_fields = ("arquivo_nome",)


@admin.register(LinhaImportacaoRecusada)
class LinhaImportacaoRecusadaAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("lote", "orgao", "numero_linha", "motivo")
    list_filter = ("orgao",)
    readonly_fields = ("orgao", "lote", "numero_linha", "conteudo_resumido", "motivo")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(ProtocoloDevolucaoExclusao)
class ProtocoloDevolucaoExclusaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = (
        "id",
        "orgao",
        "exportacao_confirmada_em",
        "exclusao_executada_em",
        "total_manifestacoes_excluidas",
        "total_solicitantes_excluidos",
    )
    list_filter = ("orgao",)
    readonly_fields = (
        "orgao",
        "executado_por",
        "exportacao_sha256",
        "exportacao_confirmada_em",
        "exclusao_executada_em",
        "total_manifestacoes_excluidas",
        "total_solicitantes_excluidos",
        "termo_texto",
    )
