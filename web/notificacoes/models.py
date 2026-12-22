from django.db import models
from django.db.models import Q
from django.utils import timezone

from manifestacoes.models import Manifestacao
from nucleo.managers import OrgaoManager
from nucleo.models import Orgao


class CanalNotificacao(models.TextChoices):
    """Canais suportados pela fila transacional de avisos ao cidadão."""

    EMAIL = "email", "E-mail"
    SMS = "sms", "SMS"


class EventoNotificacao(models.TextChoices):
    """Eventos visíveis ao cidadão que geram notificação parametrizada por órgão."""

    REGISTRO = "registro", "Registro de manifestação"
    ANDAMENTO = "andamento", "Andamento / encaminhamento"
    PEDIDO_COMPLEMENTACAO = "pedido_complementacao", "Pedido de complementação"
    PRORROGACAO = "prorrogacao", "Prorrogação de prazo"
    RESPOSTA_INTERMEDIARIA = "resposta_intermediaria", "Resposta intermediária"
    RESPOSTA_CONCLUSIVA = "resposta_conclusiva", "Resposta conclusiva"
    RECURSO = "recurso", "Recurso LAI interposto"
    DECISAO_RECURSO = "decisao_recurso", "Decisão de recurso LAI"


class StatusNotificacao(models.TextChoices):
    """Ciclo de entrega de uma notificação na fila transacional."""

    PENDENTE = "pendente", "Pendente"
    ENVIADA = "enviada", "Enviada"
    FALHA = "falha", "Falha (aguardando retentativa)"
    ESGOTADA = "esgotada", "Esgotada (retentativas encerradas)"


class TemplateNotificacao(models.Model):
    """Modelo de mensagem configurável por órgão, evento e canal de envio."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do modelo de notificação do órgão.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="templates_notificacao",
        db_comment="Identificador do órgão dono deste modelo de notificação.",
    )
    evento = models.CharField(
        max_length=32,
        choices=EventoNotificacao.choices,
        db_comment="Evento da manifestação que dispara este modelo de aviso.",
    )
    canal = models.CharField(
        max_length=10,
        choices=CanalNotificacao.choices,
        default=CanalNotificacao.EMAIL,
        db_comment="Canal de entrega do modelo de notificação (email ou sms).",
    )
    assunto = models.CharField(
        max_length=200,
        blank=True,
        default="",
        db_comment="Assunto parametrizado com variáveis para envio por e-mail.",
    )
    corpo = models.TextField(
        db_comment="Corpo do aviso parametrizado com variáveis como {protocolo} e {link_protocolo}.",
    )
    ativo = models.BooleanField(
        default=True,
        db_comment="Indica se este modelo personalizado do órgão está ativo para novos envios.",
    )
    atualizado_em = models.DateTimeField(
        auto_now=True,
        db_comment="Data e hora da última alteração do modelo de notificação.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "templates_notificacao"
        db_table_comment = "Modelos configuráveis de notificação por órgão, evento e canal."
        verbose_name = "Modelo de notificação"
        verbose_name_plural = "Modelos de notificação"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao"], name="idx_templates_notif_orgao")]
        constraints = [
            models.UniqueConstraint(
                fields=["orgao", "evento", "canal"],
                name="uq_templates_notif_orgao_evento_canal",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.orgao.slug} · {self.evento} ({self.canal})"


class Notificacao(models.Model):
    """Item da fila transacional de avisos ao cidadão com controle de retentativas e custo."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da notificação na fila transacional.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="notificacoes",
        db_comment="Identificador do órgão emissor da notificação.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="notificacoes",
        db_comment="Manifestação vinculada ao aviso enviado ao cidadão.",
    )
    canal = models.CharField(
        max_length=10,
        choices=CanalNotificacao.choices,
        db_comment="Canal utilizado para entrega desta notificação (email ou sms).",
    )
    evento = models.CharField(
        max_length=32,
        choices=EventoNotificacao.choices,
        db_comment="Evento da linha do tempo que originou o enfileiramento do aviso.",
    )
    destino = models.CharField(
        max_length=255,
        db_comment="Endereço de e-mail ou telefone de destino da notificação.",
    )
    assunto = models.CharField(
        max_length=200,
        blank=True,
        default="",
        db_comment="Assunto já renderizado enviado ao destinatário quando aplicável.",
    )
    corpo = models.TextField(
        db_comment="Conteúdo textual já renderizado da mensagem enfileirada.",
    )
    status = models.CharField(
        max_length=16,
        choices=StatusNotificacao.choices,
        default=StatusNotificacao.PENDENTE,
        db_comment="Situação atual na fila (pendente, enviada, falha ou esgotada).",
    )
    tentativas = models.PositiveSmallIntegerField(
        default=0,
        db_comment="Quantidade de tentativas já executadas para esta notificação.",
    )
    max_tentativas = models.PositiveSmallIntegerField(
        default=4,
        db_comment="Limite máximo de tentativas (tentativa inicial mais 3 retentativas).",
    )
    proxima_tentativa_em = models.DateTimeField(
        default=timezone.now,
        db_comment="Data e hora a partir da qual o worker pode processar ou retentar este envio.",
    )
    enviado_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora da entrega confirmada pelo provedor de envio.",
    )
    ultimo_erro = models.TextField(
        blank=True,
        default="",
        db_comment="Mensagem resumida do último erro reportado pelo provedor.",
    )
    custo_centavos = models.PositiveIntegerField(
        default=0,
        db_comment="Custo unitário contabilizado em centavos de real (aplicável principalmente a SMS).",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação do registro na fila de notificações.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "notificacoes"
        db_table_comment = "Fila transacional de avisos ao cidadão por e-mail e SMS com retentativas."
        verbose_name = "Notificação"
        verbose_name_plural = "Notificações"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_notificacoes_orgao"),
            models.Index(fields=["status", "proxima_tentativa_em"], name="idx_notificacoes_fila"),
            models.Index(fields=["manifestacao"], name="idx_notificacoes_manifestacao"),
        ]

    def __str__(self) -> str:
        return f"{self.manifestacao.protocolo} · {self.evento} ({self.status})"


