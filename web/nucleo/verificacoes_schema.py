from django.db import connection

EXCECOES_JSON_DECISAO_0006 = frozenset(
    {
        ("auditoria", "antes"),
        ("auditoria", "depois"),
        ("conversas_whatsapp", "contexto"),
    }
)

PREFIXOS_DJANGO_INTERNOS = ("auth_", "django_")
SCHEMAS_PROJETO = ("public", "analitico")


def _eh_tabela_interna_django(nome_tabela: str) -> bool:
    return nome_tabela.startswith(PREFIXOS_DJANGO_INTERNOS)


def listar_colunas_json_nao_autorizadas(incluir_temporarias: bool = False) -> list[str]:
    """Lista colunas JSON/JSONB fora das exceções registradas na decisão 0006 (RNF-DAD-01)."""
    filtro_schema = "table_schema = ANY(%s)"
    params: list[object] = [list(SCHEMAS_PROJETO)]
    if incluir_temporarias:
        filtro_schema = "(table_schema = ANY(%s) OR table_schema LIKE 'pg_temp%%')"

    sql = f"""
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE {filtro_schema}
          AND data_type IN ('json', 'jsonb')
        ORDER BY table_name, ordinal_position
    """
    infracoes: list[str] = []
    with connection.cursor() as cursor:
        cursor.execute(sql, params)
        for tabela, coluna in cursor.fetchall():
            if _eh_tabela_interna_django(tabela):
                continue
            if (tabela, coluna) not in EXCECOES_JSON_DECISAO_0006:
                infracoes.append(f"{tabela}.{coluna}")
    return infracoes


def listar_objetos_sem_comentario() -> list[str]:
    """Lista tabelas, colunas, views e funções do projeto sem comentário no Postgres (RNF-DAD-02)."""
    faltando: list[str] = []

    sql_relacoes = """
        SELECT n.nspname, c.relname, c.relkind, obj_description(c.oid, 'pg_class') AS comentario
        FROM pg_catalog.pg_class c
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = ANY(%s)
          AND c.relkind IN ('r', 'p', 'v', 'm')
        ORDER BY n.nspname, c.relname
    """
    sql_colunas = """
        SELECT c.relname, a.attname, col_description(c.oid, a.attnum) AS comentario
        FROM pg_catalog.pg_attribute a
        JOIN pg_catalog.pg_class c ON c.oid = a.attrelid
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = ANY(%s)
          AND c.relkind IN ('r', 'p', 'v', 'm')
          AND a.attnum > 0
          AND NOT a.attisdropped
        ORDER BY c.relname, a.attnum
    """
    sql_funcoes = """
        SELECT p.proname, obj_description(p.oid, 'pg_proc') AS comentario
        FROM pg_catalog.pg_proc p
        JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = ANY(%s)
          AND NOT EXISTS (
              SELECT 1 FROM pg_catalog.pg_depend d
              WHERE d.objid = p.oid AND d.deptype = 'e'
          )
        ORDER BY p.proname
    """

    with connection.cursor() as cursor:
        cursor.execute(sql_relacoes, [list(SCHEMAS_PROJETO)])
        for schema, nome, tipo, comentario in cursor.fetchall():
            if _eh_tabela_interna_django(nome):
                continue
            if not (comentario and comentario.strip()):
                rotulo = "view" if tipo in ("v", "m") else "tabela"
                prefixo = "" if schema == "public" else f"{schema}."
                faltando.append(f"{rotulo} {prefixo}{nome}")

        cursor.execute(sql_colunas, [list(SCHEMAS_PROJETO)])
        for tabela, coluna, comentario in cursor.fetchall():
            if _eh_tabela_interna_django(tabela):
                continue
            if not (comentario and comentario.strip()):
                faltando.append(f"coluna {tabela}.{coluna}")

        cursor.execute(sql_funcoes, [list(SCHEMAS_PROJETO)])
        for funcao, comentario in cursor.fetchall():
            if not (comentario and comentario.strip()):
                faltando.append(f"funcao {funcao}")

    return faltando


def coletar_metadados_glossario() -> dict:
    """Coleta metadados e comentários diretamente do pg_catalog para gerar o glossário."""
    sql_relacoes = """
        SELECT c.oid, n.nspname, c.relname, c.relkind, obj_description(c.oid, 'pg_class') AS comentario
        FROM pg_catalog.pg_class c
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = ANY(%s)
          AND c.relkind IN ('r', 'p', 'v', 'm')
        ORDER BY n.nspname, c.relname
    """
    sql_colunas = """
        SELECT
            a.attrelid,
            a.attname,
            pg_catalog.format_type(a.atttypid, a.atttypmod) AS tipo,
            a.attnotnull,
            col_description(a.attrelid, a.attnum) AS comentario
        FROM pg_catalog.pg_attribute a
        JOIN pg_catalog.pg_class c ON c.oid = a.attrelid
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = ANY(%s)
          AND c.relkind IN ('r', 'p', 'v', 'm')
          AND a.attnum > 0
          AND NOT a.attisdropped
        ORDER BY a.attrelid, a.attnum
    """
    sql_funcoes = """
        SELECT
            n.nspname,
            p.proname,
            pg_catalog.pg_get_function_identity_arguments(p.oid) AS argumentos,
            obj_description(p.oid, 'pg_proc') AS comentario
        FROM pg_catalog.pg_proc p
        JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = ANY(%s)
          AND NOT EXISTS (
              SELECT 1 FROM pg_catalog.pg_depend d
              WHERE d.objid = p.oid AND d.deptype = 'e'
          )
        ORDER BY n.nspname, p.proname
    """

    tabelas: list[dict] = []
    views: list[dict] = []
    funcoes: list[dict] = []
    colunas_por_oid: dict[int, list[dict]] = {}

    with connection.cursor() as cursor:
        cursor.execute(sql_colunas, [list(SCHEMAS_PROJETO)])
        for oid, coluna, tipo, obrigatorio, comentario in cursor.fetchall():
            colunas_por_oid.setdefault(oid, []).append(
                {
                    "nome": coluna,
                    "tipo": tipo,
                    "obrigatorio": bool(obrigatorio),
                    "comentario": comentario or "",
                }
            )

        cursor.execute(sql_relacoes, [list(SCHEMAS_PROJETO)])
        for oid, schema, nome, tipo, comentario in cursor.fetchall():
            if _eh_tabela_interna_django(nome):
                continue
            item = {
                "schema": schema,
                "nome": nome,
                "comentario": comentario or "",
                "colunas": colunas_por_oid.get(oid, []),
            }
            if tipo in ("v", "m"):
                views.append(item)
            else:
                tabelas.append(item)

        cursor.execute(sql_funcoes, [list(SCHEMAS_PROJETO)])
        for schema, nome, argumentos, comentario in cursor.fetchall():
            funcoes.append(
                {
                    "schema": schema,
                    "nome": nome,
                    "argumentos": argumentos or "",
                    "comentario": comentario or "",
                }
            )

    return {"tabelas": tabelas, "views": views, "funcoes": funcoes}
