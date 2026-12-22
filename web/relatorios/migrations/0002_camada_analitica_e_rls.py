from django.db import migrations

SQL_AVANCAR = """
-- 1. RLS, constraint e auditoria na tabela transacional public.paineis_salvos (RN-ACE-01, RN-ACE-03)
GRANT SELECT, INSERT, UPDATE, DELETE ON public.paineis_salvos TO ouvidoria_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO ouvidoria_app;

ALTER TABLE public.paineis_salvos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.paineis_salvos FORCE ROW LEVEL SECURITY;
CREATE POLICY p_isolamento_orgao ON public.paineis_salvos
    FOR ALL
    USING (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint))
    WITH CHECK (orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint));

ALTER TABLE public.paineis_salvos
    ADD CONSTRAINT ck_paineis_salvos_nome_obrigatorio
    CHECK (btrim(nome) <> '');

CREATE TRIGGER trg_auditoria_paineis_salvos
    AFTER INSERT OR UPDATE OR DELETE ON public.paineis_salvos
    FOR EACH ROW EXECUTE FUNCTION public.nucleo_auditar_alteracao();

-- 2. Schema analitico e papel somente leitura ouvidoria_analitico (RNF-REL-06, Decisao 0006)
CREATE SCHEMA IF NOT EXISTS analitico;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ouvidoria_analitico') THEN
        CREATE ROLE ouvidoria_analitico NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
    END IF;
    IF current_user <> 'ouvidoria_analitico' THEN
        EXECUTE format('GRANT ouvidoria_analitico TO %I', current_user);
    END IF;
END
$$;

ALTER ROLE ouvidoria_analitico SET statement_timeout = '5000ms';
REVOKE ALL ON SCHEMA public FROM ouvidoria_analitico;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM ouvidoria_analitico;
GRANT USAGE ON SCHEMA analitico TO ouvidoria_analitico;

-- 3. Materialized views em modelo estrela (zero colunas pessoais)
CREATE MATERIALIZED VIEW analitico.mv_dim_tempo AS
SELECT
    d::date AS data_dia,
    EXTRACT(YEAR FROM d)::integer AS ano,
    EXTRACT(MONTH FROM d)::integer AS mes,
    to_char(d, 'YYYY-MM') AS ano_mes,
    EXTRACT(QUARTER FROM d)::integer AS trimestre
FROM generate_series('2025-01-01'::date, '2030-12-31'::date, '1 day'::interval) AS d;

CREATE UNIQUE INDEX uq_mv_dim_tempo_dia ON analitico.mv_dim_tempo (data_dia);

CREATE MATERIALIZED VIEW analitico.mv_dim_orgao AS
SELECT
    o.id AS orgao_id,
    o.slug AS slug_orgao,
    o.tipo AS tipo_orgao,
    o.ativo AS orgao_ativo,
    o.municipio_ibge AS municipio_ibge
FROM public.orgaos o;

CREATE UNIQUE INDEX uq_mv_dim_orgao_id ON analitico.mv_dim_orgao (orgao_id);

CREATE MATERIALIZED VIEW analitico.mv_dim_assunto AS
SELECT
    a.id AS assunto_id,
    a.orgao_id AS orgao_id,
    a.nome AS rotulo_assunto,
    a.ativo AS assunto_ativo
FROM public.assuntos a;

CREATE UNIQUE INDEX uq_mv_dim_assunto_id ON analitico.mv_dim_assunto (assunto_id);

CREATE MATERIALIZED VIEW analitico.mv_dim_unidade AS
SELECT
    u.id AS unidade_id,
    u.orgao_id AS orgao_id,
    u.sigla AS sigla_unidade,
    u.nome AS rotulo_unidade,
    u.tipo AS tipo_unidade,
    u.ativo AS unidade_ativa
FROM public.unidades u;

CREATE UNIQUE INDEX uq_mv_dim_unidade_id ON analitico.mv_dim_unidade (unidade_id);

CREATE MATERIALIZED VIEW analitico.mv_dim_bairro AS
SELECT DISTINCT
    m.orgao_id AS orgao_id,
    b.id AS bairro_id,
    b.nome AS rotulo_bairro,
    b.municipio_codigo AS municipio_ibge
FROM public.manifestacoes m
JOIN public.enderecos e ON e.id = m.local_ocorrencia_id
JOIN public.bairros b ON b.id = e.bairro_id;

CREATE UNIQUE INDEX uq_mv_dim_bairro_orgao_bairro ON analitico.mv_dim_bairro (orgao_id, bairro_id);

CREATE MATERIALIZED VIEW analitico.mv_fato_manifestacoes AS
SELECT
    m.id AS manifestacao_id,
    m.orgao_id AS orgao_id,
    (m.criado_em AT TIME ZONE 'UTC')::date AS data_criacao,
    EXTRACT(YEAR FROM (m.criado_em AT TIME ZONE 'UTC'))::integer AS ano_criacao,
    to_char((m.criado_em AT TIME ZONE 'UTC'), 'YYYY-MM') AS ano_mes,
    m.fluxo AS fluxo,
    m.tipo AS tipo,
    m.canal AS canal,
    m.status AS status,
    m.identificacao AS identificacao,
    m.perfil_manifestante AS perfil_manifestante,
    m.assunto_id AS assunto_id,
    a.nome AS rotulo_assunto,
    ult_enc.para_unidade_id AS unidade_atual_id,
    COALESCE(u_ult.nome, 'Ouvidoria') AS rotulo_unidade_atual,
    COALESCE(b.nome, 'Não informado') AS rotulo_bairro,
    m.prazo_final AS prazo_final,
    (m.respondida_em AT TIME ZONE 'UTC')::date AS data_resposta,
    (m.encerrada_em AT TIME ZONE 'UTC')::date AS data_encerramento,
    CASE
        WHEN m.respondida_em IS NOT NULL THEN
            GREATEST(0, ((m.respondida_em AT TIME ZONE 'UTC')::date - (m.criado_em AT TIME ZONE 'UTC')::date))::integer
        ELSE NULL
    END AS dias_ate_resposta,
    CASE
        WHEN m.respondida_em IS NOT NULL THEN
            ((m.respondida_em AT TIME ZONE 'UTC')::date <= m.prazo_final)
        WHEN m.encerrada_em IS NOT NULL THEN
            ((m.encerrada_em AT TIME ZONE 'UTC')::date <= m.prazo_final)
        ELSE
            (CURRENT_DATE <= m.prazo_final)
    END AS no_prazo,
    m.alerta_prazo AS alerta_prazo,
    m.prorrogada AS prorrogada,
    (m.tipo = 'denuncia') AS eh_denuncia
FROM public.manifestacoes m
JOIN public.assuntos a ON a.id = m.assunto_id
LEFT JOIN LATERAL (
    SELECT enc.para_unidade_id
    FROM public.encaminhamentos enc
    WHERE enc.manifestacao_id = m.id
    ORDER BY enc.criado_em DESC, enc.id DESC
    LIMIT 1
) ult_enc ON true
LEFT JOIN public.unidades u_ult ON u_ult.id = ult_enc.para_unidade_id
LEFT JOIN public.enderecos e ON e.id = m.local_ocorrencia_id
LEFT JOIN public.bairros b ON b.id = e.bairro_id;

CREATE UNIQUE INDEX uq_mv_fato_manif_id ON analitico.mv_fato_manifestacoes (manifestacao_id);
CREATE INDEX idx_mv_fato_manif_orgao_data ON analitico.mv_fato_manifestacoes (orgao_id, data_criacao);

CREATE MATERIALIZED VIEW analitico.mv_fato_encaminhamentos AS
SELECT
    enc.id AS encaminhamento_id,
    enc.orgao_id AS orgao_id,
    enc.manifestacao_id AS manifestacao_id,
    (enc.criado_em AT TIME ZONE 'UTC')::date AS data_criacao,
    enc.para_unidade_id AS unidade_id,
    u.nome AS rotulo_unidade,
    u.sigla AS sigla_unidade,
    enc.situacao AS situacao,
    enc.parecer_resultado AS parecer_resultado,
    CASE
        WHEN enc.respondido_em IS NOT NULL THEN
            GREATEST(0, ((enc.respondido_em AT TIME ZONE 'UTC')::date - (enc.criado_em AT TIME ZONE 'UTC')::date))::integer
        ELSE NULL
    END AS dias_retorno
FROM public.encaminhamentos enc
JOIN public.unidades u ON u.id = enc.para_unidade_id;

CREATE UNIQUE INDEX uq_mv_fato_enc_id ON analitico.mv_fato_encaminhamentos (encaminhamento_id);
CREATE INDEX idx_mv_fato_enc_orgao ON analitico.mv_fato_encaminhamentos (orgao_id, unidade_id);

CREATE MATERIALIZED VIEW analitico.mv_fato_avaliacoes AS
SELECT
    p.id AS pesquisa_id,
    p.orgao_id AS orgao_id,
    p.manifestacao_id AS manifestacao_id,
    (p.respondido_em AT TIME ZONE 'UTC')::date AS data_resposta,
    EXTRACT(YEAR FROM (p.respondido_em AT TIME ZONE 'UTC'))::integer AS ano_resposta,
    p.nota AS nota,
    p.resolvido AS resolvido
FROM public.pesquisas_satisfacao p
WHERE p.respondido_em IS NOT NULL;

CREATE UNIQUE INDEX uq_mv_fato_aval_id ON analitico.mv_fato_avaliacoes (pesquisa_id);
CREATE INDEX idx_mv_fato_aval_orgao ON analitico.mv_fato_avaliacoes (orgao_id, data_resposta);

REVOKE ALL ON
    analitico.mv_dim_tempo,
    analitico.mv_dim_orgao,
    analitico.mv_dim_assunto,
    analitico.mv_dim_unidade,
    analitico.mv_dim_bairro,
    analitico.mv_fato_manifestacoes,
    analitico.mv_fato_encaminhamentos,
    analitico.mv_fato_avaliacoes
FROM PUBLIC, ouvidoria_analitico;

-- 4. Views com security_barrier filtradas por app.orgao_id
CREATE VIEW analitico.dim_tempo WITH (security_barrier = true) AS
SELECT data_dia, ano, mes, ano_mes, trimestre
FROM analitico.mv_dim_tempo;

CREATE VIEW analitico.dim_orgao WITH (security_barrier = true) AS
SELECT orgao_id, slug_orgao, tipo_orgao, orgao_ativo, municipio_ibge
FROM analitico.mv_dim_orgao
WHERE orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint);

CREATE VIEW analitico.dim_assunto WITH (security_barrier = true) AS
SELECT assunto_id, orgao_id, rotulo_assunto, assunto_ativo
FROM analitico.mv_dim_assunto
WHERE orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint);

CREATE VIEW analitico.dim_unidade WITH (security_barrier = true) AS
SELECT unidade_id, orgao_id, sigla_unidade, rotulo_unidade, tipo_unidade, unidade_ativa
FROM analitico.mv_dim_unidade
WHERE orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint);

CREATE VIEW analitico.dim_bairro WITH (security_barrier = true) AS
SELECT orgao_id, bairro_id, rotulo_bairro, municipio_ibge
FROM analitico.mv_dim_bairro
WHERE orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint);

CREATE VIEW analitico.fato_manifestacoes WITH (security_barrier = true) AS
SELECT
    manifestacao_id,
    orgao_id,
    data_criacao,
    ano_criacao,
    ano_mes,
    fluxo,
    tipo,
    canal,
    status,
    identificacao,
    perfil_manifestante,
    assunto_id,
    rotulo_assunto,
    unidade_atual_id,
    rotulo_unidade_atual,
    rotulo_bairro,
    prazo_final,
    data_resposta,
    data_encerramento,
    dias_ate_resposta,
    no_prazo,
    alerta_prazo,
    prorrogada,
    eh_denuncia
FROM analitico.mv_fato_manifestacoes
WHERE orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint);

CREATE VIEW analitico.fato_encaminhamentos WITH (security_barrier = true) AS
SELECT
    encaminhamento_id,
    orgao_id,
    manifestacao_id,
    data_criacao,
    unidade_id,
    rotulo_unidade,
    sigla_unidade,
    situacao,
    parecer_resultado,
    dias_retorno
FROM analitico.mv_fato_encaminhamentos
WHERE orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint);

CREATE VIEW analitico.fato_avaliacoes WITH (security_barrier = true) AS
SELECT
    pesquisa_id,
    orgao_id,
    manifestacao_id,
    data_resposta,
    ano_resposta,
    nota,
    resolvido
FROM analitico.mv_fato_avaliacoes
WHERE orgao_id = (SELECT NULLIF(current_setting('app.orgao_id', true), '')::bigint);

GRANT SELECT ON
    analitico.dim_tempo,
    analitico.dim_orgao,
    analitico.dim_assunto,
    analitico.dim_unidade,
    analitico.dim_bairro,
    analitico.fato_manifestacoes,
    analitico.fato_encaminhamentos,
    analitico.fato_avaliacoes
TO ouvidoria_analitico;

-- 5. Função de atualização concorrente das materialized views
CREATE OR REPLACE FUNCTION analitico.atualizar_camada_analitica()
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY analitico.mv_dim_tempo;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analitico.mv_dim_orgao;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analitico.mv_dim_assunto;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analitico.mv_dim_unidade;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analitico.mv_dim_bairro;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analitico.mv_fato_manifestacoes;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analitico.mv_fato_encaminhamentos;
    REFRESH MATERIALIZED VIEW CONCURRENTLY analitico.mv_fato_avaliacoes;
END;
$$;

REVOKE ALL ON FUNCTION analitico.atualizar_camada_analitica() FROM ouvidoria_analitico;

-- 6. Comentários obrigatórios em todas as MVs, views, colunas e função (RNF-DAD-02)
COMMENT ON FUNCTION analitico.atualizar_camada_analitica() IS
    'Atualiza de forma concorrente todas as views materializadas da camada analítica sem dado pessoal.';

COMMENT ON MATERIALIZED VIEW analitico.mv_dim_tempo IS 'Dimensão materializada de calendário analítico.';
COMMENT ON COLUMN analitico.mv_dim_tempo.data_dia IS 'Data civil do calendário analítico.';
COMMENT ON COLUMN analitico.mv_dim_tempo.ano IS 'Ano calendário de 4 dígitos.';
COMMENT ON COLUMN analitico.mv_dim_tempo.mes IS 'Número do mês de 1 a 12.';
COMMENT ON COLUMN analitico.mv_dim_tempo.ano_mes IS 'Competência mensal no formato AAAA-MM.';
COMMENT ON COLUMN analitico.mv_dim_tempo.trimestre IS 'Trimestre civil de 1 a 4.';

COMMENT ON VIEW analitico.dim_tempo IS 'Visão somente leitura da dimensão de tempo analítica.';
COMMENT ON COLUMN analitico.dim_tempo.data_dia IS 'Data civil do calendário analítico.';
COMMENT ON COLUMN analitico.dim_tempo.ano IS 'Ano calendário de 4 dígitos.';
COMMENT ON COLUMN analitico.dim_tempo.mes IS 'Número do mês de 1 a 12.';
COMMENT ON COLUMN analitico.dim_tempo.ano_mes IS 'Competência mensal no formato AAAA-MM.';
COMMENT ON COLUMN analitico.dim_tempo.trimestre IS 'Trimestre civil de 1 a 4.';

COMMENT ON MATERIALIZED VIEW analitico.mv_dim_orgao IS 'Dimensão materializada institucional dos órgãos sem dados pessoais.';
COMMENT ON COLUMN analitico.mv_dim_orgao.orgao_id IS 'Identificador único do órgão público.';
COMMENT ON COLUMN analitico.mv_dim_orgao.slug_orgao IS 'Identificador amigável de URL do órgão.';
COMMENT ON COLUMN analitico.mv_dim_orgao.tipo_orgao IS 'Categoria institucional do órgão.';
COMMENT ON COLUMN analitico.mv_dim_orgao.orgao_ativo IS 'Indica se o órgão está ativo.';
COMMENT ON COLUMN analitico.mv_dim_orgao.municipio_ibge IS 'Código IBGE do município sede do órgão.';

COMMENT ON VIEW analitico.dim_orgao IS 'Visão isolada por app.orgao_id da dimensão de órgãos.';
COMMENT ON COLUMN analitico.dim_orgao.orgao_id IS 'Identificador único do órgão público.';
COMMENT ON COLUMN analitico.dim_orgao.slug_orgao IS 'Identificador amigável de URL do órgão.';
COMMENT ON COLUMN analitico.dim_orgao.tipo_orgao IS 'Categoria institucional do órgão.';
COMMENT ON COLUMN analitico.dim_orgao.orgao_ativo IS 'Indica se o órgão está ativo.';
COMMENT ON COLUMN analitico.dim_orgao.municipio_ibge IS 'Código IBGE do município sede do órgão.';

COMMENT ON MATERIALIZED VIEW analitico.mv_dim_assunto IS 'Dimensão materializada de assuntos por órgão.';
COMMENT ON COLUMN analitico.mv_dim_assunto.assunto_id IS 'Identificador único do assunto.';
COMMENT ON COLUMN analitico.mv_dim_assunto.orgao_id IS 'Identificador do órgão dono do assunto.';
COMMENT ON COLUMN analitico.mv_dim_assunto.rotulo_assunto IS 'Título do assunto para agrupamentos gerenciais.';
COMMENT ON COLUMN analitico.mv_dim_assunto.assunto_ativo IS 'Indica se o assunto está ativo.';

COMMENT ON VIEW analitico.dim_assunto IS 'Visão isolada por app.orgao_id da dimensão de assuntos.';
COMMENT ON COLUMN analitico.dim_assunto.assunto_id IS 'Identificador único do assunto.';
COMMENT ON COLUMN analitico.dim_assunto.orgao_id IS 'Identificador do órgão dono do assunto.';
COMMENT ON COLUMN analitico.dim_assunto.rotulo_assunto IS 'Título do assunto para agrupamentos gerenciais.';
COMMENT ON COLUMN analitico.dim_assunto.assunto_ativo IS 'Indica se o assunto está ativo.';

COMMENT ON MATERIALIZED VIEW analitico.mv_dim_unidade IS 'Dimensão materializada de unidades e secretarias.';
COMMENT ON COLUMN analitico.mv_dim_unidade.unidade_id IS 'Identificador único da unidade organizacional.';
COMMENT ON COLUMN analitico.mv_dim_unidade.orgao_id IS 'Identificador do órgão dono da unidade.';
COMMENT ON COLUMN analitico.mv_dim_unidade.sigla_unidade IS 'Sigla resumida da unidade organizacional.';
COMMENT ON COLUMN analitico.mv_dim_unidade.rotulo_unidade IS 'Designação institucional da unidade.';
COMMENT ON COLUMN analitico.mv_dim_unidade.tipo_unidade IS 'Indica se a unidade é interna ou ente externo.';
COMMENT ON COLUMN analitico.mv_dim_unidade.unidade_ativa IS 'Indica se a unidade está ativa.';

COMMENT ON VIEW analitico.dim_unidade IS 'Visão isolada por app.orgao_id da dimensão de unidades.';
COMMENT ON COLUMN analitico.dim_unidade.unidade_id IS 'Identificador único da unidade organizacional.';
COMMENT ON COLUMN analitico.dim_unidade.orgao_id IS 'Identificador do órgão dono da unidade.';
COMMENT ON COLUMN analitico.dim_unidade.sigla_unidade IS 'Sigla resumida da unidade organizacional.';
COMMENT ON COLUMN analitico.dim_unidade.rotulo_unidade IS 'Designação institucional da unidade.';
COMMENT ON COLUMN analitico.dim_unidade.tipo_unidade IS 'Indica se a unidade é interna ou ente externo.';
COMMENT ON COLUMN analitico.dim_unidade.unidade_ativa IS 'Indica se a unidade está ativa.';

COMMENT ON MATERIALIZED VIEW analitico.mv_dim_bairro IS 'Dimensão materializada agregada de bairros das ocorrências.';
COMMENT ON COLUMN analitico.mv_dim_bairro.orgao_id IS 'Identificador do órgão relacionado aos registros do bairro.';
COMMENT ON COLUMN analitico.mv_dim_bairro.bairro_id IS 'Identificador único do bairro normalizado.';
COMMENT ON COLUMN analitico.mv_dim_bairro.rotulo_bairro IS 'Designação do bairro para agregação territorial.';
COMMENT ON COLUMN analitico.mv_dim_bairro.municipio_ibge IS 'Código IBGE do município do bairro.';

COMMENT ON VIEW analitico.dim_bairro IS 'Visão isolada por app.orgao_id da dimensão de bairros.';
COMMENT ON COLUMN analitico.dim_bairro.orgao_id IS 'Identificador do órgão relacionado aos registros do bairro.';
COMMENT ON COLUMN analitico.dim_bairro.bairro_id IS 'Identificador único do bairro normalizado.';
COMMENT ON COLUMN analitico.dim_bairro.rotulo_bairro IS 'Designação do bairro para agregação territorial.';
COMMENT ON COLUMN analitico.dim_bairro.municipio_ibge IS 'Código IBGE do município do bairro.';

COMMENT ON MATERIALIZED VIEW analitico.mv_fato_manifestacoes IS 'Fato materializado agregado de manifestações sem dado pessoal.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.manifestacao_id IS 'Identificador técnico da manifestação.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.orgao_id IS 'Identificador do órgão proprietário.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.data_criacao IS 'Data do registro em UTC.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.ano_criacao IS 'Ano civil do registro.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.ano_mes IS 'Competência mensal AAAA-MM do registro.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.fluxo IS 'Regime legal aplicável (ouvidoria ou lai).';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.tipo IS 'Tipo legal da manifestação.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.canal IS 'Canal de entrada da manifestação.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.status IS 'Estado interno vigente da manifestação.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.identificacao IS 'Modo de identificação escolhido no registro.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.perfil_manifestante IS 'Perfil do manifestante em relação ao órgão.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.assunto_id IS 'Identificador do assunto temático.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.rotulo_assunto IS 'Título do assunto temático.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.unidade_atual_id IS 'Identificador da unidade destinatária do último encaminhamento.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.rotulo_unidade_atual IS 'Designação da unidade atual ou Ouvidoria.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.rotulo_bairro IS 'Designação do bairro agregado da ocorrência.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.prazo_final IS 'Data limite legal de resposta.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.data_resposta IS 'Data da resposta conclusiva em UTC, quando respondida.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.data_encerramento IS 'Data do encerramento definitivo em UTC, quando encerrada.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.dias_ate_resposta IS 'Dias corridos entre registro e resposta conclusiva.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.no_prazo IS 'Indica se a demanda foi atendida ou segue dentro do prazo legal.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.alerta_prazo IS 'Último nível de semáforo do prazo.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.prorrogada IS 'Indica se houve prorrogação única do prazo.';
COMMENT ON COLUMN analitico.mv_fato_manifestacoes.eh_denuncia IS 'Indica se o registro é denúncia para indicadores de integridade.';

COMMENT ON VIEW analitico.fato_manifestacoes IS 'Visão analítica isolada por órgão e livre de dados pessoais das manifestações.';
COMMENT ON COLUMN analitico.fato_manifestacoes.manifestacao_id IS 'Identificador técnico da manifestação.';
COMMENT ON COLUMN analitico.fato_manifestacoes.orgao_id IS 'Identificador do órgão proprietário.';
COMMENT ON COLUMN analitico.fato_manifestacoes.data_criacao IS 'Data do registro em UTC.';
COMMENT ON COLUMN analitico.fato_manifestacoes.ano_criacao IS 'Ano civil do registro.';
COMMENT ON COLUMN analitico.fato_manifestacoes.ano_mes IS 'Competência mensal AAAA-MM do registro.';
COMMENT ON COLUMN analitico.fato_manifestacoes.fluxo IS 'Regime legal aplicável (ouvidoria ou lai).';
COMMENT ON COLUMN analitico.fato_manifestacoes.tipo IS 'Tipo legal da manifestação.';
COMMENT ON COLUMN analitico.fato_manifestacoes.canal IS 'Canal de entrada da manifestação.';
COMMENT ON COLUMN analitico.fato_manifestacoes.status IS 'Estado interno vigente da manifestação.';
COMMENT ON COLUMN analitico.fato_manifestacoes.identificacao IS 'Modo de identificação escolhido no registro.';
COMMENT ON COLUMN analitico.fato_manifestacoes.perfil_manifestante IS 'Perfil do manifestante em relação ao órgão.';
COMMENT ON COLUMN analitico.fato_manifestacoes.assunto_id IS 'Identificador do assunto temático.';
COMMENT ON COLUMN analitico.fato_manifestacoes.rotulo_assunto IS 'Título do assunto temático.';
COMMENT ON COLUMN analitico.fato_manifestacoes.unidade_atual_id IS 'Identificador da unidade destinatária do último encaminhamento.';
COMMENT ON COLUMN analitico.fato_manifestacoes.rotulo_unidade_atual IS 'Designação da unidade atual ou Ouvidoria.';
COMMENT ON COLUMN analitico.fato_manifestacoes.rotulo_bairro IS 'Designação do bairro agregado da ocorrência.';
COMMENT ON COLUMN analitico.fato_manifestacoes.prazo_final IS 'Data limite legal de resposta.';
COMMENT ON COLUMN analitico.fato_manifestacoes.data_resposta IS 'Data da resposta conclusiva em UTC, quando respondida.';
COMMENT ON COLUMN analitico.fato_manifestacoes.data_encerramento IS 'Data do encerramento definitivo em UTC, quando encerrada.';
COMMENT ON COLUMN analitico.fato_manifestacoes.dias_ate_resposta IS 'Dias corridos entre registro e resposta conclusiva.';
COMMENT ON COLUMN analitico.fato_manifestacoes.no_prazo IS 'Indica se a demanda foi atendida ou segue dentro do prazo legal.';
COMMENT ON COLUMN analitico.fato_manifestacoes.alerta_prazo IS 'Último nível de semáforo do prazo.';
COMMENT ON COLUMN analitico.fato_manifestacoes.prorrogada IS 'Indica se houve prorrogação única do prazo.';
COMMENT ON COLUMN analitico.fato_manifestacoes.eh_denuncia IS 'Indica se o registro é denúncia para indicadores de integridade.';

COMMENT ON MATERIALIZED VIEW analitico.mv_fato_encaminhamentos IS 'Fato materializado agregado de encaminhamentos por unidade.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.encaminhamento_id IS 'Identificador técnico do encaminhamento.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.orgao_id IS 'Identificador do órgão proprietário.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.manifestacao_id IS 'Identificador técnico da manifestação vinculada.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.data_criacao IS 'Data do encaminhamento em UTC.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.unidade_id IS 'Identificador da unidade destinatária.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.rotulo_unidade IS 'Designação da unidade destinatária.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.sigla_unidade IS 'Sigla da unidade destinatária.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.situacao IS 'Situação do encaminhamento.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.parecer_resultado IS 'Resultado estruturado do parecer técnico.';
COMMENT ON COLUMN analitico.mv_fato_encaminhamentos.dias_retorno IS 'Dias corridos até o retorno da unidade destinatária.';

COMMENT ON VIEW analitico.fato_encaminhamentos IS 'Visão analítica isolada por órgão dos encaminhamentos por unidade.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.encaminhamento_id IS 'Identificador técnico do encaminhamento.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.orgao_id IS 'Identificador do órgão proprietário.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.manifestacao_id IS 'Identificador técnico da manifestação vinculada.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.data_criacao IS 'Data do encaminhamento em UTC.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.unidade_id IS 'Identificador da unidade destinatária.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.rotulo_unidade IS 'Designação da unidade destinatária.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.sigla_unidade IS 'Sigla da unidade destinatária.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.situacao IS 'Situação do encaminhamento.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.parecer_resultado IS 'Resultado estruturado do parecer técnico.';
COMMENT ON COLUMN analitico.fato_encaminhamentos.dias_retorno IS 'Dias corridos até o retorno da unidade destinatária.';

COMMENT ON MATERIALIZED VIEW analitico.mv_fato_avaliacoes IS 'Fato materializado de avaliações respondidas sem texto livre.';
COMMENT ON COLUMN analitico.mv_fato_avaliacoes.pesquisa_id IS 'Identificador técnico da avaliação respondida.';
COMMENT ON COLUMN analitico.mv_fato_avaliacoes.orgao_id IS 'Identificador do órgão avaliado.';
COMMENT ON COLUMN analitico.mv_fato_avaliacoes.manifestacao_id IS 'Identificador técnico da manifestação avaliada.';
COMMENT ON COLUMN analitico.mv_fato_avaliacoes.data_resposta IS 'Data da resposta na pesquisa em UTC.';
COMMENT ON COLUMN analitico.mv_fato_avaliacoes.ano_resposta IS 'Ano civil da resposta na pesquisa.';
COMMENT ON COLUMN analitico.mv_fato_avaliacoes.nota IS 'Nota atribuída de 1 a 5.';
COMMENT ON COLUMN analitico.mv_fato_avaliacoes.resolvido IS 'Indica se o cidadão avaliou a demanda como resolvida.';

COMMENT ON VIEW analitico.fato_avaliacoes IS 'Visão analítica isolada por órgão das avaliações sem comentários livres.';
COMMENT ON COLUMN analitico.fato_avaliacoes.pesquisa_id IS 'Identificador técnico da avaliação respondida.';
COMMENT ON COLUMN analitico.fato_avaliacoes.orgao_id IS 'Identificador do órgão avaliado.';
COMMENT ON COLUMN analitico.fato_avaliacoes.manifestacao_id IS 'Identificador técnico da manifestação avaliada.';
COMMENT ON COLUMN analitico.fato_avaliacoes.data_resposta IS 'Data da resposta na pesquisa em UTC.';
COMMENT ON COLUMN analitico.fato_avaliacoes.ano_resposta IS 'Ano civil da resposta na pesquisa.';
COMMENT ON COLUMN analitico.fato_avaliacoes.nota IS 'Nota atribuída de 1 a 5.';
COMMENT ON COLUMN analitico.fato_avaliacoes.resolvido IS 'Indica se o cidadão avaliou a demanda como resolvida.';
"""

