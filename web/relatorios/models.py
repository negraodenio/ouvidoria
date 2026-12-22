from django.db import models

from nucleo.managers import OrgaoManager
from nucleo.models import Assunto, Orgao, Pessoa, Unidade


class PainelSalvo(models.Model):
    """Recorte de filtros gerenciais salvo por órgão em 3FN sem uso de JSON (RF-REL-01)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do painel salvo de indicadores.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="paineis_salvos",
        db_comment="Identificador do órgão dono do painel salvo.",
    )
    nome = models.CharField(
        max_length=120,
        db_comment="Título descritivo do recorte de indicadores salvo pelo órgão.",
    )
    criado_por = models.ForeignKey(
        Pessoa,
        on_delete=models.PROTECT,
        related_name="paineis_salvos",
        db_comment="Pessoa da equipe que criou o recorte de filtros.",
    )
    fluxo = models.CharField(
        max_length=15,
        blank=True,
        default="",
        db_comment="Filtro opcional de regime legal (ouvidoria, lai ou vazio para todos).",
    )
    tipo = models.CharField(
        max_length=25,
        blank=True,
        default="",
        db_comment="Filtro opcional de tipo legal de manifestação.",
    )
    assunto = models.ForeignKey(
        Assunto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paineis_salvos",
        db_comment="Assunto específico filtrado neste painel, quando selecionado.",
    )
    unidade = models.ForeignKey(
        Unidade,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paineis_salvos",
        db_comment="Unidade ou secretaria específica filtrada neste painel.",
    )
    canal = models.CharField(
        max_length=20,
        blank=True,
        default="",
        db_comment="Filtro opcional de canal de entrada das manifestações.",
    )
    bairro_filtro = models.CharField(
        max_length=120,
        blank=True,
        default="",
        db_comment="Nome padronizado do bairro filtrado neste painel, quando aplicável.",
    )
    periodo_dias = models.PositiveSmallIntegerField(
        default=180,
        db_comment="Janela relativa padrão em dias utilizada quando datas fixas estão vazias.",
    )
    data_inicio = models.DateField(
        null=True,
        blank=True,
        db_comment="Data inicial fixa opcional do recorte analítico.",
    )
    data_fim = models.DateField(
        null=True,
        blank=True,
        db_comment="Data final fixa opcional do recorte analítico.",
    )
    compartilhado = models.BooleanField(
        default=True,
        db_comment="Indica se o recorte salvo fica visível aos demais gestores do órgão.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do painel salvo.",
    )
    atualizado_em = models.DateTimeField(
        auto_now=True,
        db_comment="Data e hora da última atualização dos filtros salvos.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "paineis_salvos"
        db_table_comment = "Filtros de indicadores gerenciais salvos e parametrizados por órgão."
        verbose_name = "Painel salvo"
        verbose_name_plural = "Painéis salvos"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao"], name="idx_paineis_salvos_orgao")]
        constraints = [
            models.UniqueConstraint(
                fields=["orgao", "nome"],
                name="uq_paineis_salvos_orgao_nome",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.nome} ({self.orgao.slug})"
