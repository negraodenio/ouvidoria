# Tasks — E8: IA de apoio

## 1. Testes de aceite primeiro (ATDD)

- [x] 1.1 Criar suítes ATDD (`web/ia/tests/test_aceite_e8_ia.py`, `web/ia/tests/test_rls_e_schema_e8.py` e `services/ia/tests/test_sugestoes.py`) cobrindo `RN-IA-01`, `RF-IA-02` (lote de 100 manifestações rotuladas com acerto de assunto ≥ 80%, setor ≥ 75% e tempo < 5 s), `RNF-IA-03` (mascaramento antes do modelo), `RF-IA-04` (transcrição de áudio preservando anexo), `RF-IA-06` (resumo ≤ 3 linhas), `RF-IA-07` (consolidação de pareceres) e `RF-IA-08` (destino após "fora da atribuição"), confirmando fase vermelha inicial.

## 2. App `ia`, migrações, RLS e serviço `services/ia` (após aprovação)

- [x] 2.1 Criar app `web/ia`, registrar em `INSTALLED_APPS`, criar model 3FN `IaSugestao` (`ia_sugestoes`) com 100% de `db_comment` (`ia/migrations/0001_initial.py`) e aplicar RLS + auditoria (`ia/migrations/0002_rls_triggers_ia.py`); atualizar `docs/glossario-dados.md` e validar `test_rls_e_schema_e8.py`.
- [x] 2.2 Implementar `services/ia/app/mascaramento.py`, `services/ia/app/motor.py` e endpoint `POST /sugestoes` em `services/ia/app/main.py` (`RNF-IA-03`, `RF-IA-02`, `RF-IA-04`, `RF-IA-06`..`08`).

## 3. Integração Django, revisão humana e verificação completa

- [x] 3.1 Implementar `web/ia/servicos.py` (mascaramento obrigatório antes de qualquer envio, registro de `aceita`/`editada`/`rejeitada`, transcrição revisável mantendo áudio anexado), `web/ia/views.py` (`/painel/ia`), template `painel_ia.html`, rotas em `config/urls.py`, atalho no menu e `web/ia/admin.py`.
- [x] 3.2 Executar verificação completa (`npm run css`, `ruff`, `makemigrations --check`, `check --deploy`, `gerar_glossario_dados`, `pytest -q ia/tests/`, testes de `services/ia`, `openspec validate --all --strict`).
