# Design — E6: Relatórios, camada analítica, exportações e relatório anual

## Context

Com a conclusão das entregas E1 a E5, o sistema já contempla o ciclo completo de registro público e interno, tramitação entre setores e entes externos, motor de prazos legais, recursos LAI e notificações com pesquisa de satisfação. Resta prover ao gestor, ao administrador do órgão e aos órgãos de controle visibilidade agregada, exportação multi-formato e prestação de contas legal sem impactar a operação transacional.

Esta entrega implementa os requisitos descritos em [proposal.md](proposal.md), [specs/relatorios/spec.md](specs/relatorios/spec.md) e [docs/SPEC.md](../../../docs/SPEC.md) (`RF-REL-01`, `RF-REL-02`, `RN-REL-03`, `RF-REL-04`, `RNF-REL-06`, além de indicadores de integridade, painéis salvos e itens 17, 37, 38 e 50 de [docs/aceite/poc-urbam.md](../../../docs/aceite/poc-urbam.md)).

## Goals / Non-Goals

**Goals:**
- Publicar a camada analítica isolada no schema `analitico` (modelo estrela com fatos e dimensões materializadas + views protegidas por `app.orgao_id`), consultada exclusivamente pelo papel de banco somente leitura `ouvidoria_analitico` com `statement_timeout` configurável e **zero colunas de dado pessoal** (`RNF-REL-06`, Decisão 0006).
- Entregar o painel de indicadores gerenciais com filtros por período, fluxo, tipo, assunto, setor/unidade, canal e bairro, gráficos SVG nativos acessíveis e salvamento de painéis parametrizados por órgão (`PainelSalvo`) (`RF-REL-01`).
- Garantir exportação fiel aos filtros da tela em **CSV, XLSX, PDF e DOCX**, além de dados abertos sanitizados sem dado pessoal nem texto livre (`RN-REL-03`), auditoria exportável e pacote estruturado da base do órgão para devolução contratual (`RF-REL-02`).
- Gerar em um clique o **Relatório Anual de Gestão da Ouvidoria** em PDF conforme art. 14 e art. 15 da Lei 13.460/2017 (`RF-REL-04`), bem como indicadores de integridade (denúncias por categoria, procedência e tempo médio de apuração).

**Non-Goals:**
- Implantação de ferramenta de BI externa (Metabase/Superset) no MVP (Decisão 0006).
- Consultas em linguagem natural via LLM e radar trimestral com IBGE/Siconfi (Fases 3 e 4 pós-MVP).
- Mapa interativo de calor geográfico por ocorrências no painel (fica para etapa posterior; no MVP entrega-se o indicador agregado por bairro/região).

## Decisions

### 1. App dedicado `web/relatorios` e tabela 3FN `paineis_salvos`

- **Alternativa escolhida:** criar o app Django `web/relatorios` (conforme estrutura prevista em `AGENTS.md` e `docs/SPEC.md`), contendo a modelagem tipada `PainelSalvo` (`db_table = "paineis_salvos"`) em 3FN sem `JSONField`, com `orgao` FK, `OrgaoManager`, `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app`, trigger de auditoria e 100% de `db_comment`.
- **Colunas tipadas de `PainelSalvo`:** `id`, `orgao`, `nome`, `criado_por` (`Pessoa`), `fluxo` (vazio ou `ouvidoria`/`lai`), `tipo` (vazio ou `TipoManifestacao`), `assunto` (FK opcional `Assunto`), `unidade` (FK opcional `Unidade`), `canal` (vazio ou `CanalManifestacao`), `bairro_nome` (CharField opcional), `periodo_dias` (PositiveSmallIntegerField default 180), `data_inicio` (DateField null=True), `data_fim` (DateField null=True), `compartilhado` (BooleanField default=True), `criado_em`, `atualizado_em`.
- **Alternativa descartada:** armazenar filtros salvos como JSONB — violaria a Decisão 0006 (`RNF-DAD-01`), cuja lista de exceções permite JSON apenas em `auditoria` e `conversas_whatsapp`.

### 2. Camada analítica isolada no schema `analitico` (`RNF-REL-06`)

- **Papel de banco dedicado (`ouvidoria_analitico`):**
  - Criado em `relatorios/migrations/0002_camada_analitica_e_rls.py` (`RunSQL` reversível) como `NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS`.
  - Concedido ao usuário da aplicação (`GRANT ouvidoria_analitico TO current_user`), com `USAGE` apenas no schema `analitico` e `SELECT` exclusivo nas views seguras expostas no schema `analitico` (**nenhum privilégio** no schema `public` nem permissão de escrita/DDL).
  - Tempo máximo por consulta garantido via `SET LOCAL statement_timeout = '<ms>'` dentro do executor analítico em transação `SET TRANSACTION READ ONLY` (valor padrão `5000` ms configurado via `ANALITICO_STATEMENT_TIMEOUT_MS` em `settings.py`).

