from django.db import migrations

SQL_AVANCAR = """
-- 1. RLS, constraints e auditoria nas tabelas da E9 (RN-ACE-01, RN-ACE-03)
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.lotes_importacao,
    public.linhas_importacao_recusadas,
    public.protocolos_devolucao_exclusao
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;

ALTER TABLE public.lotes_importacao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.lotes_importacao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.lotes_importacao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.linhas_importacao_recusadas ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.linhas_importacao_recusadas FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.linhas_importacao_recusadas
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.protocolos_devolucao_exclusao ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.protocolos_devolucao_exclusao FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.protocolos_devolucao_exclusao
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.lotes_importacao
    ADD CONSTRAINT ck_lotes_importacao_arquivo_obrigatorio
    CHECK (btrim(arquivo_nome) <> '');

CREATE TRIGGER trg_auditoria_lotes_importacao
    AFTER INSERT OR UPDATE OR DELETE ON public.lotes_importacao
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_protocolos_devolucao_exclusao
    AFTER INSERT OR UPDATE OR DELETE ON public.protocolos_devolucao_exclusao
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

-- 2. Atualiza trigger de tramites para permitir exclusão apenas via encerramento contratual comprovado
CREATE OR REPLACE FUNCTION public.manifestacoes_impedir_alteracao_tramites()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE'
       AND current_setting('app.exclusao_contratual_orgao_id', true) = OLD.orgao_id::text THEN
        RETURN OLD;
    END IF;
    RAISE EXCEPTION 'A tabela tramites é imutável (somente inclusão).';
END;
$$;

COMMENT ON FUNCTION public.manifestacoes_impedir_alteracao_tramites() IS
    'Impede alteração ou exclusão comum em tramites; libera DELETE apenas em exclusão contratual comprovada (RNF-CON-04, RN-MIG-03).';

-- 3. Função segura para exclusão contratual comprovada do órgão (RN-MIG-03)
CREATE OR REPLACE FUNCTION public.migracao_excluir_dados_orgao(
    p_orgao_id bigint,
    p_protocolo_id bigint
)
RETURNS TABLE(manifestacoes_excluidas integer, solicitantes_excluidos integer)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_manif_count integer := 0;
    v_solic_count integer := 0;
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM public.protocolos_devolucao_exclusao
        WHERE id = p_protocolo_id
          AND orgao_id = p_orgao_id
          AND exportacao_confirmada_em IS NOT NULL
          AND exclusao_executada_em IS NULL
    ) THEN
        RAISE EXCEPTION 'Exclusão bloqueada: exportação prévia não confirmada ou protocolo inválido.';
    END IF;

    PERFORM set_config('app.exclusao_contratual_orgao_id', p_orgao_id::text, true);

    SELECT count(*)::integer INTO v_manif_count
    FROM public.manifestacoes WHERE orgao_id = p_orgao_id;

    SELECT count(*)::integer INTO v_solic_count
    FROM public.solicitantes WHERE orgao_id = p_orgao_id;

    DELETE FROM public.pesquisas_satisfacao WHERE orgao_id = p_orgao_id;
    DELETE FROM public.tentativas_notificacao WHERE orgao_id = p_orgao_id;
    DELETE FROM public.notificacoes WHERE orgao_id = p_orgao_id;
    DELETE FROM public.templates_notificacao WHERE orgao_id = p_orgao_id;
    DELETE FROM public.paineis_salvos WHERE orgao_id = p_orgao_id;
    DELETE FROM public.alertas_prazo WHERE orgao_id = p_orgao_id;

    UPDATE public.recursos_lai SET recurso_anterior_id = NULL WHERE orgao_id = p_orgao_id;
    DELETE FROM public.recursos_lai WHERE orgao_id = p_orgao_id;

    DELETE FROM public.acessos_dados_pessoais WHERE orgao_id = p_orgao_id;
    DELETE FROM public.ciencias_manifestacao WHERE orgao_id = p_orgao_id;
    DELETE FROM public.versoes_pseudonimizadas WHERE orgao_id = p_orgao_id;
    DELETE FROM public.vinculos WHERE orgao_id = p_orgao_id;
    DELETE FROM public.mensagens_internas WHERE orgao_id = p_orgao_id;
    DELETE FROM public.acessos_encaminhamento WHERE orgao_id = p_orgao_id;
    DELETE FROM public.respostas WHERE orgao_id = p_orgao_id;
    DELETE FROM public.anexos WHERE orgao_id = p_orgao_id;
    DELETE FROM public.uploads_assinados WHERE orgao_id = p_orgao_id;
    DELETE FROM public.valor_campo WHERE orgao_id = p_orgao_id;
    DELETE FROM public.tramites WHERE orgao_id = p_orgao_id;

    UPDATE public.encaminhamentos SET encaminhamento_origem_id = NULL WHERE orgao_id = p_orgao_id;
    DELETE FROM public.encaminhamentos WHERE orgao_id = p_orgao_id;

    UPDATE public.manifestacoes SET manifestacao_principal_id = NULL WHERE orgao_id = p_orgao_id;
    DELETE FROM public.manifestacoes WHERE orgao_id = p_orgao_id;

    DELETE FROM public.solicitante_contatos WHERE orgao_id = p_orgao_id;
    DELETE FROM public.solicitantes WHERE orgao_id = p_orgao_id;
    DELETE FROM public.linhas_importacao_recusadas WHERE orgao_id = p_orgao_id;
    DELETE FROM public.lotes_importacao WHERE orgao_id = p_orgao_id;
    DELETE FROM public.jobs WHERE orgao_id = p_orgao_id;
    DELETE FROM public.sequencias_protocolo WHERE orgao_id = p_orgao_id;

    PERFORM set_config('app.exclusao_contratual_orgao_id', '', true);

    RETURN QUERY SELECT v_manif_count, v_solic_count;
END;
$$;

COMMENT ON FUNCTION public.migracao_excluir_dados_orgao(bigint, bigint) IS
    'Executa exclusão definitiva e comprovada dos dados operacionais do órgão mediante protocolo com exportação confirmada (RN-MIG-03).';

REVOKE ALL ON FUNCTION public.migracao_excluir_dados_orgao(bigint, bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.migracao_excluir_dados_orgao(bigint, bigint) TO ouvidoria_app;
"""