SQL_REVERTER = """
DROP FUNCTION IF EXISTS analitico.atualizar_camada_analitica();

DROP VIEW IF EXISTS analitico.fato_avaliacoes;
DROP VIEW IF EXISTS analitico.fato_encaminhamentos;
DROP VIEW IF EXISTS analitico.fato_manifestacoes;
DROP VIEW IF EXISTS analitico.dim_bairro;
DROP VIEW IF EXISTS analitico.dim_unidade;
DROP VIEW IF EXISTS analitico.dim_assunto;
DROP VIEW IF EXISTS analitico.dim_orgao;
DROP VIEW IF EXISTS analitico.dim_tempo;

DROP MATERIALIZED VIEW IF EXISTS analitico.mv_fato_avaliacoes;
DROP MATERIALIZED VIEW IF EXISTS analitico.mv_fato_encaminhamentos;
DROP MATERIALIZED VIEW IF EXISTS analitico.mv_fato_manifestacoes;
DROP MATERIALIZED VIEW IF EXISTS analitico.mv_dim_bairro;
DROP MATERIALIZED VIEW IF EXISTS analitico.mv_dim_unidade;
DROP MATERIALIZED VIEW IF EXISTS analitico.mv_dim_assunto;
DROP MATERIALIZED VIEW IF EXISTS analitico.mv_dim_orgao;
DROP MATERIALIZED VIEW IF EXISTS analitico.mv_dim_tempo;

REVOKE ALL ON SCHEMA analitico FROM ouvidoria_analitico;
DROP SCHEMA IF EXISTS analitico;

DROP TRIGGER IF EXISTS trg_auditoria_paineis_salvos ON public.paineis_salvos;
ALTER TABLE public.paineis_salvos DROP CONSTRAINT IF EXISTS ck_paineis_salvos_nome_obrigatorio;
DROP POLICY IF EXISTS p_isolamento_orgao ON public.paineis_salvos;
ALTER TABLE public.paineis_salvos NO FORCE ROW LEVEL SECURITY;
ALTER TABLE public.paineis_salvos DISABLE ROW LEVEL SECURITY;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("relatorios", "0001_initial"),
        ("manifestacoes", "0006_rls_triggers_e4"),
        ("notificacoes", "0002_rls_triggers_notificacoes"),
    ]

    operations = [
        migrations.RunSQL(sql=SQL_AVANCAR, reverse_sql=SQL_REVERTER),
    ]
