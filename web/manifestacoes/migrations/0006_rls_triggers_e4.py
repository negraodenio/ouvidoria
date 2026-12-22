from django.db import migrations

SQL_AVANCAR = """
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.recursos_lai,
    public.alertas_prazo,
    public.jobs
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;

-- Políticas RLS para isolamento multi-órgão nas tabelas da E4 (RN-ACE-01)
ALTER TABLE public.recursos_lai ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.recursos_lai FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.recursos_lai
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.alertas_prazo ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.alertas_prazo FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.alertas_prazo
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.jobs
    FOR ALL
    USING (
        orgao_id IS NULL
        OR orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint)
    )
    WITH CHECK (
        orgao_id IS NULL
        OR orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint)
    );

-- Restrições estruturais críticas no banco (RF-PRZ-06, RN-REC-01, RN-REC-02)
ALTER TABLE public.manifestacoes
    ADD CONSTRAINT ck_manifestacoes_alerta_prazo_valido
    CHECK (alerta_prazo IN ('verde', 'amarelo', 'laranja', 'vermelho'));

ALTER TABLE public.recursos_lai
    ADD CONSTRAINT ck_recursos_lai_justificativa_obrigatoria
    CHECK (btrim(justificativa) <> '');

-- Auditoria das tabelas transacionais da E4 (RN-ACE-03)
CREATE TRIGGER trg_auditoria_recursos_lai
    AFTER INSERT OR UPDATE OR DELETE ON public.recursos_lai
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_alertas_prazo
    AFTER INSERT OR UPDATE OR DELETE ON public.alertas_prazo
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_auditoria_alertas_prazo ON public.alertas_prazo;
DROP TRIGGER IF EXISTS trg_auditoria_recursos_lai ON public.recursos_lai;

ALTER TABLE public.recursos_lai
    DROP CONSTRAINT IF EXISTS ck_recursos_lai_justificativa_obrigatoria;
ALTER TABLE public.manifestacoes
    DROP CONSTRAINT IF EXISTS ck_manifestacoes_alerta_prazo_valido;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.jobs;
ALTER TABLE public.jobs NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.jobs DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.alertas_prazo;
ALTER TABLE public.alertas_prazo NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.alertas_prazo DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.recursos_lai;
ALTER TABLE public.recursos_lai NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.recursos_lai DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("manifestacoes", "0005_prazos_recursos"),
        ("nucleo", "0004_configuracao_e4_prazos_recursos"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
