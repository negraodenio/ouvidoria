# Tasks — E11: Regras de automação, ações em lote e reiteração

## 1. Testes de aceite primeiro (ATDD)

- [x] 1.1 Criar suítes ATDD (`web/automacao/tests/test_rls_e_schema_e11.py` e `web/automacao/tests/test_aceite_e11_automacao_lote.py`) cobrindo `RF-AUT-01` (regra Poda de árvore cria encaminhamento automático de 10 dias), `RN-AUT-02` (recusa resposta automática ao cidadão), `RF-AUT-03` (trâmite `"automático (regra Poda de árvore)"`), `RF-LOT-01` (30 manifestações encaminhadas em lote com trâmite individual), `RF-REI-01` (reiteração em 1 clique) e `RN-REI-02` (2ª reiteração escala à chefia), confirmando fase vermelha inicial.

## 2. App `automacao`, migrações e RLS

- [x] 2.1 Criar app `web/automacao`, registrar em `INSTALLED_APPS`, criar models 3FN (`RegraAutomacao`, `ExecucaoRegra`, `ReiteracaoManifestacao`) com 100% de `db_comment` (`automacao/migrations/0001_initial.py`) e aplicar RLS, `CHECK` constraints e triggers (`automacao/migrations/0002_rls_triggers_automacao.py`); atualizar `docs/glossario-dados.md` e validar `test_rls_e_schema_e11.py`.

## 3. Serviços de automação, lote e reiteração

- [x] 3.1 Implementar `web/automacao/servicos.py` (validação `RN-AUT-02`, motor quando-se-então com rastro `"automático (regra ...)"`, `executar_acao_em_lote` e `reiterar_manifestacao` com escalonamento à chefia) e conectar o gatilho `"registro"` em `web/manifestacoes/servicos.py`.

## 4. Views, templates, menu e verificação completa

- [x] 4.1 Implementar `/painel/automacao` (`web/automacao/views.py`, `painel_automacao.html`, `web/automacao/admin.py`), ações em lote na fila (`painel_fila.html` / `views_painel.py`), botão de reiteração na consulta pública (`consultar.html` / `views_portal.py`), rotas em `config/urls.py` e atalho no menu.
- [x] 4.2 Executar verificação completa (`npm run css`, `ruff`, `makemigrations --check`, `check --deploy`, `gerar_glossario_dados`, `pytest -q automacao/tests/`, `openspec validate --all --strict`).
