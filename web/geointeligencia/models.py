from django.db import models

from manifestacoes.models import Manifestacao
from nucleo.managers import OrgaoManager
from nucleo.models import Assunto, Orgao, Pessoa, Regiao, Unidade


class CriticidadeCrise(models.TextChoices):
    """Severidade do alerta preventivo de crise territorial (RF-GEO-03)."""

    ATENCAO = "atencao", "Atenção"
    ALTA = "alta", "Alta"
    CRITICA = "critica", "Crítica"


class SituacaoAlertaCrise(models.TextChoices):
    """Ciclo de vida do alerta de crise territorial."""

    ABERTO = "aberto", "Aberto"
    RECONHECIDO = "reconhecido", "Reconhecido"
    ENCERRADO = "encerrado", "Encerrado"


class EtapaEvidencia(models.TextChoices):
    """Etapa fotográfica ou documental da resolução (RF-GEO-08)."""

    ANTES = "antes", "Antes da resolução"
    DEPOIS = "depois", "Depois da resolução"


class ApoioGeografico(models.Model):
    """Apoio ou reivindicação em 1 clique sobre chamado próximo já aberto (RF-GEO-01)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do apoio georreferenciado.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="apoios_geograficos",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="apoios_geograficos",
        db_comment="Manifestação pública apoiada pelo cidadão.",
    )
    email_contato = models.EmailField(
        blank=True,
        default="",
        db_comment="E-mail opcional para aviso quando a demanda for resolvida.",
    )
    telefone_contato = models.CharField(
        max_length=25,
        blank=True,
        default="",
        db_comment="Telefone opcional para acompanhamento da resolução.",
    )
    local_lat = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        db_comment="Latitude aproximada informada no momento do apoio.",
    )
    local_lng = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        db_comment="Longitude aproximada informada no momento do apoio.",
    )
    observacao = models.CharField(
        max_length=240,
        blank=True,
        default="",
        db_comment="Observação curta opcional deixada pelo apoiador.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora do registro do apoio.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "apoios_geograficos"
        db_table_comment = "Apoios em 1 clique para reduzir chamados duplicados por proximidade."
        verbose_name = "Apoio geográfico"
        verbose_name_plural = "Apoios geográficos"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "manifestacao"], name="idx_apoio_geo_orgao_manif"),
        ]

    def __str__(self) -> str:
        return f"Apoio em {self.manifestacao.protocolo}"


class AlertaCriseTerritorial(models.Model):
    """Alerta preventivo disparado por concentração de ocorrências em raio curto (RF-GEO-03)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do alerta preventivo de crise territorial.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="alertas_crise_territorial",
        db_comment="Identificador do órgão dono deste alerta.",
    )
    regiao = models.ForeignKey(
        Regiao,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alertas_crise",
        db_comment="Região administrativa afetada pelo pico de ocorrências, quando identificada.",
    )
    assunto = models.ForeignKey(
        Assunto,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alertas_crise",
        db_comment="Assunto predominante do pico detectado.",
    )
    titulo = models.CharField(
        max_length=160,
        db_comment="Título resumido do alerta exibido no painel executivo.",
    )
    centro_lat = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        db_comment="Latitude central do foco geográfico detectado.",
    )
    centro_lng = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        db_comment="Longitude central do foco geográfico detectado.",
    )
    raio_metros = models.PositiveIntegerField(
        default=300,
        db_comment="Raio em metros utilizado na detecção da concentração.",
    )
    ocorrencias = models.PositiveIntegerField(
        default=1,
        db_comment="Quantidade de manifestações públicas agrupadas na janela do alerta.",
    )
    criticidade = models.CharField(
        max_length=15,
        choices=CriticidadeCrise.choices,
        default=CriticidadeCrise.ALTA,
        db_comment="Nível de criticidade do alerta (atencao, alta ou critica).",
    )
    situacao = models.CharField(
        max_length=15,
        choices=SituacaoAlertaCrise.choices,
        default=SituacaoAlertaCrise.ABERTO,
        db_comment="Situação operacional do alerta (aberto, reconhecido ou encerrado).",
    )
    reconhecido_por = models.ForeignKey(
        Pessoa,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alertas_crise_reconhecidos",
        db_comment="Servidor responsável por reconhecer o alerta de crise.",
    )
    reconhecido_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora do reconhecimento do alerta.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de abertura automática do alerta.",
    )
    atualizado_em = models.DateTimeField(
        auto_now=True,
        db_comment="Data e hora da última atualização da contagem do alerta.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "alertas_crise_territorial"
        db_table_comment = "Alertas preventivos por concentração geográfica de ocorrências."
        verbose_name = "Alerta de crise territorial"
        verbose_name_plural = "Alertas de crise territorial"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "situacao"], name="idx_crise_orgao_situacao"),
        ]

    def __str__(self) -> str:
        return f"{self.titulo} ({self.ocorrencias} ocorrências)"


