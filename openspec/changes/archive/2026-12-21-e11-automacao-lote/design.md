# Design — E11: Regras de automação, ações em lote e reiteração

## Contexto e objetivo

Entregar a última etapa do roadmap (**E11**): regras declarativas quando-se-então sem motor BPMN (`RF-AUT-01`, `RN-AUT-02`, `RF-AUT-03`), ações em lote na fila mantendo rastro individual (`RF-LOT-01`) e reiteração pelo cidadão com escalonamento automático à chefia da ouvidoria (`RF-REI-01`, `RN-REI-02`).

**Fora de escopo:** editor visual de fluxo e execução BPMN (fase 2).

## Decisões de arquitetura

1. **App dedicado `web/automacao/` (3FN, zero JSONB, 100% `db_comment`):**
   - `RegraAutomacao` (`regras_automacao`): `orgao`, `nome`, `ativa`, `gatilho` (`registro`, `reiteracao`, `marco_prazo`, `parecer`, `conclusao`), condições tipadas opcionais (`condicao_tipo`, `condicao_assunto`, `condicao_canal`, `condicao_identificacao`, `condicao_resultado_parecer`), `acao` (`encaminhar`, `avisar`, `escalar`, `enviar_comissao`, `encerrar_sem_retorno`), `destino_unidade`, `prazo_acao_dias`, `comissao_destino`.
   - `ExecucaoRegra` (`execucoes_regras`): rastro de cada disparo por manifestação.
   - `ReiteracaoManifestacao` (`reiteracoes_manifestacao`): registro de cada reiteração pelo cidadão (`canal`, `observacao`, `escalou_chefia`, `criado_em`).
   - RLS sob `ouvidoria_app`, `CHECK` constraint `ck_regras_automacao_acao_segura` no banco e trigger de auditoria em `automacao/migrations/0002_rls_triggers_automacao.py`.
2. **Trava legal nas regras (`RN-AUT-02`, `RF-AUT-03`):**
   - O domínio de `acao` proíbe `responder_cidadao` e alteração de prazo legal na camada de serviço (`ValidationError`) e no banco (`CHECK`).
   - Toda ação automática reutiliza os mesmos serviços de domínio (`encaminhar_manifestacao`, `atribuir_denuncia_comissao`, `executar_acao`) e grava trâmite identificando `"automático (regra <nome>)"`.
   - Na criação de manifestação (`registrar_manifestacao`), o gatilho `"registro"` avalia as regras ativas do órgão.
3. **Ações em lote (`RF-LOT-01`):**
   - `executar_acao_em_lote` em `web/automacao/servicos.py` percorre individualmente os IDs selecionados em `painel_fila` dentro de `transaction.atomic()`, criando encaminhamento e trâmite próprios para cada manifestação.
4. **Reiteração e escalonamento (`RF-REI-01`, `RN-REI-02`):**
   - `reiterar_manifestacao` registra `ReiteracaoManifestacao`, gera trâmite de aviso à ouvidoria, dispara regras do gatilho `"reiteracao"` e, ao atingir o limite configurado (padrão `2`), registra escalonamento com destaque para a chefia da ouvidoria (`OUVIDOR`/`ADMIN_ORGAO`).
   - Botão de reiteração em um clique integrado à consulta do protocolo no portal (`portal_consultar`).

## Plano de verificação

- Suíte ATDD em `web/automacao/tests/test_rls_e_schema_e11.py` e `web/automacao/tests/test_aceite_e11_automacao_lote.py`.
- `npm run css`, `ruff check .`, `ruff format --check .`, `makemigrations --check --dry-run`, `check --deploy --fail-level WARNING`, `gerar_glossario_dados`, `pytest -q automacao/tests/` e `openspec validate --all --strict`.
