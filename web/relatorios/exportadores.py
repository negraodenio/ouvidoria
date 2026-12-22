import csv
import io
import json
import textwrap
import zipfile
from xml.sax.saxutils import escape

from django.utils import timezone

from manifestacoes.models import Anexo, Encaminhamento, Manifestacao, Tramite
from nucleo.models import Auditoria, Orgao


def exportar_csv(cabecalhos: list[str], linhas: list[list]) -> bytes:
    """Gera CSV UTF-8 com BOM e separador ponto-e-vírgula compatível com planilhas BR."""
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";", lineterminator="\n")
    escritor.writerow(cabecalhos)
    for linha in linhas:
        escritor.writerow(["" if v is None else str(v) for v in linha])
    return buffer.getvalue().encode("utf-8-sig")


def _nome_coluna_excel(indice: int) -> str:
    resultado = []
    n = indice
    while n > 0:
        n, resto = divmod(n - 1, 26)
        resultado.append(chr(65 + resto))
    return "".join(reversed(resultado))


def _sanitizar_nome_aba(nome: str, usados: set[str]) -> str:
    limpo = "".join(" " if c in "[]:*?/\\" else c for c in str(nome or "Dados")).strip() or "Dados"
    base = limpo[:28]
    candidato = limpo[:31]
    sufixo = 1
    while candidato in usados:
        candidato = f"{base}_{sufixo}"[:31]
        sufixo += 1
    usados.add(candidato)
    return candidato


def _construir_sheet_xml(cabecalhos: list[str], linhas: list[list]) -> str:
    partes = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        "<sheetData>",
    ]
    todas = [cabecalhos, *linhas]
    for idx_linha, linha in enumerate(todas, start=1):
        partes.append(f'<row r="{idx_linha}">')
        for idx_col, valor in enumerate(linha, start=1):
            ref = f"{_nome_coluna_excel(idx_col)}{idx_linha}"
            if isinstance(valor, int | float) and not isinstance(valor, bool):
                partes.append(f'<c r="{ref}" t="n"><v>{valor}</v></c>')
            else:
                texto = escape("" if valor is None else str(valor))
                partes.append(f'<c r="{ref}" t="inlineStr"><is><t>{texto}</t></is></c>')
        partes.append("</row>")
    partes.append("</sheetData></worksheet>")
    return "".join(partes)


def exportar_xlsx(abas: list[tuple[str, list[str], list[list]]]) -> bytes:
    """Gera pacote OOXML XLSX válido com múltiplas abas sem dependências externas (RF-REL-02)."""
    buf = io.BytesIO()
    usados: set[str] = set()
    nomes_abas = [_sanitizar_nome_aba(titulo, usados) for titulo, _c, _l in abas]

    overrides = "".join(
        f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        for i in range(1, len(abas) + 1)
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        f"{overrides}"
        "</Types>"
    )
    rels_raiz = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )
    sheets_xml = "".join(
        f'<sheet name="{escape(nome)}" sheetId="{i}" r:id="rId{i}"/>'
        for i, nome in enumerate(nomes_abas, start=1)
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{sheets_xml}</sheets>"
        "</workbook>"
    )
    rels_wb = "".join(
        f'<Relationship Id="rId{i}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        f'Target="worksheets/sheet{i}.xml"/>'
        for i in range(1, len(abas) + 1)
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f"{rels_wb}"
        '<Relationship Id="rIdStyles" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        "</Relationships>"
    )
    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
        '<borders count="1"><border/></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
        "</styleSheet>"
    )

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zf.writestr("_rels/.rels", rels_raiz.encode("utf-8"))
        zf.writestr("xl/workbook.xml", workbook_xml.encode("utf-8"))
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels.encode("utf-8"))
        zf.writestr("xl/styles.xml", styles_xml.encode("utf-8"))
        for idx, (_titulo, cabecalhos, linhas) in enumerate(abas, start=1):
            zf.writestr(
                f"xl/worksheets/sheet{idx}.xml", _construir_sheet_xml(cabecalhos, linhas).encode("utf-8")
            )

    return buf.getvalue()


def _paragrafo_docx(texto: str, *, negrito: bool = False, tamanho_pt: int = 11) -> str:
    rpr = f'<w:rPr>{"<w:b/>" if negrito else ""}<w:sz w:val="{tamanho_pt * 2}"/></w:rPr>'
    return f'<w:p><w:r>{rpr}<w:t xml:space="preserve">{escape(texto)}</w:t></w:r></w:p>'


