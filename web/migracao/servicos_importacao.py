import csv
import io
import secrets
from datetime import date, datetime, time

from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from manifestacoes.models import (
    CanalManifestacao,
    EventoTramite,
    FluxoManifestacao,
    Manifestacao,
    ModoIdentificacao,
    OrigemSolicitante,
    TipoManifestacao,
    Tramite,
)
from manifestacoes.servicos_prazos import calcular_data_prazo
from manifestacoes.servicos_solicitante import obter_ou_criar_solicitante
from migracao.models import LinhaImportacaoRecusada, LoteImportacao
from nucleo.models import Assunto, EstadoInterno, Orgao, Pessoa
from nucleo.servicos_configuracao import obter_configuracao_orgao
from relatorios.exportadores import exportar_csv


def _decodificar_csv(conteudo_bytes: bytes) -> str:
    try:
        return conteudo_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return conteudo_bytes.decode("latin-1")


def _detectar_delimitador(texto: str) -> str:
    primeira = texto.splitlines()[0] if texto.splitlines() else ""
    return ";" if primeira.count(";") >= primeira.count(",") else ","


def _parse_data_flexivel(valor: str) -> date:
    bruto = str(valor or "").strip()
    if not bruto:
        raise ValueError("Data de registro ausente.")
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(bruto, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Data inválida: '{bruto}'. Use AAAA-MM-DD ou DD/MM/AAAA.")


def _resumir_linha(row: dict) -> str:
    partes = [f"{k}={str(v or '').strip()}" for k, v in row.items() if str(v or "").strip()]
    return "; ".join(partes)[:295]


def _gerar_protocolo(orgao_id: int, ano: int) -> str:
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT public.manifestacoes_gerar_protocolo(%s::bigint, %s::smallint)", [orgao_id, ano]
        )
        return str(cursor.fetchone()[0])


