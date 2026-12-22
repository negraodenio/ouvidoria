from django.db import models

from manifestacoes.models import Manifestacao
from nucleo.managers import OrgaoManager
from nucleo.models import Orgao, Pessoa


class PapelComissao(models.TextChoices):
    """Função do membro dentro de uma comissão de apuração."""

    PRESIDENTE = "presidente", "Presidente"
    MEMBRO = "membro", "Membro"


class CategoriaDenuncia(models.TextChoices):
    """Categorias padronizadas de canal de integridade e assédio (RF-DEN-04, RF-REL-05)."""

    ASSEDIO_MORAL = "assedio_moral", "Assédio moral"
    ASSEDIO_SEXUAL = "assedio_sexual", "Assédio sexual"
    DISCRIMINACAO = "discriminacao", "Discriminação"
    FRAUDE_CORRUPCAO = "fraude_corrupcao", "Fraude ou corrupção"
    CONFLITO_INTERESSES = "conflito_interesses", "Conflito de interesses"
    OUTROS = "outros", "Outros desvios de conduta"


class CriticidadeDenuncia(models.TextChoices):
    """Nível de criticidade atribuído à denúncia na triagem."""

    BAIXA = "baixa", "Baixa"
    MEDIA = "media", "Média"
    ALTA = "alta", "Alta"
    CRITICA = "critica", "Crítica"


class SituacaoApuracao(models.TextChoices):
    """Estado do fluxo de apuração pela comissão."""

    EM_APURACAO = "em_apuracao", "Em apuração"
    AGUARDANDO_ESCLARECIMENTOS = "aguardando_esclarecimentos", "Aguardando esclarecimentos"
    CONCLUIDA = "concluida", "Concluída"


class DecisaoApuracao(models.TextChoices):
    """Decisão final parametrizável registrada pela comissão (RF-DEN-03)."""

    PROCEDENTE = "procedente", "Procedente"
    IMPROCEDENTE = "improcedente", "Improcedente"
    PARCIALMENTE_PROCEDENTE = "parcialmente_procedente", "Parcialmente procedente"
    ARQUIVADA = "arquivada", "Arquivada por insuficiência"


