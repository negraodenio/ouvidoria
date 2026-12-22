from django.contrib import admin

from nucleo.models import (
    UF,
    Assunto,
    Auditoria,
    Bairro,
    BloqueioLogin,
    CampoFormulario,
    CampoFormularioOpcao,
    DispositivoTotp,
    Endereco,
    Feriado,
    Lotacao,
    Municipio,
    Orgao,
    OrgaoConfiguracao,
    Pessoa,
    Regiao,
    StatusExibicao,
    Unidade,
)


class _AdminTodosOrgaosMixin:
    """Garante que o Django Admin utilize todos_orgaos sem depender do ContextVar web."""

    def get_queryset(self, request):
        return self.model.todos_orgaos.get_queryset()


@admin.register(UF)
class UFAdmin(admin.ModelAdmin):
    list_display = ("sigla", "nome")
    search_fields = ("sigla", "nome")


@admin.register(Municipio)
class MunicipioAdmin(admin.ModelAdmin):
    list_display = ("codigo_ibge", "nome", "uf")
    list_filter = ("uf",)
    search_fields = ("codigo_ibge", "nome")


@admin.register(Bairro)
class BairroAdmin(admin.ModelAdmin):
    list_display = ("nome", "municipio")
    search_fields = ("nome", "municipio__nome")


@admin.register(Endereco)
class EnderecoAdmin(admin.ModelAdmin):
    list_display = ("cep", "logradouro", "bairro", "lat", "lng")
    search_fields = ("cep", "logradouro", "bairro__nome")


@admin.register(Orgao)
class OrgaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("nome", "tipo", "slug", "cnpj", "municipio", "ativo")
    list_filter = ("tipo", "ativo")
    search_fields = ("nome", "slug", "cnpj")


@admin.register(Regiao)
class RegiaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("nome", "orgao")
    list_filter = ("orgao",)
    search_fields = ("nome",)


@admin.register(OrgaoConfiguracao)
class OrgaoConfiguracaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = (
        "orgao",
        "prazo_ouvidoria_dias",
        "prazo_lai_dias",
        "prazo_setor_dias",
        "contagem_dias",
        "tempo_inatividade_minutos",
    )
    list_filter = ("contagem_dias", "whatsapp_avisos_ativos")


@admin.register(StatusExibicao)
class StatusExibicaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("orgao", "estado_interno", "nome_exibido", "cor")
    list_filter = ("orgao", "estado_interno")


@admin.register(Unidade)
class UnidadeAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("nome", "sigla", "orgao", "tipo", "unidade_pai", "ativo")
    list_filter = ("orgao", "tipo", "ativo")
    search_fields = ("nome", "sigla", "email")


@admin.register(Assunto)
class AssuntoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("nome", "orgao", "unidade_padrao", "prazo_dias", "ativo")
    list_filter = ("orgao", "ativo")
    search_fields = ("nome",)


@admin.register(CampoFormulario)
class CampoFormularioAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("rotulo", "chave", "orgao", "tipo", "obrigatorio", "campo_legal_fixo", "ativo")
    list_filter = ("orgao", "tipo", "campo_legal_fixo", "ativo")
    search_fields = ("rotulo", "chave")


@admin.register(CampoFormularioOpcao)
class CampoFormularioOpcaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("rotulo", "valor", "campo", "orgao", "ordem")
    list_filter = ("orgao",)


@admin.register(Feriado)
class FeriadoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("data", "descricao", "orgao")
    list_filter = ("orgao",)
    search_fields = ("descricao",)


@admin.register(Pessoa)
class PessoaAdmin(admin.ModelAdmin):
    list_display = ("nome", "email", "telefone", "user")
    search_fields = ("nome", "email")


@admin.register(Lotacao)
class LotacaoAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("pessoa", "unidade", "orgao", "papel", "inicio", "fim")
    list_filter = ("orgao", "papel")
    search_fields = ("pessoa__nome", "pessoa__email", "unidade__nome")


@admin.register(BloqueioLogin)
class BloqueioLoginAdmin(admin.ModelAdmin):
    list_display = ("identificador", "falhas_consecutivas", "ultima_falha_em", "bloqueado_ate")
    search_fields = ("identificador",)


@admin.register(DispositivoTotp)
class DispositivoTotpAdmin(admin.ModelAdmin):
    list_display = ("user", "confirmado", "confirmado_em", "criado_em")
    list_filter = ("confirmado",)


@admin.register(Auditoria)
class AuditoriaAdmin(_AdminTodosOrgaosMixin, admin.ModelAdmin):
    list_display = ("criado_em", "orgao", "acao", "entidade", "entidade_id", "user", "ip")
    list_filter = ("orgao", "acao", "entidade")
    search_fields = ("entidade", "entidade_id", "ip")
    readonly_fields = (
        "orgao",
        "user",
        "acao",
        "entidade",
        "entidade_id",
        "antes",
        "depois",
        "ip",
        "criado_em",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
