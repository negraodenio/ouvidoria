from django.db import migrations

SQL_AVANCAR = """
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.apoios_geograficos,
    public.alertas_crise_territorial,
    public.rotas_regionais,
    public.boletins_executivos,
    public.evidencias_resolucao
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;

ALTER TABLE public.apoios_geograficos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.apoios_geograficos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.apoios_geograficos
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.alertas_crise_territorial ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.alertas_crise_territorial FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.alertas_crise_territorial
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.rotas_regionais ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.rotas_regionais FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.rotas_regionais
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.boletins_executivos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.boletins_executivos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.boletins_executivos
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.evidencias_resolucao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.evidencias_resolucao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.evidencias_resolucao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.alertas_crise_territorial
    ADD CONSTRAINT ck_alertas_crise_criticidade_valida
    CHECK (criticidade IN ('atencao', 'alta', 'critica'));

ALTER TABLE public.alertas_crise_territorial
    ADD CONSTRAINT ck_alertas_crise_situacao_valida
    CHECK (situacao IN ('aberto', 'reconhecido', 'encerrado'));

ALTER TABLE public.evidencias_resolucao
    ADD CONSTRAINT ck_evidencias_resolucao_etapa_valida
    CHECK (tipo_etapa IN ('antes', 'depois'));

CREATE TRIGGER trg_auditoria_alertas_crise_territorial
    AFTER INSERT OR UPDATE OR DELETE ON public.alertas_crise_territorial
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_rotas_regionais
    AFTER INSERT OR UPDATE OR DELETE ON public.rotas_regionais
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_evidencias_resolucao
    AFTER INSERT OR UPDATE OR DELETE ON public.evidencias_resolucao
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_auditoria_evidencias_resolucao ON public.evidencias_resolucao;
DROP TRIGGER IF EXISTS trg_auditoria_rotas_regionais ON public.rotas_regionais;
DROP TRIGGER IF EXISTS trg_auditoria_alertas_crise_territorial ON public.alertas_crise_territorial;

ALTER TABLE public.evidencias_resolucao DROP CONSTRAINT IF EXISTS ck_evidencias_resolucao_etapa_valida;
ALTER TABLE public.alertas_crise_territorial DROP CONSTRAINT IF EXISTS ck_alertas_crise_situacao_valida;
ALTER TABLE public.alertas_crise_territorial DROP CONSTRAINT IF EXISTS ck_alertas_crise_criticidade_valida;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.evidencias_resolucao;
ALTER TABLE public.evidencias_resolucao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.evidencias_resolucao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.boletins_executivos;
ALTER TABLE public.boletins_executivos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.boletins_executivos DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.rotas_regionais;
ALTER TABLE public.rotas_regionais NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.rotas_regionais DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.alertas_crise_territorial;
ALTER TABLE public.alertas_crise_territorial NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.alertas_crise_territorial DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.apoios_geograficos;
ALTER TABLE public.apoios_geograficos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.apoios_geograficos DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("geointeligencia", "0001_initial"),
        ("nucleo", "0006_configuracao_e9_retencao"),
        ("manifestacoes", "0007_criado_em_default_now"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