class TentativaNotificacao(models.Model):
    """Registro unitário em 3FN de cada tentativa de disparo de notificação."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do log da tentativa de envio.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="tentativas_notificacao",
        db_comment="Identificador do órgão da notificação (para isolamento RLS direto).",
    )
    notificacao = models.ForeignKey(
        Notificacao,
        on_delete=models.CASCADE,
        related_name="tentativas_registro",
        db_comment="Notificação à qual esta tentativa de entrega pertence.",
    )
    numero_tentativa = models.PositiveSmallIntegerField(
        db_comment="Ordem sequencial da tentativa executada (1 a max_tentativas).",
    )
    sucesso = models.BooleanField(
        default=False,
        db_comment="Indica se o provedor aceitou a entrega nesta tentativa.",
    )
    erro = models.TextField(
        blank=True,
        default="",
        db_comment="Detalhe do erro retornado pelo provedor quando sucesso é falso.",
    )
    ocorrido_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Momento exato da execução da tentativa de entrega.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "tentativas_notificacao"
        db_table_comment = "Histórico unitário de tentativas e falhas no disparo de notificações."
        verbose_name = "Tentativa de notificação"
        verbose_name_plural = "Tentativas de notificação"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_tentativas_notif_orgao"),
            models.Index(fields=["notificacao", "numero_tentativa"], name="idx_tentativas_notif_notif"),
        ]

    def __str__(self) -> str:
        return f"Notificação {self.notificacao_id} · Tentativa {self.numero_tentativa}"


class PesquisaSatisfacao(models.Model):
    """Pesquisa de satisfação vinculada à resposta conclusiva via link único não repetível."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da pesquisa de satisfação do cidadão.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="pesquisas_satisfacao",
        db_comment="Identificador do órgão avaliado na pesquisa.",
    )
    manifestacao = models.OneToOneField(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="pesquisa_satisfacao",
        db_comment="Manifestação concluída avaliada pelo cidadão (1 para 1).",
    )
    token_hash = models.CharField(
        max_length=64,
        unique=True,
        db_comment="Hash SHA-256 do token único enviado no link da pesquisa de satisfação.",
    )
    nota = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        db_comment="Nota atribuída pelo cidadão de 1 a 5 após a resposta conclusiva.",
    )
    resolvido = models.BooleanField(
        null=True,
        blank=True,
        db_comment="Indica se o cidadão considerou sua demanda resolvida.",
    )
    comentario = models.TextField(
        blank=True,
        default="",
        db_comment="Comentário livre opcional registrado pelo cidadão na avaliação.",
    )
    respondido_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que a pesquisa foi respondida (bloqueia novos envios).",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação da pesquisa após a resposta conclusiva.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "pesquisas_satisfacao"
        db_table_comment = "Avaliações de satisfação do cidadão respondidas por link único."
        verbose_name = "Pesquisa de satisfação"
        verbose_name_plural = "Pesquisas de satisfação"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao"], name="idx_pesquisas_orgao")]
        constraints = [
            models.CheckConstraint(
                condition=Q(nota__isnull=True) | (Q(nota__gte=1) & Q(nota__lte=5)),
                name="ck_pesquisas_nota_1_a_5_orm",
            ),
        ]

    def __str__(self) -> str:
        return f"Pesquisa {self.manifestacao.protocolo}"
