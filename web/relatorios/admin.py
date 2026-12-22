from django.contrib import admin

from relatorios.models import PainelSalvo


@admin.register(PainelSalvo)
class PainelSalvoAdmin(admin.ModelAdmin):
    list_display = (
        "nome",
        "orgao",
        "fluxo",
        "tipo",
        "canal",
        "periodo_dias",
        "compartilhado",
        "atualizado_em",
    )
    list_filter = ("orgao", "fluxo", "tipo", "compartilhado")
    search_fields = ("nome", "bairro_filtro")

    def get_queryset(self, request):
        return PainelSalvo.todos_orgaos.get_queryset()
