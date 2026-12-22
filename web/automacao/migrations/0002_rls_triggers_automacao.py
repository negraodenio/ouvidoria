from django.db import migrations

SQL_AVANCAR = """
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.regras_automacao,
    public.execucoes_regras,
    public.reiteracoes_manifestacao
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;

ALTER TABLE public.regras_automacao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.regras_automacao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.regras_automacao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.execucoes_regras ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.execucoes_regras FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.execucoes_regras
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.reiteracoes_manifestacao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reiteracoes_manifestacao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.reiteracoes_manifestacao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.regras_automacao
    ADD CONSTRAINT ck_regras_automacao_acao_segura
    CHECK (acao IN ('encaminhar', 'avisar', 'escalar', 'enviar_comissao', 'encerrar_sem_retorno'));

CREATE TRIGGER trg_auditoria_regras_automacao
    AFTER INSERT OR UPDATE OR DELETE ON public.regras_automacao
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_auditoria_regras_automacao ON public.regras_automacao;
ALTER TABLE public.regras_automacao
    DROP CONSTRAINT IF EXISTS ck_regras_automacao_acao_segura;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.reiteracoes_manifestacao;
ALTER TABLE public.reiteracoes_manifestacao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.reiteracoes_manifestacao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.execucoes_regras;
ALTER TABLE public.execucoes_regras NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.execucoes_regras DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.regras_automacao;
ALTER TABLE public.regras_automacao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.regras_automacao DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("automacao", "0001_initial"),
        ("nucleo", "0006_configuracao_e9_retencao"),
        ("manifestacoes", "0007_criado_em_default_now"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
