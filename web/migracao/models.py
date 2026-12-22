from django.db import models

from nucleo.managers import OrgaoManager
from nucleo.models import Orgao, Pessoa


class LoteImportacao(models.Model):
    """Registro de importação em lote por arquivo CSV de sistema anterior (RF-MIG-01)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do lote de importação CSV.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="lotes_importacao",
        db_comment="Identificador do órgão destinatário da importação.",
    )
    criado_por = models.ForeignKey(
        Pessoa,
        on_delete=models.PROTECT,
        related_name="lotes_importacao",
        db_comment="Administrador do órgão que executou a importação do lote.",
    )
    arquivo_nome = models.CharField(
        max_length=200,
        db_comment="Nome original do arquivo CSV importado.",
    )
    total_linhas = models.PositiveIntegerField(
        default=0,
        db_comment="Total de linhas de dados lidas no arquivo CSV.",
    )
    importadas = models.PositiveIntegerField(
        default=0,
        db_comment="Quantidade de manifestações importadas com sucesso neste lote.",
    )
    recusadas = models.PositiveIntegerField(
        default=0,
        db_comment="Quantidade de linhas recusadas por erro de validação neste lote.",
    )
    criado_em = models.DateTimeField(
        auto_now_add=True,
        db_comment="Data e hora de processamento do lote de importação.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "lotes_importacao"
        db_table_comment = "Lotes de importação em lote de manifestações por CSV (RF-MIG-01)."
        verbose_name = "Lote de importação"
        verbose_name_plural = "Lotes de importação"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao", "criado_em"], name="idx_lotes_imp_orgao_dt")]

    def __str__(self) -> str:
        return f"{self.arquivo_nome} ({self.importadas}/{self.total_linhas})"


class LinhaImportacaoRecusada(models.Model):
    """Detalhe em 3FN de cada linha recusada durante importação em lote por CSV (RF-MIG-01)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do registro de linha recusada.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.CASCADE,
        related_name="linhas_importacao_recusadas",
        db_comment="Identificador do órgão do lote para isolamento direto por RLS.",
    )
    lote = models.ForeignKey(
        LoteImportacao,
        on_delete=models.CASCADE,
        related_name="linhas_recusadas",
        db_comment="Lote de importação ao qual esta recusa pertence.",
    )
    numero_linha = models.PositiveIntegerField(
        db_comment="Número da linha no arquivo CSV original (incluindo cabeçalho na linha 1).",
    )
    conteudo_resumido = models.CharField(
        max_length=300,
        blank=True,
        default="",
        db_comment="Resumo sanitizado do conteúdo da linha recusada para diagnóstico.",
    )
    motivo = models.TextField(
        db_comment="Descrição objetiva do motivo de recusa desta linha.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "linhas_importacao_recusadas"
        db_table_comment = "Linhas recusadas com respectivo motivo durante importação em lote CSV."
        verbose_name = "Linha recusada na importação"
        verbose_name_plural = "Linhas recusadas na importação"
        default_manager_name = "todos_orgaos"
        indexes = [
            models.Index(fields=["orgao"], name="idx_linhas_rec_orgao"),
            models.Index(fields=["lote", "numero_linha"], name="idx_linhas_rec_lote_num"),
        ]

    def __str__(self) -> str:
        return f"Lote {self.lote_id} · Linha {self.numero_linha}"


class ProtocoloDevolucaoExclusao(models.Model):
    """Comprovante de exportação contratual e exclusão definitiva do órgão (RF-MIG-02, RN-MIG-03)."""

    id = models.BigAutoField(
        primary_key=True,
        db_comment="Identificador único do protocolo de devolução e exclusão contratual.",
    )
    orgao = models.ForeignKey(
        Orgao,
        on_delete=models.PROTECT,
        related_name="protocolos_encerramento",
        db_comment="Identificador do órgão alvo da devolução e exclusão comprovada.",
    )
    executado_por = models.ForeignKey(
        Pessoa,
        on_delete=models.PROTECT,
        related_name="protocolos_encerramento",
        db_comment="Administrador responsável pela confirmação da devolução e exclusão.",
    )
    exportacao_sha256 = models.CharField(
        max_length=64,
        db_comment="Resumo SHA-256 do pacote estruturado entregue ao sucessor antes da exclusão.",
    )
    exportacao_confirmada_em = models.DateTimeField(
        db_comment="Data e hora da confirmação de exportação completa do órgão (pré-requisito).",
    )
    exclusao_executada_em = models.DateTimeField(
        null=True,
        blank=True,
        db_comment="Data e hora em que a exclusão definitiva dos dados operacionais foi concluída.",
    )
    total_manifestacoes_excluidas = models.PositiveIntegerField(
        default=0,
        db_comment="Quantidade de manifestações definitivamente removidas na exclusão.",
    )
    total_solicitantes_excluidos = models.PositiveIntegerField(
        default=0,
        db_comment="Quantidade de cadastros de solicitantes removidos na exclusão.",
    )
    termo_texto = models.TextField(
        blank=True,
        default="",
        db_comment="Texto consolidado do Termo de Exclusão Comprovada emitido ao fim do contrato.",
    )

    todos_orgaos = models.Manager()
    objects = OrgaoManager()

    class Meta:
        db_table = "protocolos_devolucao_exclusao"
        db_table_comment = "Protocolos formais de devolução da base e exclusão comprovada ao sucessor."
        verbose_name = "Protocolo de devolução e exclusão"
        verbose_name_plural = "Protocolos de devolução e exclusão"
        default_manager_name = "todos_orgaos"
        indexes = [models.Index(fields=["orgao"], name="idx_prot_dev_excl_orgao")]

    def __str__(self) -> str:
        return f"Protocolo encerramento #{self.id} · {self.orgao.slug}"
