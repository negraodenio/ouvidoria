from django.contrib import admin

from automacao.models import ExecucaoRegra, RegraAutomacao, ReiteracaoManifestacao


@admin.register(RegraAutomacao)
class RegraAutomacaoAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "nome", "gatilho", "acao", "ativa", "criado_em")
    list_filter = ("orgao", "gatilho", "acao", "ativa")


@admin.register(ExecucaoRegra)
class ExecucaoRegraAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "regra", "manifestacao", "sucesso", "criado_em")


@admin.register(ReiteracaoManifestacao)
class ReiteracaoManifestacaoAdmin(admin.ModelAdmin):
    list_display = ("id", "orgao", "manifestacao", "canal", "escalou_chefia", "criado_em")
