import hashlib

from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.utils import timezone

from migracao.models import ProtocoloDevolucaoExclusao
from nucleo.models import Orgao, Pessoa
from relatorios.exportadores import exportar_base_completa_zip, exportar_pdf
from relatorios.servicos_analiticos import atualizar_camada_analitica


def confirmar_exportacao_orgao(orgao: Orgao, pessoa: Pessoa) -> tuple[ProtocoloDevolucaoExclusao, bytes]:
    """Gera pacote completo estruturado do órgão e registra protocolo para eventual exclusão (RF-MIG-02)."""
    zip_bytes = exportar_base_completa_zip(orgao)
    sha256 = hashlib.sha256(zip_bytes).hexdigest()
    protocolo = ProtocoloDevolucaoExclusao.todos_orgaos.create(
        orgao=orgao,
        executado_por=pessoa,
        exportacao_sha256=sha256,
        exportacao_confirmada_em=timezone.now(),
    )
    return protocolo, zip_bytes


def executar_exclusao_comprovada_orgao(
    orgao: Orgao,
    pessoa: Pessoa,
    protocolo_id: int,
) -> tuple[ProtocoloDevolucaoExclusao, bytes]:
    """Exclui dados operacionais do órgão somente após exportação confirmada e gera termo PDF (RN-MIG-03)."""
    protocolo = ProtocoloDevolucaoExclusao.todos_orgaos.filter(orgao=orgao, id=protocolo_id).first()
    if protocolo is None:
        raise ValidationError("Exclusão recusada: confirme primeiro a exportação completa da base do órgão.")
    if protocolo.exclusao_executada_em is not None:
        raise ValidationError("Este protocolo de exclusão já foi executado anteriormente.")

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT manifestacoes_excluidas, solicitantes_excluidos "
                "FROM public.migracao_excluir_dados_orgao(%s, %s)",
                [orgao.id, protocolo.id],
            )
            manif_excl, solic_excl = cursor.fetchone()

        agora = timezone.now()
        termo_linhas = [
            f"Órgão público: {orgao.nome} (CNPJ {orgao.cnpj})",
            f"Protocolo de encerramento: #{protocolo.id}",
            f"Responsável pela execução: {pessoa.nome} ({pessoa.email})",
            f"Hash SHA-256 da exportação prévia: {protocolo.exportacao_sha256}",
            f"Exportação confirmada em: {protocolo.exportacao_confirmada_em:%d/%m/%Y %H:%M}",
            f"Exclusão executada em: {agora:%d/%m/%Y %H:%M}",
            f"Manifestações definitivamente excluídas: {manif_excl}",
            f"Solicitantes definitivamente excluídos: {solic_excl}",
        ]
        protocolo.exclusao_executada_em = agora
        protocolo.total_manifestacoes_excluidas = int(manif_excl or 0)
        protocolo.total_solicitantes_excluidos = int(solic_excl or 0)
        protocolo.termo_texto = "\n".join(termo_linhas)
        protocolo.save(
            update_fields=[
                "exclusao_executada_em",
                "total_manifestacoes_excluidas",
                "total_solicitantes_excluidos",
                "termo_texto",
            ]
        )
        orgao.ativo = False
        orgao.save(update_fields=["ativo"])

    atualizar_camada_analitica()

    pdf_bytes = exportar_pdf(
        f"Termo de Exclusão Comprovada — {orgao.nome}",
        f"Protocolo #{protocolo.id} · Encerramento contratual (RN-MIG-03 / LGPD)",
        [
            {
                "titulo": "Declaração de Devolução e Exclusão Definitiva",
                "paragrafos": termo_linhas,
                "cabecalhos": ["Item auditado", "Resultado"],
                "linhas": [
                    ["SHA-256 da base devolvida", protocolo.exportacao_sha256[:32] + "..."],
                    ["Manifestações removidas", protocolo.total_manifestacoes_excluidas],
                    ["Solicitantes removidos", protocolo.total_solicitantes_excluidos],
                    ["Situação cadastral do órgão", "Inativado após encerramento"],
                ],
            }
        ],
    )
    return protocolo, pdf_bytes
