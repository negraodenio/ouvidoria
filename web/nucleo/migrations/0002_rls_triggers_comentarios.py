from django.db import migrations

SQL_AVANCAR = """
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ouvidoria_app') THEN
        CREATE ROLE ouvidoria_app NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
    IF current_user <> 'ouvidoria_app' THEN
        EXECUTE format('GRANT ouvidoria_app TO %I', current_user);
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO ouvidoria_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO ouvidoria_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;
REVOKE UPDATE, DELETE ON public.auditoria FROM ouvidoria_app;

CREATE OR REPLACE FUNCTION public.nucleo_auditar_alteracao()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_antes jsonb := NULL;
    v_depois jsonb := NULL;
    v_linha jsonb;
    v_orgao_id bigint;
    v_user_id integer;
    v_ip inet;
    v_entidade_id text;
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_depois := to_jsonb(NEW);
        v_linha := v_depois;
    ELSIF TG_OP = 'UPDATE' THEN
        v_antes := to_jsonb(OLD);
        v_depois := to_jsonb(NEW);
        v_linha := v_depois;
    ELSE
        v_antes := to_jsonb(OLD);
        v_linha := v_antes;
    END IF;

    v_entidade_id := COALESCE(v_linha->>'id', v_linha->>'codigo_ibge', v_linha->>'sigla', '');

    IF TG_TABLE_NAME = 'orgaos' THEN
        v_orgao_id := NULLIF(v_linha->>'id', '')::bigint;
    ELSIF v_linha ? 'orgao_id' THEN
        v_orgao_id := NULLIF(v_linha->>'orgao_id', '')::bigint;
    ELSE
        v_orgao_id := NULLIF(current_setting('app.orgao_id', true), '')::bigint;
    END IF;

    v_user_id := NULLIF(current_setting('app.user_id', true), '')::integer;
    v_ip := NULLIF(current_setting('app.ip', true), '')::inet;

    INSERT INTO public.auditoria (
        orgao_id, user_id, acao, entidade, entidade_id, antes, depois, ip, criado_em
    ) VALUES (
        v_orgao_id, v_user_id, TG_OP, TG_TABLE_NAME, v_entidade_id, v_antes, v_depois, v_ip, NOW()
    );
    RETURN NULL;
END;
$$;

COMMENT ON FUNCTION public.nucleo_auditar_alteracao() IS
    'Trigger de auditoria que grava usuário, IP, antes e depois de toda alteração de cadastro.';

CREATE OR REPLACE FUNCTION public.nucleo_impedir_alteracao_auditoria()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'A tabela auditoria é imutável (somente inclusão).';
END;
$$;

COMMENT ON FUNCTION public.nucleo_impedir_alteracao_auditoria() IS
    'Impede qualquer alteração ou exclusão na tabela imutável de auditoria.';

CREATE OR REPLACE FUNCTION public.nucleo_impedir_edicao_registro_imutavel()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'Registro imutável: o conteúdo original não pode ser editado após o registro; registre uma nota ou reclassificação.';
END;
$$;

COMMENT ON FUNCTION public.nucleo_impedir_edicao_registro_imutavel() IS
    'Bloqueia alteração direta de conteúdo original após o registro formal (RN-CFG-03).';

CREATE OR REPLACE FUNCTION public.nucleo_registrar_tentativa_cruzada(
    p_orgao_id bigint,
    p_user_id integer,
    p_entidade text,
    p_entidade_id text,
    p_ip inet
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.auditoria (
        orgao_id, user_id, acao, entidade, entidade_id, antes, depois, ip, criado_em
    ) VALUES (
        p_orgao_id, p_user_id, 'ACESSO_NEGADO', p_entidade, p_entidade_id, NULL, NULL, p_ip, NOW()
    );
END;
$$;

COMMENT ON FUNCTION public.nucleo_registrar_tentativa_cruzada(bigint, integer, text, text, inet) IS
    'Registra tentativa de acesso cruzado entre órgãos como ACESSO_NEGADO na auditoria.';

REVOKE ALL ON FUNCTION public.nucleo_registrar_tentativa_cruzada(bigint, integer, text, text, inet) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.nucleo_registrar_tentativa_cruzada(bigint, integer, text, text, inet) TO ouvidoria_app;

-- Políticas RLS para isolamento multi-órgão (RN-ACE-01)
ALTER TABLE public.orgaos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orgaos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.orgaos
    FOR ALL
    USING (id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.orgao_configuracao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.orgao_configuracao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.orgao_configuracao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.status_exibicao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.status_exibicao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.status_exibicao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.unidades ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.unidades FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.unidades
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.assuntos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.assuntos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.assuntos
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.formulario_campos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.formulario_campos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.formulario_campos
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.formulario_campo_opcoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.formulario_campo_opcoes FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.formulario_campo_opcoes
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.regioes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.regioes FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.regioes
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.lotacoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lotacoes FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.lotacoes
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.feriados ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.feriados FORCE ROW LEVEL SECURITY;
CREATE POLICY p_leitura_feriado ON public.feriados
    FOR SELECT
    USING (orgao_id IS NULL OR orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));
CREATE POLICY p_insercao_feriado ON public.feriados
    FOR INSERT
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));
CREATE POLICY p_edicao_feriado ON public.feriados
    FOR UPDATE
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));
CREATE POLICY p_exclusao_feriado ON public.feriados
    FOR DELETE
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.auditoria ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.auditoria FORCE ROW LEVEL SECURITY;
CREATE POLICY p_leitura_auditoria ON public.auditoria
    FOR SELECT
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));
CREATE POLICY p_insercao_auditoria ON public.auditoria
    FOR INSERT
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

-- Triggers de auditoria e imutabilidade (RN-ACE-03)
CREATE TRIGGER trg_auditoria_orgaos
    AFTER INSERT OR UPDATE OR DELETE ON public.orgaos
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_orgao_configuracao
    AFTER INSERT OR UPDATE OR DELETE ON public.orgao_configuracao
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_status_exibicao
    AFTER INSERT OR UPDATE OR DELETE ON public.status_exibicao
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_unidades
    AFTER INSERT OR UPDATE OR DELETE ON public.unidades
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_assuntos
    AFTER INSERT OR UPDATE OR DELETE ON public.assuntos
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_formulario_campos
    AFTER INSERT OR UPDATE OR DELETE ON public.formulario_campos
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_formulario_campo_opcoes
    AFTER INSERT OR UPDATE OR DELETE ON public.formulario_campo_opcoes
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_feriados
    AFTER INSERT OR UPDATE OR DELETE ON public.feriados
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_regioes
    AFTER INSERT OR UPDATE OR DELETE ON public.regioes
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_pessoas
    AFTER INSERT OR UPDATE OR DELETE ON public.pessoas
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_lotacoes
    AFTER INSERT OR UPDATE OR DELETE ON public.lotacoes
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_impedir_alteracao_auditoria
    BEFORE UPDATE OR DELETE ON public.auditoria
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_impedir_alteracao_auditoria();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_impedir_alteracao_auditoria ON public.auditoria;
DROP TRIGGER IF EXISTS trg_auditoria_lotacoes ON public.lotacoes;
DROP TRIGGER IF EXISTS trg_auditoria_pessoas ON public.pessoas;
DROP TRIGGER IF EXISTS trg_auditoria_regioes ON public.regioes;
DROP TRIGGER IF EXISTS trg_auditoria_feriados ON public.feriados;
DROP TRIGGER IF EXISTS trg_auditoria_formulario_campo_opcoes ON public.formulario_campo_opcoes;
DROP TRIGGER IF EXISTS trg_auditoria_formulario_campos ON public.formulario_campos;
DROP TRIGGER IF EXISTS trg_auditoria_assuntos ON public.assuntos;
DROP TRIGGER IF EXISTS trg_auditoria_unidades ON public.unidades;
DROP TRIGGER IF EXISTS trg_auditoria_status_exibicao ON public.status_exibicao;
DROP TRIGGER IF EXISTS trg_auditoria_orgao_configuracao ON public.orgao_configuracao;
DROP TRIGGER IF EXISTS trg_auditoria_orgaos ON public.orgaos;

DROP POLICY IF EXISTS p_insercao_auditoria ON public.auditoria;
DROP POLICY IF EXISTS p_leitura_auditoria ON public.auditoria;
ALTER TABLE public.auditoria NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.auditoria DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_exclusao_feriado ON public.feriados;
DROP POLICY IF EXISTS p_edicao_feriado ON public.feriados;
DROP POLICY IF EXISTS p_insercao_feriado ON public.feriados;
DROP POLICY IF EXISTS p_leitura_feriado ON public.feriados;
ALTER TABLE public.feriados NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.feriados DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.lotacoes;
ALTER TABLE public.lotacoes NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.lotacoes DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.regioes;
ALTER TABLE public.regioes NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.regioes DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.formulario_campo_opcoes;
ALTER TABLE public.formulario_campo_opcoes NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.formulario_campo_opcoes DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.formulario_campos;
ALTER TABLE public.formulario_campos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.formulario_campos DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.assuntos;
ALTER TABLE public.assuntos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.assuntos DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.unidades;
ALTER TABLE public.unidades NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.unidades DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.status_exibicao;
ALTER TABLE public.status_exibicao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.status_exibicao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.orgao_configuracao;
ALTER TABLE public.orgao_configuracao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.orgao_configuracao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.orgaos;
ALTER TABLE public.orgaos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.orgaos DISABLE ROW LEVEL SECURITY;

DROP FUNCTION IF EXISTS public.nucleo_registrar_tentativa_cruzada(bigint, integer, text, text, inet);
DROP FUNCTION IF EXISTS public.nucleo_impedir_edicao_registro_imutavel();
DROP FUNCTION IF EXISTS public.nucleo_impedir_alteracao_auditoria();
DROP FUNCTION IF EXISTS public.nucleo_auditar_alteracao();
"""


class Migration(migrations.Migration):
    dependencies = [
        ("nucleo", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
