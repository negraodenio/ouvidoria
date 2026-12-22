from django.db import migrations

TABELAS_E3 = (
    "encaminhamentos",
    "acessos_encaminhamento",
    "respostas",
    "modelos_resposta",
    "mensagens_internas",
    "vinculos",
    "ciencias_manifestacao",
    "acessos_dados_pessoais",
    "versoes_pseudonimizadas",
)

SQL_AVANCAR = """
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.encaminhamentos,
    public.acessos_encaminhamento,
    public.respostas,
    public.modelos_resposta,
    public.mensagens_internas,
    public.vinculos,
    public.ciencias_manifestacao,
    public.acessos_dados_pessoais,
    public.versoes_pseudonimizadas
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;
REVOKE UPDATE, DELETE ON public.acessos_dados_pessoais FROM ouvidoria_app;

-- Políticas RLS para isolamento multi-órgão nas tabelas da E3 (RN-ACE-01)
ALTER TABLE public.encaminhamentos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.encaminhamentos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.encaminhamentos
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.acessos_encaminhamento ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.acessos_encaminhamento FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.acessos_encaminhamento
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.respostas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.respostas FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.respostas
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.modelos_resposta ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.modelos_resposta FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.modelos_resposta
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.mensagens_internas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.mensagens_internas FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.mensagens_internas
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.vinculos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vinculos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.vinculos
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.ciencias_manifestacao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ciencias_manifestacao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.ciencias_manifestacao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.acessos_dados_pessoais ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.acessos_dados_pessoais FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.acessos_dados_pessoais
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.versoes_pseudonimizadas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.versoes_pseudonimizadas FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.versoes_pseudonimizadas
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

-- Restrições estruturais críticas no banco (RN-ATE-01, RN-TRA-09, RN-ATE-12)
ALTER TABLE public.manifestacoes
    ADD CONSTRAINT ck_manifestacoes_status_valido
    CHECK (status IN (
        'aberta',
        'em_analise',
        'em_andamento',
        'pendente',
        'respondida',
        'em_recurso',
        'reaberta',
        'encerrada'
    ));

ALTER TABLE public.encaminhamentos
    ADD CONSTRAINT ck_encaminhamentos_despacho_obrigatorio
    CHECK (btrim(despacho) <> '');

ALTER TABLE public.acessos_dados_pessoais
    ADD CONSTRAINT ck_acessos_dados_pessoais_motivo_obrigatorio
    CHECK (btrim(motivo) <> '');

-- Trilha de revelação de dados pessoais estritamente somente inclusão (RN-ATE-12)
CREATE OR REPLACE FUNCTION public.manifestacoes_impedir_alteracao_acessos_dp()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'A tabela acessos_dados_pessoais é imutável (somente inclusão).';
END;
$$;

COMMENT ON FUNCTION public.manifestacoes_impedir_alteracao_acessos_dp() IS
    'Impede qualquer alteração ou exclusão na trilha de revelação sob demanda de dados pessoais (RN-ATE-12).';

CREATE TRIGGER trg_impedir_alteracao_acessos_dados_pessoais
    BEFORE UPDATE OR DELETE ON public.acessos_dados_pessoais
    FOR EACH ROW EXECUTE FUNCTION public.manifestacoes_impedir_alteracao_acessos_dp();

-- Auditoria das tabelas transacionais da E3 (RN-ACE-03)
CREATE TRIGGER trg_auditoria_encaminhamentos
    AFTER INSERT OR UPDATE OR DELETE ON public.encaminhamentos
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_respostas
    AFTER INSERT OR UPDATE OR DELETE ON public.respostas
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_modelos_resposta
    AFTER INSERT OR UPDATE OR DELETE ON public.modelos_resposta
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_mensagens_internas
    AFTER INSERT OR UPDATE OR DELETE ON public.mensagens_internas
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_vinculos
    AFTER INSERT OR UPDATE OR DELETE ON public.vinculos
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_acessos_dados_pessoais
    AFTER INSERT OR UPDATE OR DELETE ON public.acessos_dados_pessoais
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_versoes_pseudonimizadas
    AFTER INSERT OR UPDATE OR DELETE ON public.versoes_pseudonimizadas
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_auditoria_versoes_pseudonimizadas ON public.versoes_pseudonimizadas;
DROP TRIGGER IF EXISTS trg_auditoria_acessos_dados_pessoais ON public.acessos_dados_pessoais;
DROP TRIGGER IF EXISTS trg_auditoria_vinculos ON public.vinculos;
DROP TRIGGER IF EXISTS trg_auditoria_mensagens_internas ON public.mensagens_internas;
DROP TRIGGER IF EXISTS trg_auditoria_modelos_resposta ON public.modelos_resposta;
DROP TRIGGER IF EXISTS trg_auditoria_respostas ON public.respostas;
DROP TRIGGER IF EXISTS trg_auditoria_encaminhamentos ON public.encaminhamentos;

DROP TRIGGER IF EXISTS trg_impedir_alteracao_acessos_dados_pessoais ON public.acessos_dados_pessoais;
DROP FUNCTION IF EXISTS public.manifestacoes_impedir_alteracao_acessos_dp();

ALTER TABLE public.acessos_dados_pessoais
    DROP CONSTRAINT IF EXISTS ck_acessos_dados_pessoais_motivo_obrigatorio;
ALTER TABLE public.encaminhamentos
    DROP CONSTRAINT IF EXISTS ck_encaminhamentos_despacho_obrigatorio;
ALTER TABLE public.manifestacoes
    DROP CONSTRAINT IF EXISTS ck_manifestacoes_status_valido;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.versoes_pseudonimizadas;
ALTER TABLE public.versoes_pseudonimizadas NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.versoes_pseudonimizadas DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.acessos_dados_pessoais;
ALTER TABLE public.acessos_dados_pessoais NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.acessos_dados_pessoais DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.ciencias_manifestacao;
ALTER TABLE public.ciencias_manifestacao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.ciencias_manifestacao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.vinculos;
ALTER TABLE public.vinculos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.vinculos DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.mensagens_internas;
ALTER TABLE public.mensagens_internas NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.mensagens_internas DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.modelos_resposta;
ALTER TABLE public.modelos_resposta NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.modelos_resposta DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.respostas;
ALTER TABLE public.respostas NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.respostas DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.acessos_encaminhamento;
ALTER TABLE public.acessos_encaminhamento NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.acessos_encaminhamento DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.encaminhamentos;
ALTER TABLE public.encaminhamentos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.encaminhamentos DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("manifestacoes", "0003_tramitacao_atendimento"),
        ("nucleo", "0003_configuracao_e3_tramitacao"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
