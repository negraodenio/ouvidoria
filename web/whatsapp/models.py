from django.db import models

from manifestacoes.models import Manifestacao
from nucleo.managers import OrgaoManager
from nucleo.models import Orgao, Pessoa


class EstadoConversaWhatsapp(models.TextChoices):
    """Estados da máquina de atendimento guiado do canal WhatsApp."""

    MENU = "menu", "Menu inicial"
    NOVA_TIPO = "nova_tipo", "Nova manifestação — tipo"
    NOVA_ASSUNTO = "nova_assunto", "Nova manifestação — assunto"
    NOVA_DESCRICAO = "nova_descricao", "Nova manifestação — relato"
    CONSULTAR_PROTOCOLO = "consultar_protocolo", "Consulta — protocolo"
    CONSULTAR_CODIGO = "consultar_codigo", "Consulta — código de acesso"
    DUVIDA = "duvida", "Dúvida pela Carta de Serviços"
    AGUARDANDO_HUMANO = "aguardando_humano", "Aguardando atendente humano"
    EM_ATENDIMENTO = "em_atendimento", "Em atendimento humano"
    ENCERRADA = "encerrada", "Encerrada"


class TipoConversaWhatsapp(models.TextChoices):
    """Classificação da conversa para controle de custo mensal (RF-WPP-05)."""

    SERVICO = "servico", "Serviço (iniciada pelo cidadão)"
    UTILIDADE = "utilidade", "Utilidade (aviso ativo)"
    ATENDIMENTO_HUMANO = "atendimento_humano", "Atendimento humano"


class DirecaoMensagemWhatsapp(models.TextChoices):
    """Sentido do fluxo da mensagem trocada no WhatsApp."""

    ENTRADA = "entrada", "Entrada (cidadão)"
    SAIDA = "saida", "Saída (sistema / atendente)"


class ConversaWhatsapp(models.Model):
    """Sessão de atendimento pelo WhatsApp oficial do órgão."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da conversa no canal WhatsApp.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="conversas_whatsapp",
        db_comment="Identificador do órgão dono desta conversa.",
    )
    telefone = models.CharField(
        max_length=25,
        db_comment="Número do cidadão no formato internacional (somente dígitos).",
    )
    estado = models.CharField(
        max_length=25,
        choices=EstadoConversaWhatsapp.choices,
        default=EstadoConversaWhatsapp.MENU,
        db_comment="Estado atual do atendimento guiado ou fila humana.",
    )
    contexto = models.JSONField(
        default=dict,
        blank=True,
        db_comment="Estado temporário da conversa (exceção 3 da decisão 0006), limpo ao encerrar.",
    )
    atendente = models.ForeignKey(
        Pessoa,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversas_whatsapp_atendidas",
        db_comment="Servidor responsável quando a conversa está em atendimento humano.",
    )
    manifestacao_ultima = models.ForeignKey(
        Manifestacao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conversas_whatsapp",
        db_comment="Última manifestação registrada ou consultada durante a conversa.",
    )
    ano_mes = models.CharField(
        max_length=7,
        db_comment="Competência mensal AAAA-MM para controle de custo de conversas (RF-WPP-05).",
    )
    tipo_conversa = models.CharField(
        max_length=25,
        choices=TipoConversaWhatsapp.choices,
        default=TipoConversaWhatsapp.SERVICO,
        db_comment="Categoria de tarifação da conversa para relatório mensal de custo.",
    )
    iniciada_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de início da conversa.",
    )
    atualizada_em = models.DateTimeField(
        auto_now=True,
        db_comment="Data e hora da última interação registrada na conversa.",
    )
    encerrada_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora de encerramento da conversa.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "conversas_whatsapp"
        db_table_comment = "Conversas do canal WhatsApp com máquina de estados e controle mensal de custo."
        verbose_name = "Conversa WhatsApp"
        verbose_name_plural = "Conversas WhatsApp"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "estado"], name="idx_conv_wpp_orgao_estado"),
            models.Index(fields=["orgao", "ano_mes", "tipo_conversa"], name="idx_conv_wpp_custo"),
        ]

    def __str__(self) -> str:
        return f"{self.telefone} · {self.estado} ({self.orgao.slug})"


class MensagemWhatsapp(models.Model):
    """Histórico de mensagens trocadas em uma conversa de WhatsApp."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da mensagem de WhatsApp.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="mensagens_whatsapp",
        db_comment="Identificador do órgão para isolamento direto por RLS.",
    )
    conversa = models.ForeignKey(
        ConversaWhatsapp,
        on_delete=models.CASCADE,
        related_name="mensagens",
        db_comment="Conversa à qual esta mensagem pertence.",
    )
    direcao = models.CharField(
        max_length=10,
        choices=DirecaoMensagemWhatsapp.choices,
        db_comment="Indica se a mensagem é de entrada (cidadão) ou saída (sistema/atendente).",
    )
    conteudo = models.TextField(
        db_comment="Texto da mensagem recebida ou enviada no canal.",
    )
    provedor_id = models.CharField(
        max_length=120,
        blank=True,
        default="",
        db_comment="Identificador externo do BSP para garantir idempotência do webhook.",
    )
    enviada_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora em que a mensagem foi processada.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "mensagens_whatsapp"
        db_table_comment = "Mensagens recebidas e enviadas nas conversas de WhatsApp do órgão."
        verbose_name = "Mensagem WhatsApp"
        verbose_name_plural = "Mensagens WhatsApp"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_msg_wpp_orgao"),
            models.Index(fields=["conversa", "enviada_em"], name="idx_msg_wpp_conv_dt"),
        ]

    def __str__(self) -> str:
        return f"{self.direcao} ({self.conversa_id})"