def _tabela_docx(cabecalhos: list[str], linhas: list[list]) -> str:
    linhas_xml = []
    todas = [cabecalhos, *linhas]
    for idx, linha in enumerate(todas):
        celulas = []
        for valor in linha:
            txt = escape("" if valor is None else str(valor))
            rpr = "<w:rPr><w:b/></w:rPr>" if idx == 0 else ""
            celulas.append(f'<w:tc><w:p><w:r>{rpr}<w:t xml:space="preserve">{txt}</w:t></w:r></w:p></w:tc>')
        linhas_xml.append(f"<w:tr>{''.join(celulas)}</w:tr>")
    return (
        "<w:tbl>"
        "<w:tblPr><w:tblBorders>"
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CCCCCC"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="EEEEEE"/>'
        "</w:tblBorders></w:tblPr>"
        f"{''.join(linhas_xml)}</w:tbl>"
    )


def exportar_docx(titulo: str, subtitulo: str, secoes: list[dict]) -> bytes:
    """Gera pacote OOXML DOCX válido para relatórios e documento anual da ouvidoria (RF-REL-02)."""
    blocos = [
        _paragrafo_docx(titulo, negrito=True, tamanho_pt=16),
        _paragrafo_docx(subtitulo, negrito=False, tamanho_pt=10),
    ]
    for secao in secoes:
        blocos.append(_paragrafo_docx(secao["titulo"], negrito=True, tamanho_pt=13))
        for p in secao.get("paragrafos") or ():
            blocos.append(_paragrafo_docx(p, negrito=False, tamanho_pt=11))
        if secao.get("cabecalhos") and secao.get("linhas"):
            blocos.append(_tabela_docx(secao["cabecalhos"], secao["linhas"]))

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(blocos)}<w:sectPr/></w:body>"
        "</w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels_raiz = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types.encode("utf-8"))
        zf.writestr("_rels/.rels", rels_raiz.encode("utf-8"))
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))
    return buf.getvalue()


def _escapar_pdf_texto(texto: str) -> bytes:
    dados = texto.encode("cp1252", errors="replace")
    saida = bytearray()
    for byte in dados:
        if byte in (40, 41, 92):  # (, ), \
            saida.append(92)
        saida.append(byte)
    return bytes(saida)


