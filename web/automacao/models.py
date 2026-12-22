from django.db import models

from manifestacoes.models import Manifestacao
from nucleo.managers import OrgaoManager
from nucleo.models import Assunto, Orgao, Unidade


class GatilhoAutomacao(models.TextChoices):
    """Eventos do fluxo que disparam regras quando-se-então (RF-AUT-01)."""

    REGISTRO = "registro", "Registro da manifestação"
    REITERACAO = "reiteracao", "Reiteração pelo cidadão"
    MARCO_PRAZO = "marco_prazo", "Marco de prazo"
    PARECER = "parecer", "Recebimento de parecer"
    CONCLUSAO = "conclusao", "Conclusão do atendimento"


class AcaoAutomacao(models.TextChoices):
    """Ações permitidas às regras sem violar a lei (RN-AUT-02)."""

    ENCAMINHAR = "encaminhar", "Encaminhar para unidade"
    AVISAR = "avisar", "Registrar aviso interno"
    ESCALAR = "escalar", "Escalar para chefia da ouvidoria"
    ENVIAR_COMISSAO = "enviar_comissao", "Enviar à comissão de apuração"
    ENCERRAR_SEM_RETORNO = "encerrar_sem_retorno", "Encerrar sem retorno ao cidadão"


class RegraAutomacao(models.Model):
    """Regra declarativa quando-se-então configurada pelo órgão (RF-AUT-01, RN-AUT-02)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da regra de automação.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="regras_automacao",
        db_comment="Identificador do órgão dono desta regra.",
    )
    nome = models.CharField(
        max_length=150,
        db_comment="Nome legível da regra exibido na linha do tempo das execuções (RF-AUT-03).",
    )
    ativa = models.BooleanField(
        default=True,
        db_comment="Indica se a regra está ativa para execução automática.",
    )
    gatilho = models.CharField(
        max_length=25,
        choices=GatilhoAutomacao.choices,
        db_comment="Evento que dispara a avaliação da regra.",
    )
    condicao_tipo = models.CharField(
        max_length=30,
        blank=True,
        default="",
        db_comment="Condição opcional pelo tipo da manifestação.",
    )
    condicao_assunto = models.ForeignKey(
        Assunto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="regras_automacao",
        db_comment="Condição opcional pelo assunto da manifestação.",
    )
    condicao_canal = models.CharField(
        max_length=20,
        blank=True,
        default="",
        db_comment="Condição opcional pelo canal de entrada.",
    )
    condicao_identificacao = models.CharField(
        max_length=20,
        blank=True,
        default="",
        db_comment="Condição opcional pelo nível de identificação do manifestante.",
    )
    condicao_resultado_parecer = models.CharField(
        max_length=30,
        blank=True,
        default="",
        db_comment="Condição opcional pelo resultado do parecer técnico.",
    )
    acao = models.CharField(
        max_length=30,
        choices=AcaoAutomacao.choices,
        db_comment="Ação segura executada quando as condições da regra são atendidas.",
    )
    destino_unidade = models.ForeignKey(
        Unidade,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="regras_automacao_destino",
        db_comment="Unidade destinatária quando a ação for encaminhar.",
    )
    prazo_acao_dias = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        db_comment="Prazo em dias atribuído ao encaminhamento automático, quando aplicável.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação da regra de automação.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "regras_automacao"
        db_table_comment = "Regras declarativas quando-se-então do órgão sem violar travas legais."
        verbose_name = "Regra de automação"
        verbose_name_plural = "Regras de automação"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao", "gatilho", "ativa"], name="idx_regra_orgao_gatilho")]

    def __str__(self) -> str:
        return f"{self.nome} ({self.gatilho})"


class ExecucaoRegra(models.Model):
    """Registro auditável de cada execução de regra sobre uma manifestação (RF-AUT-03)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da execução da regra.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="execucoes_regras",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    regra = models.ForeignKey(
        RegraAutomacao,
        on_delete=models.CASCADE,
        related_name="execucoes",
        db_comment="Regra de automação aplicada.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="execucoes_regras",
        db_comment="Manifestação afetada pela regra automática.",
    )
    sucesso = models.BooleanField(
        default=True,
        db_comment="Indica se a ação automática foi executada com sucesso.",
    )
    detalhe = models.TextField(
        blank=True,
        default="",
        db_comment="Descrição resumida do resultado da execução automática.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora da execução automática.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "execucoes_regras"
        db_table_comment = "Histórico rastreável das execuções de regras de automação."
        verbose_name = "Execução de regra"
        verbose_name_plural = "Execuções de regras"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["manifestacao"], name="idx_exec_regra_manif")]

    def __str__(self) -> str:
        return f"{self.regra.nome} · {self.manifestacao.protocolo}"


class ReiteracaoManifestacao(models.Model):
    """Cobrança formal registrada pelo cidadão sobre uma manifestação aberta (RF-REI-01, RN-REI-02)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da reiteração.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="reiteracoes_manifestacao",
        db_comment="Identificador do órgão dono da manifestação reiterada.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="reiteracoes",
        db_comment="Manifestação reiterada pelo cidadão.",
    )
    canal = models.CharField(
        max_length=20,
        default="web",
        db_comment="Canal utilizado pelo cidadão para reiterar (web, whatsapp etc.).",
    )
    observacao = models.TextField(
        blank=True,
        default="",
        db_comment="Texto opcional de cobrança informado pelo cidadão.",
    )
    escalou_chefia = models.BooleanField(
        default=False,
        db_comment="Indica se esta reiteração atingiu o limite e escalou para a chefia da ouvidoria.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora em que a reiteração foi registrada.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "reiteracoes_manifestacao"
        db_table_comment = "Reiterações de manifestações e escalonamento automático à chefia."
        verbose_name = "Reiteração de manifestação"
        verbose_name_plural = "Reiterações de manifestação"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao", "manifestacao"], name="idx_reit_orgao_manif")]

    def __str__(self) -> str:
        return f"Reiteração {self.manifestacao.protocolo}"