def importar_manifestacoes_csv(
    orgao: Orgao,
    pessoa: Pessoa,
    conteudo_bytes: bytes,
    arquivo_nome: str = "importacao.csv",
) -> LoteImportacao:
    """Importa lote CSV de sistema anterior gravando linhas válidas e recusas com motivo (RF-MIG-01)."""
    nome_limpo = str(arquivo_nome or "importacao.csv").strip()[:200] or "importacao.csv"
    texto = _decodificar_csv(conteudo_bytes)
    delimitador = _detectar_delimitador(texto)
    leitor = csv.DictReader(io.StringIO(texto), delimiter=delimitador)

    lote = LoteImportacao.todos_orgaos.create(
        orgao=orgao,
        criado_por=pessoa,
        arquivo_nome=nome_limpo,
    )
    config = obter_configuracao_orgao(orgao)
    hash_padrao = make_password(secrets.token_urlsafe(12))

    total = 0
    importadas = 0
    recusadas = 0

    for num_linha, row_bruto in enumerate(leitor, start=2):
        total += 1
        row = {str(k or "").strip().lower(): str(v or "").strip() for k, v in (row_bruto or {}).items()}
        try:
            with transaction.atomic():
                data_reg = _parse_data_flexivel(row.get("data", ""))
                tipo = row.get("tipo", "").lower()
                if tipo not in TipoManifestacao.values:
                    raise ValidationError(f"Tipo de manifestação inválido: '{tipo}'.")

                fluxo = row.get("fluxo", "").lower()
                if not fluxo:
                    fluxo = (
                        FluxoManifestacao.LAI
                        if tipo == TipoManifestacao.PEDIDO_INFORMACAO
                        else FluxoManifestacao.OUVIDORIA
                    )
                if fluxo not in FluxoManifestacao.values:
                    raise ValidationError(f"Regime legal (fluxo) inválido: '{fluxo}'.")

                descricao = row.get("descricao", "")
                if not descricao:
                    raise ValidationError("Descrição/relato obrigatório.")

                assunto_nome = row.get("assunto", "")
                if not assunto_nome:
                    raise ValidationError("Assunto obrigatório.")

                canal = row.get("canal", "").lower() or CanalManifestacao.WEB
                if canal not in CanalManifestacao.values:
                    canal = CanalManifestacao.WEB

                status = row.get("status", "").lower() or EstadoInterno.ABERTA
                if status not in EstadoInterno.values:
                    status = EstadoInterno.ABERTA

                assunto, _ = Assunto.todos_orgaos.get_or_create(
                    orgao=orgao,
                    nome=assunto_nome[:150],
                    defaults={"ativo": True},
                )

                nome_sol = row.get("nome_solicitante", "")
                email_sol = row.get("email_solicitante", "")
                cpf_sol = row.get("cpf_solicitante", "")
                solicitante = None
                identificacao = ModoIdentificacao.ANONIMA
                if nome_sol or email_sol or cpf_sol:
                    identificacao = ModoIdentificacao.IDENTIFICADA
                    solicitante = obter_ou_criar_solicitante(
                        orgao,
                        {
                            "tipo_pessoa": "fisica",
                            "nome": nome_sol or "Solicitante importado",
                            "email": email_sol,
                            "cpf": cpf_sol,
                            "aceite_lgpd": True,
                        },
                        origem=OrigemSolicitante.INTERNO,
                    )

                proto = row.get("protocolo_origem", "")
                if not proto or Manifestacao.todos_orgaos.filter(orgao=orgao, protocolo=proto).exists():
                    proto = _gerar_protocolo(orgao.id, data_reg.year)

                dias_prazo = (
                    config.prazo_lai_dias if fluxo == FluxoManifestacao.LAI else config.prazo_ouvidoria_dias
                )
                prazo_raw = row.get("prazo_final", "")
                prazo_final = (
                    _parse_data_flexivel(prazo_raw)
                    if prazo_raw
                    else calcular_data_prazo(orgao, data_reg, dias_prazo)
                )

                criado_em = timezone.make_aware(datetime.combine(data_reg, time(9, 0)))
                respondida_em = None
                if row.get("respondida_em"):
                    data_resp = _parse_data_flexivel(row["respondida_em"])
                    respondida_em = timezone.make_aware(datetime.combine(data_resp, time(17, 0)))

                manif = Manifestacao.todos_orgaos.create(
                    orgao=orgao,
                    protocolo=proto[:10],
                    codigo_acesso_hash=hash_padrao,
                    fluxo=fluxo,
                    tipo=tipo,
                    assunto=assunto,
                    canal=canal,
                    identificacao=identificacao,
                    solicitante=solicitante,
                    descricao=descricao,
                    status=status,
                    prazo_final=prazo_final,
                    criado_em=criado_em,
                    respondida_em=respondida_em,
                )
                Tramite.todos_orgaos.create(
                    orgao=orgao,
                    manifestacao=manif,
                    evento=EventoTramite.REGISTRO,
                    autor_pessoa=pessoa,
                    texto=f"Manifestação importada do arquivo '{nome_limpo}' (linha {num_linha}).",
                    visivel_cidadao=True,
                )
                importadas += 1
        except (ValidationError, ValueError, IntegrityError) as exc:
            motivo = "; ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)
            LinhaImportacaoRecusada.todos_orgaos.create(
                orgao=orgao,
                lote=lote,
                numero_linha=num_linha,
                conteudo_resumido=_resumir_linha(row),
                motivo=motivo[:1000],
            )
            recusadas += 1

    lote.total_linhas = total
    lote.importadas = importadas
    lote.recusadas = recusadas
    lote.save(update_fields=["total_linhas", "importadas", "recusadas"])
    return lote


def exportar_relatorio_recusadas_csv(lote: LoteImportacao) -> bytes:
    """Exporta relatório CSV com todas as linhas recusadas do lote e o motivo (RF-MIG-01)."""
    recusadas = LinhaImportacaoRecusada.todos_orgaos.filter(lote=lote).order_by("numero_linha")
    linhas = [[r.numero_linha, r.motivo, r.conteudo_resumido] for r in recusadas]
    return exportar_csv(["Linha", "Motivo", "Conteúdo resumido"], linhas)
