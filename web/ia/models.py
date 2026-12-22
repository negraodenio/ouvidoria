from django.db import models

from manifestacoes.models import Manifestacao
from nucleo.managers import OrgaoManager
from nucleo.models import Assunto, Orgao, Pessoa, Unidade


class TipoIaSugestao(models.TextChoices):
    """Categorias de apoio da IA revisadas por servidor (RN-IA-01)."""

    CLASSIFICACAO = "classificacao", "Classificação sugerida"
    RESUMO = "resumo", "Resumo (até 3 linhas)"
    RESPOSTA = "resposta", "Sugestão de resposta"
    DESTINO = "destino", "Sugestão de destino"
    TRANSCRICAO = "transcricao", "Transcrição de áudio"


class DecisaoIaSugestao(models.TextChoices):
    """Resultado obrigatório da revisão humana sobre a sugestão (RN-IA-01)."""

    PENDENTE = "pendente", "Pendente de revisão"
    ACEITA = "aceita", "Aceita"
    EDITADA = "editada", "Editada"
    REJEITADA = "rejeitada", "Rejeitada"


class IaSugestao(models.Model):
    """Sugestão produzida pela IA com auditoria de mascaramento e revisão humana."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da sugestão de IA.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="ia_sugestoes",
        db_comment="Identificador do órgão dono desta sugestão.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="ia_sugestoes",
        db_comment="Manifestação vinculada à sugestão gerada.",
    )
    tipo_sugestao = models.CharField(
        max_length=20,
        choices=TipoIaSugestao.choices,
        db_comment="Função executada pela IA (classificação, resumo, resposta, destino ou transcrição).",
    )
    conteudo_sugerido = models.TextField(
        db_comment="Texto ou justificativa sugerida pela IA para revisão humana.",
    )
    texto_enviado_mascarado = models.TextField(
        blank=True,
        default="",
        db_comment="Cópia auditável do texto enviado ao modelo já sem dados pessoais (RNF-IA-03).",
    )
    assunto_sugerido = models.ForeignKey(
        Assunto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ia_sugestoes",
        db_comment="Assunto sugerido pela IA na triagem, quando aplicável.",
    )
    unidade_sugerida = models.ForeignKey(
        Unidade,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ia_sugestoes",
        db_comment="Unidade sugerida pela IA na triagem ou após fora de atribuição.",
    )
    urgencia_sugerida = models.CharField(
        max_length=15,
        blank=True,
        default="",
        db_comment="Nível de urgência sugerido (baixa, media ou alta).",
    )
    decisao = models.CharField(
        max_length=15,
        choices=DecisaoIaSugestao.choices,
        default=DecisaoIaSugestao.PENDENTE,
        db_comment="Decisão humana sobre a sugestão (pendente, aceita, editada ou rejeitada).",
    )
    texto_final = models.TextField(
        blank=True,
        default="",
        db_comment="Texto final efetivamente adotado após revisão humana.",
    )
    revisado_por = models.ForeignKey(
        Pessoa,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ia_sugestoes_revisadas",
        db_comment="Servidor responsável por aceitar, editar ou rejeitar a sugestão.",
    )
    revisado_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora da revisão humana da sugestão.",
    )
    provedor = models.CharField(
        max_length=40,
        default="local",
        db_comment="Identificador do provedor ou motor de IA utilizado.",
    )
    tempo_ms = models.PositiveIntegerField(
        default=0,
        db_comment="Latência em milissegundos para geração da sugestão.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação da sugestão de IA.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "ia_sugestoes"
        db_table_comment = "Sugestões de IA auditáveis e obrigatoriamente revisadas por servidor."
        verbose_name = "Sugestão de IA"
        verbose_name_plural = "Sugestões de IA"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "decisao"], name="idx_ia_sug_orgao_decisao"),
            models.Index(fields=["manifestacao"], name="idx_ia_sug_manifestacao"),
        ]

    def __str__(self) -> str:
        return f"{self.manifestacao.protocolo} · {self.tipo_sugestao} ({self.decisao})"
