from django.db import migrations

SQL_AVANCAR = """
GRANT SELECT, INSERT, UPDATE, DELETE ON
    public.termos_lgpd_versoes,
    public.solicitantes,
    public.solicitante_contatos,
    public.sequencias_protocolo,
    public.manifestacoes,
    public.valor_campo,
    public.tramites,
    public.anexos,
    public.uploads_assinados,
    public.limites_requisicao_ip
TO ouvidoria_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;
REVOKE UPDATE, DELETE ON public.tramites FROM ouvidoria_app;

-- Políticas RLS para isolamento multi-órgão nas tabelas de manifestações (RN-ACE-01)
ALTER TABLE public.termos_lgpd_versoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.termos_lgpd_versoes FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.termos_lgpd_versoes
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.solicitantes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.solicitantes FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.solicitantes
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.solicitante_contatos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.solicitante_contatos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.solicitante_contatos
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.sequencias_protocolo ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sequencias_protocolo FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.sequencias_protocolo
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.manifestacoes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.manifestacoes FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.manifestacoes
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.valor_campo ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.valor_campo FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.valor_campo
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.tramites ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.tramites FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.tramites
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.anexos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.anexos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.anexos
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.uploads_assinados ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.uploads_assinados FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.uploads_assinados
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

-- Geração atômica de protocolo por órgão e ano (RF-POR-01)
CREATE OR REPLACE FUNCTION public.manifestacoes_gerar_protocolo(
    p_orgao_id bigint,
    p_ano smallint
)
RETURNS text
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_seq integer;
BEGIN
    INSERT INTO public.sequencias_protocolo (orgao_id, ano, ultimo_numero)
    VALUES (p_orgao_id, p_ano, 1)
    ON CONFLICT (orgao_id, ano)
    DO UPDATE SET ultimo_numero = public.sequencias_protocolo.ultimo_numero + 1
    RETURNING ultimo_numero INTO v_seq;

    RETURN p_ano::text || lpad(v_seq::text, 6, '0');
END;
$$;

COMMENT ON FUNCTION public.manifestacoes_gerar_protocolo(bigint, smallint) IS
    'Gera protocolo único atômico no formato AAAA + 6 dígitos por órgão e ano (RF-POR-01).';

REVOKE ALL ON FUNCTION public.manifestacoes_gerar_protocolo(bigint, smallint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.manifestacoes_gerar_protocolo(bigint, smallint) TO ouvidoria_app;

-- View mascarada de solicitantes para setores respondentes (RN-POR-02)
CREATE OR REPLACE VIEW public.vw_solicitantes_mascarados
WITH (security_invoker = true) AS
SELECT
    m.id AS manifestacao_id,
    m.orgao_id,
    m.identificacao,
    CASE
        WHEN m.identificacao = 'sigilosa' THEN 'manifestante sigiloso'
        WHEN m.identificacao = 'anonima' THEN 'manifestante anônimo'
        ELSE COALESCE(s.nome, '')
    END AS nome_exibido,
    CASE
        WHEN m.identificacao = 'identificada' THEN COALESCE(s.tipo_pessoa, '')
        ELSE ''
    END AS tipo_pessoa
FROM public.manifestacoes m
LEFT JOIN public.solicitantes s ON s.id = m.solicitante_id;

GRANT SELECT ON public.vw_solicitantes_mascarados TO ouvidoria_app;

COMMENT ON VIEW public.vw_solicitantes_mascarados IS
    'Visão mascarada de solicitantes que oculta identidade em manifestações sigilosas ou anônimas para setores.';
COMMENT ON COLUMN public.vw_solicitantes_mascarados.manifestacao_id IS
    'Identificador da manifestação associada.';
COMMENT ON COLUMN public.vw_solicitantes_mascarados.orgao_id IS
    'Identificador do órgão dono da manifestação para respeito ao RLS.';
COMMENT ON COLUMN public.vw_solicitantes_mascarados.identificacao IS
    'Modo de identificação da manifestação (identificada, sigilosa ou anonima).';
COMMENT ON COLUMN public.vw_solicitantes_mascarados.nome_exibido IS
    'Nome visível ao setor: oculta o solicitante como manifestante sigiloso quando sigilosa.';
COMMENT ON COLUMN public.vw_solicitantes_mascarados.tipo_pessoa IS
    'Natureza jurídica visível apenas quando a manifestação é identificada.';

-- Imutabilidade de manifestações e trâmites (RN-CFG-03)
CREATE OR REPLACE FUNCTION public.manifestacoes_proteger_campos_imutaveis()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.descricao IS DISTINCT FROM OLD.descricao
       OR NEW.protocolo IS DISTINCT FROM OLD.protocolo
       OR NEW.fluxo IS DISTINCT FROM OLD.fluxo
       OR NEW.identificacao IS DISTINCT FROM OLD.identificacao
       OR NEW.criado_em IS DISTINCT FROM OLD.criado_em THEN
        RAISE EXCEPTION 'Registro imutável: o conteúdo original não pode ser alterado após o registro; registre uma nota ou reclassificação.';
    END IF;
    RETURN NEW;
END;
$$;

COMMENT ON FUNCTION public.manifestacoes_proteger_campos_imutaveis() IS
    'Impede alterar relato original, protocolo, fluxo ou identificação após o registro da manifestação (RN-CFG-03).';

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

CREATE TRIGGER trg_proteger_manifestacoes_imutaveis
    BEFORE UPDATE ON public.manifestacoes
    FOR EACH ROW EXECUTE FUNCTION public.manifestacoes_proteger_campos_imutaveis();

CREATE TRIGGER trg_impedir_alteracao_tramites
    BEFORE UPDATE OR DELETE ON public.tramites
    FOR EACH ROW EXECUTE FUNCTION public.manifestacoes_impedir_alteracao_tramites();

-- Auditoria de cadastros e registros (RN-ACE-03)
CREATE TRIGGER trg_auditoria_termos_lgpd_versoes
    AFTER INSERT OR UPDATE OR DELETE ON public.termos_lgpd_versoes
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_solicitantes
    AFTER INSERT OR UPDATE OR DELETE ON public.solicitantes
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_manifestacoes
    AFTER INSERT OR UPDATE OR DELETE ON public.manifestacoes
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

CREATE TRIGGER trg_auditoria_anexos
    AFTER INSERT OR UPDATE OR DELETE ON public.anexos
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();
"""