class ComissaoApuracao(models.Model):
    """Comissão formal responsável pela apuração sigilosa de denúncias (RN-DEN-01)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da comissão de apuração.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="comissoes_apuracao",
        db_comment="Identificador do órgão dono desta comissão.",
    )
    nome = models.CharField(
        max_length=150,
        db_comment="Nome oficial da comissão de apuração ou integridade.",
    )
    descricao = models.TextField(
        blank=True,
        default="",
        db_comment="Escopo de atuação e portaria de instituição da comissão.",
    )
    ativa = models.BooleanField(
        default=True,
        db_comment="Indica se a comissão está ativa para receber novas apurações.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de criação da comissão.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "comissoes_apuracao"
        db_table_comment = "Comissões de apuração de denúncias com acesso restrito por órgão."
        verbose_name = "Comissão de apuração"
        verbose_name_plural = "Comissões de apuração"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao", "ativa"], name="idx_comissao_orgao_ativa")]

    def __str__(self) -> str:
        return self.nome


class MembroComissao(models.Model):
    """Vínculo de pessoa autorizada a atuar em uma comissão de apuração (RN-DEN-01)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do vínculo do membro na comissão.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="membros_comissoes",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    comissao = models.ForeignKey(
        ComissaoApuracao,
        on_delete=models.CASCADE,
        related_name="membros",
        db_comment="Comissão de apuração à qual o membro pertence.",
    )
    pessoa = models.ForeignKey(
        Pessoa,
        on_delete=models.PROTECT,
        related_name="participacoes_comissao",
        db_comment="Servidor ou conselheiro designado como membro da comissão.",
    )
    papel_comissao = models.CharField(
        max_length=20,
        choices=PapelComissao.choices,
        default=PapelComissao.MEMBRO,
        db_comment="Papel desempenhado na comissão (presidente ou membro).",
    )
    ativo = models.BooleanField(
        default=True,
        db_comment="Indica se a participação do membro na comissão está vigente.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de inclusão do membro na comissão.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "membros_comissao"
        db_table_comment = "Membros autorizados a acessar apurações da comissão."
        verbose_name = "Membro de comissão"
        verbose_name_plural = "Membros de comissão"
        default_manager_name = "todos_orgaos"
        constraints = [
            models.UniqueConstraint(fields=["comissao", "pessoa"], name="uq_membro_comissao_pessoa"),
        ]

    def __str__(self) -> str:
        return f"{self.pessoa.nome} · {self.comissao.nome}"


class ApuracaoDenuncia(models.Model):
    """Dossiê formal de apuração de denúncia com sigilo, parecer e decisão (RN-DEN-01, RF-DEN-03)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único da apuração da denúncia.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="apuracoes_denuncia",
        db_comment="Identificador do órgão dono desta apuração.",
    )
    manifestacao = models.OneToOneField(
        Manifestacao,
        on_delete=models.CASCADE,
        related_name="apuracao_denuncia",
        db_comment="Manifestação de denúncia vinculada à apuração.",
    )
    comissao = models.ForeignKey(
        ComissaoApuracao,
        on_delete=models.PROTECT,
        related_name="apuracoes",
        db_comment="Comissão responsável pela condução sigilosa da apuração.",
    )
    categoria = models.CharField(
        max_length=30,
        choices=CategoriaDenuncia.choices,
        default=CategoriaDenuncia.OUTROS,
        db_comment="Categoria da denúncia para indicadores de integridade.",
    )
    criticidade = models.CharField(
        max_length=15,
        choices=CriticidadeDenuncia.choices,
        default=CriticidadeDenuncia.MEDIA,
        db_comment="Criticidade atribuída à denúncia (baixa, média, alta ou crítica).",
    )
    situacao = models.CharField(
        max_length=30,
        choices=SituacaoApuracao.choices,
        default=SituacaoApuracao.EM_APURACAO,
        db_comment="Situação atual da apuração (em_apuracao, aguardando_esclarecimentos ou concluida).",
    )
    ocultar_anexos = models.BooleanField(
        default=True,
        db_comment=(
            "Quando verdadeiro, oculta anexos originais do denunciante para áreas e entes (RN-DEN-02)."
        ),
    )
    parecer_final = models.TextField(
        blank=True,
        default="",
        db_comment="Parecer conclusivo registrado pela comissão de apuração.",
    )
    decisao_final = models.CharField(
        max_length=30,
        choices=DecisaoApuracao.choices,
        blank=True,
        default="",
        db_comment="Decisão final parametrizável da apuração (procedente, improcedente etc.).",
    )
    devolvida_motivo = models.TextField(
        blank=True,
        default="",
        db_comment="Motivo registrado quando a comissão devolve a denúncia para esclarecimentos.",
    )
    iniciada_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de início formal da apuração.",
    )
    concluida_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora de conclusão da apuração pela comissão.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "apuracoes_denuncia"
        db_table_comment = "Apurações sigilosas de denúncias conduzidas por comissão."
        verbose_name = "Apuração de denúncia"
        verbose_name_plural = "Apurações de denúncia"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao", "situacao"], name="idx_apuracao_orgao_situacao"),
            models.Index(fields=["orgao", "categoria"], name="idx_apuracao_orgao_categoria"),
        ]

    def __str__(self) -> str:
        return f"Apuração {self.manifestacao.protocolo} ({self.situacao})"


class AnexoApuracao(models.Model):
    """Documento ou evidência produzida pela comissão durante a apuração (RF-DEN-03)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do anexo da apuração.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="anexos_apuracao",
        db_comment="Identificador do órgão para isolamento multi-órgão por RLS.",
    )
    apuracao = models.ForeignKey(
        ApuracaoDenuncia,
        on_delete=models.CASCADE,
        related_name="anexos",
        db_comment="Apuração de denúncia à qual o documento pertence.",
    )
    autor = models.ForeignKey(
        Pessoa,
        on_delete=models.PROTECT,
        related_name="anexos_apuracao_enviados",
        db_comment="Membro da comissão responsável pela juntada do documento.",
    )
    nome_original = models.CharField(
        max_length=255,
        db_comment="Nome original do arquivo juntado à apuração.",
    )
    storage_path = models.CharField(
        max_length=500,
        db_comment="Caminho lógico do arquivo no armazenamento privado.",
    )
    mime_detectado = models.CharField(
        max_length=100,
        db_comment="Tipo MIME validado do arquivo.",
    )
    tamanho_bytes = models.PositiveIntegerField(
        db_comment="Tamanho exato do arquivo em bytes.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de juntada do anexo na apuração.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "anexos_apuracao"
        db_table_comment = "Anexos sigilosos juntados pela comissão nas apurações de denúncias."
        verbose_name = "Anexo de apuração"
        verbose_name_plural = "Anexos de apuração"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["apuracao"], name="idx_anexo_apuracao")]

    def __str__(self) -> str:
        return self.nome_original
