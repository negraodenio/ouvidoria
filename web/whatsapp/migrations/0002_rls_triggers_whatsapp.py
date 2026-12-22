from django.db import migrations

SQL_AVANCAR = """
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.conversas_whatsapp,
    public.mensagens_whatsapp
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;

ALTER TABLE public.conversas_whatsapp ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.conversas_whatsapp FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.conversas_whatsapp
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.mensagens_whatsapp ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mensagens_whatsapp FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.mensagens_whatsapp
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.conversas_whatsapp
    ADD CONSTRAINT ck_conversas_whatsapp_telefone_obrigatorio
    CHECK (btrim(telefone) <> '');

CREATE TRIGGER trg_auditoria_conversas_whatsapp
    AFTER INSERT OR UPDATE OR DELETE ON public.conversas_whatsapp
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_auditoria_conversas_whatsapp ON public.conversas_whatsapp;
ALTER TABLE public.conversas_whatsapp
    DROP CONSTRAINT IF EXISTS ck_conversas_whatsapp_telefone_obrigatorio;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.mensagens_whatsapp;
ALTER TABLE public.mensagens_whatsapp NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.mensagens_whatsapp DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.conversas_whatsapp;
ALTER TABLE public.conversas_whatsapp NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.conversas_whatsapp DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("whatsapp", "0001_initial"),
        ("nucleo", "0006_configuracao_e9_retencao"),
        ("manifestacoes", "0007_criado_em_default_now"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