SQL_REVERTER = """
DROP TRIGGER IF EXISTS trg_auditoria_anexos ON public.anexos;
DROP TRIGGER IF EXISTS trg_auditoria_manifestacoes ON public.manifestacoes;
DROP TRIGGER IF EXISTS trg_auditoria_solicitantes ON public.solicitantes;
DROP TRIGGER IF EXISTS trg_auditoria_termos_lgpd_versoes ON public.termos_lgpd_versoes;

DROP TRIGGER IF EXISTS trg_impedir_alteracao_tramites ON public.tramites;
DROP TRIGGER IF EXISTS trg_proteger_manifestacoes_imutaveis ON public.manifestacoes;

DROP FUNCTION IF EXISTS public.manifestacoes_impedir_alteracao_tramites();
DROP FUNCTION IF EXISTS public.manifestacoes_proteger_campos_imutaveis();
DROP VIEW IF EXISTS public.vw_solicitantes_mascarados;
DROP FUNCTION IF EXISTS public.manifestacoes_gerar_protocolo(bigint, smallint);

DROP POLICY IF EXISTS p_isolamento_orgao ON public.uploads_assinados;
ALTER TABLE public.uploads_assinados NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.uploads_assinados DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.anexos;
ALTER TABLE public.anexos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.anexos DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.tramites;
ALTER TABLE public.tramites NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.tramites DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.valor_campo;
ALTER TABLE public.valor_campo NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.valor_campo DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.manifestacoes;
ALTER TABLE public.manifestacoes NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.manifestacoes DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.sequencias_protocolo;
ALTER TABLE public.sequencias_protocolo NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.sequencias_protocolo DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.solicitante_contatos;
ALTER TABLE public.solicitante_contatos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.solicitante_contatos DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.solicitantes;
ALTER TABLE public.solicitantes NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.solicitantes DISABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS p_isolamento_orgao ON public.termos_lgpd_versoes;
ALTER TABLE public.termos_lgpd_versoes NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.termos_lgpd_versoes DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("manifestacoes", "0001_initial"),
        ("nucleo", "0002_rls_triggers_comentarios"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
