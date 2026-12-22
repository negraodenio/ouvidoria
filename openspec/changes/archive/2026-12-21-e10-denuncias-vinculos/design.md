# Design — E10: Denúncias, comissão de apuração e grafo de vínculos

## Contexto e objetivo

Entregar o módulo pós-MVP **E10** cobrindo apuração formal de denúncias por comissão com sigilo e pseudonimização (`RN-DEN-01`, `RN-DEN-02`, `RF-DEN-03`, `RF-DEN-04`, `RF-REL-05`), grafo interativo e sugestão automática de vínculos entre manifestações (`RF-VIN-01`, `RF-VIN-02`) e visualizador BPMN 2.0 somente leitura do fluxo configurado do órgão (`RF-BPM-01`).

**Fora de escopo:** IA na sugestão de vínculos; editor visual ou execução dinâmica de BPMN (fase 2).

## Decisões de arquitetura

1. **App dedicado `web/denuncias/` (3FN, zero JSONB, 100% `db_comment`):**
   - `ComissaoApuracao` (`comissoes_apuracao`) e `MembroComissao` (`membros_comissao`, `UNIQUE(comissao, pessoa)`).
   - `ApuracaoDenuncia` (`apuracoes_denuncia`, `OneToOne` com `Manifestacao`, `categoria`, `criticidade`, `situacao`, `ocultar_anexos`, `parecer_final`, `decisao_final`, `devolvida_motivo`, `iniciada_em`, `concluida_em`) e `AnexoApuracao` (`anexos_apuracao`).
   - Todas as tabelas recebem `GRANT` para `ouvidoria_app`, `ENABLE/FORCE ROW LEVEL SECURITY` (`p_isolamento_orgao`), `CHECK` constraints e triggers de auditoria em `denuncias/migrations/0002_rls_triggers_denuncias.py`.
2. **Sigilo de comissão e pseudonimização (`RN-DEN-01`, `RN-DEN-02`):**
   - Somente `OUVIDOR`, `ADMIN_ORGAO` e membros ativos da `ComissaoApuracao` atribuída podem abrir a `ApuracaoDenuncia`. Qualquer tentativa de `GESTOR` ou `RESPONDENTE` fora da comissão lança `PermissionDenied` e grava `Auditoria(acao=ACESSO_NEGADO, entidade="apuracao_denuncia")`.
   - Reaproveita `VersaoPseudonimizada` (`manifestacoes/models.py`) e `ocultar_anexos` para que áreas e entes externos vejam apenas o texto editado e nunca o relato original nem os anexos originais do denunciante.
3. **Canal de assédio pronto e indicadores de integridade (`RF-DEN-04`, `RF-REL-05`):**
   - `ativar_canal_assedio(orgao)` cria/ativa comissão padrão de integridade, categorias de assédio e discriminação (`Assunto`), modelo de resposta protetivo e habilita o canal no órgão.
   - `calcular_indicadores_integridade(orgao)` calcula totais por categoria, procedentes, improcedentes, em apuração e tempo médio de apuração diretamente da tabela `apuracoes_denuncia`.
4. **Grafo de vínculos e sugestões (`RF-VIN-01`, `RF-VIN-02`):**
   - `construir_grafo_vinculos(orgao, manifestacao, profundidade=2)` faz busca em largura até 2 níveis em `VinculoManifestacao`, retornando nós (com status e cor), arestas e lista textual acessível equivalente para navegação em até 2 cliques (`cytoscape.min.js`).
   - `sugerir_vinculos_manifestacao(orgao, manifestacao)` identifica candidatas em janela de 90 dias por mesmo manifestante, mesmo endereço ou mesmo assunto (excluindo vínculos já existentes); a criação do `VinculoManifestacao` ocorre apenas mediante confirmação explícita de um servidor.
5. **Fluxo BPMN 2.0 somente leitura (`RF-BPM-01`):**
   - `gerar_bpmn_xml_orgao(orgao)` gera XML BPMN 2.0 dinâmico a partir de `OrgaoConfiguracao`, `Unidade`s, prazos vigentes e caminho da comissão de apuração, exibido em `/painel/fluxo` em modo somente leitura.

## Riscos e cuidados

- Garantir que `VersaoPseudonimizada` e a ocultação de anexos sejam respeitadas tanto nos serviços de tramitação/visão quanto nas telas do painel para `RESPONDENTE` / `RESPONDENTE_EXTERNO`.
- Garantir que `GESTOR` acesse `/painel/integridade` (ou `/painel/denuncias` na aba de indicadores agregados) sem conseguir abrir detalhes de uma `ApuracaoDenuncia` específica quando não for membro da comissão (`RN-DEN-01`).
- Validar 100% de `db_comment` e ausência de colunas JSON em `test_rls_e_schema_e10.py`.

## Plano de verificação

- Suíte ATDD em `web/denuncias/tests/test_rls_e_schema_e10.py` e `web/denuncias/tests/test_aceite_e10_denuncias_vinculos.py`.
- `npm run css`, `ruff check .`, `ruff format --check .`, `makemigrations --check --dry-run`, `check --deploy --fail-level WARNING`, `gerar_glossario_dados`, `pytest -q denuncias/tests/` e `openspec validate --all --strict`.