- **Materialized views internas (modelo estrela) + views seguras com `security_barrier`:**
  - `analitico.mv_fato_manifestacoes`: um registro por manifestação com `manifestacao_id` (PK técnica de refresh), `orgao_id`, `data_criacao`, `ano_mes`, `fluxo`, `tipo`, `canal`, `status`, `identificacao`, `perfil_manifestante`, `assunto_id`, `assunto_nome`, `unidade_atual_id`, `unidade_atual_nome`, `bairro_nome`, `prazo_final`, `respondida_em`, `encerrada_em`, `dias_ate_resposta` (nulo se não respondida), `no_prazo` (booleano calculado), `categoria_integridade` (para denúncias/assuntos). **Sem nome, CPF, CNPJ, e-mail, telefone, descrição, endereço exato ou IP.**
  - `analitico.mv_fato_encaminhamentos`: um registro por encaminhamento (`encaminhamento_id`, `orgao_id`, `manifestacao_id`, `data_criacao`, `unidade_id`, `unidade_nome`, `situacao`, `resultado_parecer`, `dias_retorno`).
  - `analitico.mv_fato_avaliacoes`: um registro por pesquisa respondida (`pesquisa_id`, `orgao_id`, `manifestacao_id`, `data_resposta`, `nota`, `resolvido`). **Sem coluna `comentario` (texto livre) nem `token_hash`.**
  - Dimensões materializadas: `analitico.dim_orgao`, `analitico.dim_tempo`, `analitico.dim_assunto`, `analitico.dim_unidade`, `analitico.dim_bairro`.
  - Views públicas ao papel `ouvidoria_analitico` (`security_barrier = true`): `analitico.fato_manifestacoes`, `analitico.fato_encaminhamentos`, `analitico.fato_avaliacoes`, `analitico.dim_orgao`, `analitico.dim_assunto`, `analitico.dim_unidade`, `analitico.dim_bairro`, `analitico.dim_tempo` — todas as multi-órgão aplicam `WHERE orgao_id = NULLIF(current_setting('app.orgao_id', true), '')::bigint` para dupla proteção de isolamento também na camada analítica.
  - Função SQL `analitico.atualizar_camada_analitica()` que executa `REFRESH MATERIALIZED VIEW CONCURRENTLY` nas views materializadas e comando Django `python manage.py atualizar_analitico` (integrável ao cron).
  - **Comentários obrigatórios:** todas as MVs, views, colunas e função em `analitico` receberão `COMMENT ON ...` explícito na migração, mantendo `listar_objetos_sem_comentario() == []` e atualizando `docs/glossario-dados.md`.

### 3. Serviços analíticos, dados abertos e relatório anual (`RF-REL-01`..`RF-REL-04`)

- **`web/relatorios/servicos_analiticos.py`:**
  - `executar_consulta_analitica(orgao_id, sql, params=None, *, timeout_ms=None)`: abre transação `READ ONLY`, executa `SET LOCAL ROLE ouvidoria_analitico`, `SELECT set_config('app.orgao_id', ..., true)` e `SET LOCAL statement_timeout = ...`.
  - `calcular_indicadores_painel(orgao, filtros)`: consulta exclusivamente `analitico.*` via `executar_consulta_analitica()` e devolve totais (total de demandas, abertas, respondidas, % no prazo, tempo médio de resposta em dias, satisfação média, % resolutividade) e séries agregadas por tipo, assunto, unidade/setor, canal, bairro e mês, além do bloco específico de integridade (denúncias por situação e resultado).
  - `listar_dados_abertos(orgao, filtros)`: lê somente `analitico.fato_manifestacoes` + `analitico.dim_assunto`, garantindo ausência absoluta de dados pessoais e de relato/texto livre (`RN-REL-03`).
  - `gerar_dados_relatorio_anual(orgao, ano)`: consolida todas as seções exigidas pelo art. 15 da Lei 13.460/2017 (identificação institucional do órgão, quantitativo recebido e respondido no exercício por tipo e canal, áreas e assuntos mais demandados, cumprimento de prazos legais, análise de pontos recorrentes, satisfação dos usuários e recomendações de melhoria).

### 4. Exportadores nativos em Python padrão (zero novas dependências)