def exportar_pdf(titulo: str, subtitulo: str, secoes: list[dict]) -> bytes:
    """Gera arquivo PDF 1.4 multipágina legível em UTF-8/WinAnsi sem binários externos (RF-REL-02, 04)."""
    linhas_render: list[tuple[str, str, int]] = []
    for bloco in textwrap.wrap(titulo, width=78) or [titulo]:
        linhas_render.append(("F2", bloco, 14))
    for bloco in textwrap.wrap(subtitulo, width=92) or [subtitulo]:
        linhas_render.append(("F1", bloco, 10))
    linhas_render.append(("F1", "", 10))

    for secao in secoes:
        linhas_render.append(("F2", secao["titulo"], 12))
        for paragrafo in secao.get("paragrafos") or ():
            for trecho in textwrap.wrap(paragrafo, width=92) or [""]:
                linhas_render.append(("F1", trecho, 10))
        cabecalhos = secao.get("cabecalhos") or []
        if cabecalhos:
            linha_cab = " | ".join(str(c) for c in cabecalhos)
            linhas_render.append(("F2", linha_cab[:95], 9))
            for row in secao.get("linhas") or ():
                txt_row = " | ".join("" if v is None else str(v) for v in row)
                for trecho in textwrap.wrap(txt_row, width=95) or [""]:
                    linhas_render.append(("F1", trecho, 9))
        linhas_render.append(("F1", "", 10))

    paginas_streams: list[bytes] = []
    y = 790
    comandos: list[bytes] = []
    for fonte, texto, tamanho in linhas_render:
        salto = tamanho + 5
        if y - salto < 55:
            paginas_streams.append(b"\n".join(comandos))
            comandos = []
            y = 790
        if texto:
            esc = _escapar_pdf_texto(texto)
            comandos.append(
                b"BT /"
                + fonte.encode("ascii")
                + f" {tamanho} Tf 45 {y} Td (".encode("ascii")
                + esc
                + b") Tj ET"
            )
        y -= salto
    if comandos or not paginas_streams:
        paginas_streams.append(b"\n".join(comandos))

    objetos: dict[int, bytes] = {}
    objetos[3] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    objetos[4] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"

    page_ids: list[int] = []
    prox_id = 5
    for stream_bytes in paginas_streams:
        content_id = prox_id
        page_id = prox_id + 1
        prox_id += 2
        objetos[content_id] = (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii") + stream_bytes + b"\nendstream"
        )
        objetos[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        page_ids.append(page_id)

    kids_str = " ".join(f"{pid} 0 R" for pid in page_ids)
    objetos[2] = f"<< /Type /Pages /Count {len(page_ids)} /Kids [{kids_str}] >>".encode("ascii")
    objetos[1] = b"<< /Type /Catalog /Pages 2 0 R >>"

    saida = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: dict[int, int] = {}
    total_objs = max(objetos)
    for obj_id in range(1, total_objs + 1):
        offsets[obj_id] = len(saida)
        saida.extend(f"{obj_id} 0 obj\n".encode("ascii"))
        saida.extend(objetos[obj_id])
        saida.extend(b"\nendobj\n")

    xref_pos = len(saida)
    saida.extend(f"xref\n0 {total_objs + 1}\n0000000000 65535 f \n".encode("ascii"))
    for obj_id in range(1, total_objs + 1):
        saida.extend(f"{offsets[obj_id]:010d} 00000 n \n".encode("ascii"))
    saida.extend(
        f"trailer\n<< /Size {total_objs + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(saida)


def exportar_auditoria_csv(orgao: Orgao, data_inicio=None, data_fim=None) -> bytes:
    """Exporta trilha imutável de auditoria do órgão para prestação de contas (E6 ADMIN_ORGAO)."""
    qs = Auditoria.todos_orgaos.filter(orgao=orgao).order_by("-criado_em", "-id")
    if data_inicio:
        qs = qs.filter(criado_em__date__gte=data_inicio)
    if data_fim:
        qs = qs.filter(criado_em__date__lte=data_fim)
    linhas = [
        [
            reg.id,
            reg.criado_em.isoformat(),
            reg.acao,
            reg.entidade,
            reg.entidade_id,
            reg.user_id or "",
            reg.ip or "",
        ]
        for reg in qs[:5000]
    ]
    return exportar_csv(["ID", "Data/Hora", "Ação", "Entidade", "ID Entidade", "ID Usuário", "IP"], linhas)


def exportar_base_completa_zip(orgao: Orgao) -> bytes:
    """Gera pacote estruturado da base completa do órgão para devolução contratual (URBAM 50)."""
    manifestacoes = list(
        Manifestacao.todos_orgaos.select_related("assunto").filter(orgao=orgao).order_by("id")
    )
    tramites = list(Tramite.todos_orgaos.select_related("manifestacao").filter(orgao=orgao).order_by("id"))
    encaminhamentos = list(
        Encaminhamento.todos_orgaos.select_related("manifestacao", "para_unidade")
        .filter(orgao=orgao)
        .order_by("id")
    )
    anexos = list(Anexo.todos_orgaos.select_related("manifestacao").filter(orgao=orgao).order_by("id"))

    manifesto = {
        "orgao_id": orgao.id,
        "orgao_slug": orgao.slug,
        "orgao_nome": orgao.nome,
        "gerado_em": timezone.now().isoformat(),
        "totais": {
            "manifestacoes": len(manifestacoes),
            "tramites": len(tramites),
            "encaminhamentos": len(encaminhamentos),
            "anexos": len(anexos),
        },
    }

    manif_csv = exportar_csv(
        ["ID", "Protocolo", "Fluxo", "Tipo", "Assunto", "Canal", "Status", "Prazo Final", "Criado em"],
        [
            [
                m.id,
                m.protocolo,
                m.fluxo,
                m.tipo,
                m.assunto.nome,
                m.canal,
                m.status,
                m.prazo_final.isoformat(),
                m.criado_em.isoformat(),
            ]
            for m in manifestacoes
        ],
    )
    tram_csv = exportar_csv(
        ["ID", "Protocolo", "Evento", "Visível ao Cidadão", "Texto", "Criado em"],
        [
            [t.id, t.manifestacao.protocolo, t.evento, t.visivel_cidadao, t.texto, t.criado_em.isoformat()]
            for t in tramites
        ],
    )
    enc_csv = exportar_csv(
        ["ID", "Protocolo", "Unidade Destino", "Situação", "Prazo Final", "Parecer Resultado"],
        [
            [
                e.id,
                e.manifestacao.protocolo,
                e.para_unidade.nome,
                e.situacao,
                e.prazo_final.isoformat(),
                e.parecer_resultado,
            ]
            for e in encaminhamentos
        ],
    )
    anexos_csv = exportar_csv(
        ["ID", "Protocolo", "Nome Original", "MIME", "Tamanho Bytes", "Storage Path"],
        [
            [
                a.id,
                a.manifestacao.protocolo,
                a.nome_original,
                a.mime_detectado,
                a.tamanho_bytes,
                a.storage_path,
            ]
            for a in anexos
        ],
    )
    audit_csv = exportar_auditoria_csv(orgao)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifesto.json", json.dumps(manifesto, ensure_ascii=False, indent=2).encode("utf-8"))
        zf.writestr("manifestacoes.csv", manif_csv)
        zf.writestr("tramites.csv", tram_csv)
        zf.writestr("encaminhamentos.csv", enc_csv)
        zf.writestr("anexos_inventario.csv", anexos_csv)
        zf.writestr("auditoria.csv", audit_csv)
    return buf.getvalue()
