from django.db import migrations

SQL_AVANCAR = """
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.ia_sugestoes
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;

ALTER TABLE public.ia_sugestoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ia_sugestoes FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.ia_sugestoes
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.ia_sugestoes
    ADD CONSTRAINT ck_ia_sugestoes_decisao_valida
    CHECK (decisao IN ('pendente', 'aceita', 'editada', 'rejeitada'));

CREATE TRIGGER trg_auditoria_ia_sugestoes
    AFTER INSERT OR UPDATE OR DELETE ON public.ia_sugestoes
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_auditoria_ia_sugestoes ON public.ia_sugestoes;
ALTER TABLE public.ia_sugestoes
    DROP CONSTRAINT IF EXISTS ck_ia_sugestoes_decisao_valida;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.ia_sugestoes;
ALTER TABLE public.ia_sugestoes NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.ia_sugestoes DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("ia", "0001_initial"),
        ("nucleo", "0006_configuracao_e9_retencao"),
        ("manifestacoes", "0007_criado_em_default_now"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
