from django.db import migrations

SQL_AVANCAR = """
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.templates_notificacao,
    public.notificacoes,
    public.tentativas_notificacao,
    public.pesquisas_satisfacao
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;

-- Políticas RLS para isolamento multi-órgão nas tabelas da E5 (RN-ACE-01)
ALTER TABLE public.templates_notificacao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.templates_notificacao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.templates_notificacao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.notificacoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.notificacoes FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.notificacoes
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.tentativas_notificacao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tentativas_notificacao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.tentativas_notificacao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.pesquisas_satisfacao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.pesquisas_satisfacao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.pesquisas_satisfacao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

-- Restrições estruturais críticas no banco (RNF-NOT-02, RF-NOT-04)
ALTER TABLE public.notificacoes
    ADD CONSTRAINT ck_notificacoes_max_tentativas
    CHECK (max_tentativas >= 1);

ALTER TABLE public.pesquisas_satisfacao
    ADD CONSTRAINT ck_pesquisas_nota_1_a_5
    CHECK (nota IS NULL OR (nota >= 1 AND nota <= 5));

-- Auditoria das tabelas transacionais e de configuração da E5 (RN-ACE-03)
CREATE TRIGGER trg_auditoria_templates_notificacao
    AFTER INSERT OR UPDATE OR DELETE ON public.templates_notificacao
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_notificacoes
    AFTER INSERT OR UPDATE OR DELETE ON public.notificacoes
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_pesquisas_satisfacao
    AFTER INSERT OR UPDATE OR DELETE ON public.pesquisas_satisfacao
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_auditoria_pesquisas_satisfacao ON public.pesquisas_satisfacao;
DROP TRIGGER IF EXISTS trg_auditoria_notificacoes ON public.notificacoes;
DROP TRIGGER IF EXISTS trg_auditoria_templates_notificacao ON public.templates_notificacao;

ALTER TABLE public.pesquisas_satisfacao
    DROP CONSTRAINT IF EXISTS ck_pesquisas_nota_1_a_5;
ALTER TABLE public.notificacoes
    DROP CONSTRAINT IF EXISTS ck_notificacoes_max_tentativas;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.pesquisas_satisfacao;
ALTER TABLE public.pesquisas_satisfacao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.pesquisas_satisfacao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.tentativas_notificacao;
ALTER TABLE public.tentativas_notificacao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.tentativas_notificacao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.notificacoes;
ALTER TABLE public.notificacoes NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.notificacoes DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.templates_notificacao;
ALTER TABLE public.templates_notificacao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.templates_notificacao DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("notificacoes", "0001_initial"),
        ("nucleo", "0005_configuracao_e5_notificacoes"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