class RotaRegional(models.Model):
    """Regra de roteamento automático por polígono de região e assunto (RF-GEO-04)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da rota regional.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="rotas_regionais",
        db_comment="Identificador do órgão dono desta rota regional.",
    )
    regiao = models.ForeignKey(
        Regiao,
        on_delete=models.CASCADE,
        related_name="rotas_regionais",
        db_comment="Região administrativa cujo polígono aciona o roteamento.",
    )
    assunto = models.ForeignKey(
        Assunto,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="rotas_regionais",
        db_comment="Assunto opcional que restringe a rota regional.",
    )
    unidade = models.ForeignKey(
        Unidade,
        on_delete=models.PROTECT,
        related_name="rotas_regionais",
        db_comment="Unidade ou subprefeitura destinatária automática.",
    )
    ativa = models.BooleanField(
        default=True,
        db_comment="Indica se a rota regional está ativa para novos registros.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de cadastro da rota regional.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "rotas_regionais"
        db_table_comment = "Mapeamento de regiões administrativas e assuntos para roteamento automático."
        verbose_name = "Rota regional"
        verbose_name_plural = "Rotas regionais"
        default_manager_name = "todos_orgaos"
        constraints = [
            models.UniqueConstraint(
                fields=["orgao", "regiao", "assunto"],
                name="uq_rota_regional_orgao_regiao_assunto",
            )
        ]

    def __str__(self) -> str:
        assunto_txt = self.assunto.nome if self.assunto_id else "Todos os assuntos"
        return f"{self.regiao.nome} · {assunto_txt} → {self.unidade.nome}"


class BoletimExecutivo(models.Model):
    """Resumo executivo semanal persistido para prefeito e secretários (RF-GEO-07)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do boletim executivo semanal.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="boletins_executivos",
        db_comment="Identificador do órgão dono deste boletim.",
    )
    periodo_inicio = models.DateField(
        db_comment="Data inicial coberta pelo boletim executivo.",
    )
    periodo_fim = models.DateField(
        db_comment="Data final coberta pelo boletim executivo.",
    )
    titulo = models.CharField(
        max_length=160,
        db_comment="Título descritivo do boletim semanal.",
    )
    resumo_texto = models.TextField(
        db_comment="Texto consolidado pronto para envio por e-mail ou WhatsApp.",
    )
    total_abertas_periodo = models.PositiveIntegerField(
        default=0,
        db_comment="Quantidade de manifestações abertas no período analisado.",
    )
    resolvidas_periodo = models.PositiveIntegerField(
        default=0,
        db_comment="Quantidade de manifestações respondidas no período analisado.",
    )
    gargalos_vencendo = models.PositiveIntegerField(
        default=0,
        db_comment="Quantidade de demandas ativas com prazo vencido ou próximo do vencimento.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de geração do boletim executivo.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "boletins_executivos"
        db_table_comment = "Boletins executivos semanais gerados automaticamente para gestores."
        verbose_name = "Boletim executivo"
        verbose_name_plural = "Boletins executivos"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "periodo_fim"], name="idx_boletim_orgao_periodo"),
        ]

    def __str__(self) -> str:
        return self.titulo


class EvidenciaResolucao(models.Model):
    """Registro fotográfico ou documental de antes e depois da resolução (RF-GEO-08)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da evidência de resolução.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="evidencias_resolucao",
        db_comment="Identificador do órgão dono da evidência.",
    )
    manifestacao = models.ForeignKey(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="evidencias_resolucao",
        db_comment="Manifestação vinculada à evidência de antes ou depois.",
    )
    tipo_etapa = models.CharField(
        max_length=10,
        choices=EtapaEvidencia.choices,
        db_comment="Etapa da evidência (antes ou depois da intervenção).",
    )
    nome_original = models.CharField(
        max_length=255,
        db_comment="Nome original do arquivo de evidência.",
    )
    storage_path = models.CharField(
        max_length=500,
        db_comment="Caminho lógico do arquivo no armazenamento privado.",
    )
    descricao = models.CharField(
        max_length=240,
        blank=True,
        default="",
        db_comment="Legenda curta explicando o estado registrado na evidência.",
    )
    publica = models.BooleanField(
        default=False,
        db_comment="Indica se a evidência pode aparecer no mapa público (proibido para denúncias).",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de registro da evidência.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "evidencias_resolucao"
        db_table_comment = "Evidências antes e depois para comprovação de resultado ao cidadão."
        verbose_name = "Evidência de resolução"
        verbose_name_plural = "Evidências de resolução"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "manifestacao"], name="idx_evid_res_orgao_manif"),
        ]

    def __str__(self) -> str:
        return f"{self.manifestacao.protocolo} · {self.tipo_etapa}"