SQL_REVERTER = """
DROP FUNCTION IF EXISTS public.migracao_excluir_dados_orgao(bigint, bigint);

CREATE OR REPLACE FUNCTION public.manifestacoes_impedir_alteracao_tramites()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'A tabela tramites é imutável (somente inclusão).';
END;
$$;

COMMENT ON FUNCTION public.manifestacoes_impedir_alteracao_tramites() IS
    'Impede qualquer atualização ou exclusão na trilha histórica de trâmites.';

DROP TRIGGER IF EXISTS trg_auditoria_protocolos_devolucao_exclusao ON public.protocolos_devolucao_exclusao;
DROP TRIGGER IF EXISTS trg_auditoria_lotes_importacao ON public.lotes_importacao;
ALTER TABLE public.lotes_importacao DROP CONSTRAINT IF EXISTS ck_lotes_importacao_arquivo_obrigatorio;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.protocolos_devolucao_exclusao;
ALTER TABLE public.protocolos_devolucao_exclusao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.protocolos_devolucao_exclusao DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.linhas_importacao_recusadas;
ALTER TABLE public.linhas_importacao_recusadas NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.linhas_importacao_recusadas DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.lotes_importacao;
ALTER TABLE public.lotes_importacao NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.lotes_importacao DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("migracao", "0001_initial"),
        ("manifestacoes", "0007_criado_em_default_now"),
        ("nucleo", "0006_configuracao_e9_retencao"),
        ("notificacoes", "0002_rls_triggers_notificacoes"),
        ("relatorios", "0002_camada_analitica_e_rls"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