- **`web/relatorios/exportadores.py`:**
  - **CSV:** módulo `csv` padrão com BOM UTF-8 (`\ufeff`) e delimitador `;`.
  - **XLSX:** construtor OOXML padrão em `zipfile` + XML seguro (abas para Resumo, Por Tipo, Por Assunto, Por Setor, Por Canal, Por Bairro e Dados Abertos/Série, com tipos numéricos e strings escapadas).
  - **DOCX:** construtor OOXML padrão em `zipfile` (`word/document.xml`, `[Content_Types].xml`, `_rels/.rels`) com título, metadados do filtro e tabelas estruturadas.
  - **PDF:** gerador PDF 1.4 multipágina com codificação WinAnsi para acentuação em português, seções numeradas e tabelas alinhadas (usado tanto para exportação de relatórios quanto para o **Relatório Anual de Gestão da Ouvidoria** em 1 clique).
  - **ZIP estruturado (URBAM item 50 / Devolução de dados):** gera pacote estruturado contendo CSVs/JSON de manifestações, trâmites, encaminhamentos, auditoria e inventário de anexos do órgão (somente para `ADMIN_ORGAO`).
  - **Trade-off escolhido:** implementação em biblioteca padrão evita adicionar `openpyxl`, `reportlab`, `weasyprint` ou `python-docx` neste momento e elimina risco de dependências nativas em container/Windows, preservando 100% da conformidade dos formatos comerciais. Caso no futuro se deseje estilização avançada de PDF via HTML/Chromium, a interface de `exportadores.py` permanece isolada para troca transparente.

### 5. Interface, API e Permissões

- **Rotas:**
  - `GET/POST /painel/relatorios` (`painel_relatorios`): painel gerencial herdando `base_painel.html`, com cartões de KPIs, formulário de filtros + salvamento de `PainelSalvo`, gráficos SVG acessíveis por barra de proporção (zero CDN externo), tabelas por dimensão, seção de indicadores de integridade, botões de exportação (`CSV`, `XLSX`, `PDF`, `DOCX`), botão **Dados Abertos** e botão **Relatório Anual (1 clique)**.
  - `GET /api/relatorios/<str:tipo>` (`api_relatorios`): atende `tipo` em `indicadores`, `dados-abertos`, `anual`, `integridade`, `auditoria`, `base-completa` com `?formato=json|csv|xlsx|pdf|docx|zip` respeitando filtros de query string (`data_inicio`, `data_fim`, `ano`, `fluxo`, `tipo`, `canal`, `assunto_id`, `unidade_id`, `bairro`).
- **Controle de acesso:** respeita `web/nucleo/permissoes.py` com `visualizar_relatorios` e `exportar_relatorios` atribuídos a `GESTOR`, `OUVIDOR` (aprovado para E6) e `ADMIN_ORGAO` (e `auditoria` / `base-completa` exigindo `visualizar_auditoria`, exclusivo de `ADMIN_ORGAO`).

## Risks / Trade-offs

- **Desatualização momentânea das views materializadas:** como `analitico.mv_*` são materializadas, após inserções novas no teste ou no uso manual antes do cron noturno, é necessário atualizar a camada analítica. Mitigação: o comando `atualizar_analitico` e a função `atualizar_camada_analitica()` são rápidos e podem ser invocados no painel (botão de atualização sob demanda) e no setup dos testes/seeds; além disso, a primeira carga já é populada na migração inicial (`SELECT analitico.atualizar_camada_analitica()`).
- **`REFRESH MATERIALIZED VIEW CONCURRENTLY` exige índice único sem nulos:** todas as 3 MVs terão chave primária técnica única (`manifestacao_id`, `encaminhamento_id`, `pesquisa_id`). Note que o primeiro `REFRESH` após `WITH NO DATA` não pode usar `CONCURRENTLY`; por isso as MVs nascem já populadas na migração e `atualizar_camada_analitica()` executa `CONCURRENTLY` com segurança.
- **Limitação do WinAnsi em PDF puro:** caracteres fora de Latin-1/Windows-1252 (ex.: emojis em texto) seriam rejeitados em `cp1252`. Mitigação: sanitizar strings com `encode("cp1252", errors="replace")` antes de escrever no stream PDF e respeitar que a camada analítica já exclui texto livre do cidadão.

## Itens que requerem aprovação explícita antes da execução (`AGENTS.md`)

1. Criação do novo app Django `web/relatorios` e seu registro em `INSTALLED_APPS` em `web/config/settings.py`.
2. Criação das migrações:
   - `relatorios/migrations/0001_initial.py` (model 3FN `PainelSalvo` -> tabela `paineis_salvos`);
   - `relatorios/migrations/0002_camada_analitica_e_rls.py` (criação do schema `analitico`, papel somente leitura `ouvidoria_analitico`, MVs + views seguras sem dados pessoais, função `atualizar_camada_analitica()`, RLS para `ouvidoria_app` e trigger de auditoria em `paineis_salvos`).
3. Permissão em `web/nucleo/permissoes.py`: inclusão de `visualizar_relatorios` e `exportar_relatorios` em `_ACOES_OUVIDOR` (aprovada pelo usuário, mantendo `visualizar_auditoria` exclusiva de `ADMIN_ORGAO`).
4. Confirmação de uso de exportadores OOXML/CSV/PDF implementados diretamente em biblioteca padrão Python (`zipfile`, `csv`), evitando adicionar novas dependências em `web/pyproject.toml`.
