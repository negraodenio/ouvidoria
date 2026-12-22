from django.db import migrations

SQL_AVANCAR = """
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.comissoes_apuracao,
    public.membros_comissao,
    public.apuracoes_denuncia,
    public.anexos_apuracao
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;

ALTER TABLE public.comissoes_apuracao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.comissoes_apuracao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.comissoes_apuracao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.membros_comissao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.membros_comissao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.membros_comissao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.apuracoes_denuncia ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.apuracoes_denuncia FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.apuracoes_denuncia
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.anexos_apuracao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.anexos_apuracao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.anexos_apuracao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.apuracoes_denuncia
    ADD CONSTRAINT ck_apuracao_criticidade_valida
    CHECK (criticidade IN ('baixa', 'media', 'alta', 'critica'));

ALTER TABLE public.apuracoes_denuncia
    ADD CONSTRAINT ck_apuracao_situacao_valida
    CHECK (situacao IN ('em_apuracao', 'aguardando_esclarecimentos', 'concluida'));

CREATE TRIGGER trg_auditoria_apuracoes_denuncia
    AFTER INSERT OR UPDATE OR DELETE ON public.apuracoes_denuncia
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_auditoria_apuracoes_denuncia ON public.apuracoes_denuncia;
ALTER TABLE public.apuracoes_denuncia
    DROP CONSTRAINT IF EXISTS ck_apuracao_situacao_valida;
ALTER TABLE public.apuracoes_denuncia
    DROP CONSTRAINT IF EXISTS ck_apuracao_criticidade_valida;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.anexos_apuracao;
ALTER TABLE public.anexos_apuracao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.anexos_apuracao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.apuracoes_denuncia;
ALTER TABLE public.apuracoes_denuncia NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.apuracoes_denuncia DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.membros_comissao;
ALTER TABLE public.membros_comissao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.membros_comissao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.comissoes_apuracao;
ALTER TABLE public.comissoes_apuracao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.comissoes_apuracao DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("denuncias", "0001_initial"),
        ("nucleo", "0006_configuracao_e9_retencao"),
        ("manifestacoes", "0007_criado_em_default_now"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
