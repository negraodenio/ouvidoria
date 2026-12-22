# Tasks — E7: Canal WhatsApp e controle de conversas

## 1. Testes de aceite primeiro (ATDD)

- [x] 1.1 Criar suítes ATDD (`web/whatsapp/tests/test_aceite_e7_whatsapp.py`, `web/whatsapp/tests/test_rls_e_schema_e7.py` e `web/whatsapp/tests/test_aceite_e7_painel_e2e.py`) cobrindo `RNF-WPP-01`, `RF-WPP-02`, `RF-WPP-03`, `RN-WPP-04`, `RF-WPP-05`, `RF-NOT-03` e `RF-IA-05`, confirmando fase vermelha antes da implementação.

## 2. Novo app `whatsapp`, migrações e RLS (após aprovação)

- [x] 2.1 Criar app `web/whatsapp`, registrar em `INSTALLED_APPS`, criar models `ConversaWhatsapp` e `MensagemWhatsapp` (com `conversas_whatsapp.contexto` autorizado pela Decisão 0006 e 100% de `db_comment`) e gerar `whatsapp/migrations/0001_initial.py`.
- [x] 2.2 Criar `whatsapp/migrations/0002_rls_triggers_whatsapp.py` com RLS para `ouvidoria_app` e triggers de auditoria; atualizar `docs/glossario-dados.md` e validar `test_rls_e_schema_e7.py`.

## 3. Webhook autenticado, máquina de estados, Carta e controle de custo

- [x] 3.1 Implementar `web/whatsapp/provedores.py` (validação HMAC-SHA256 e envio configurável) e `web/whatsapp/servicos_conversa.py` (menu, registro `canal="whatsapp"`, consulta, dúvidas pela Carta de Serviços com transbordo humano, modo só receptivo e contagem mensal por tipo).

## 4. Painel `/painel/whatsapp`, webhook HTTP, Admin e verificação completa

- [x] 4.1 Implementar views (`POST /api/webhooks/whatsapp`, `GET/POST /painel/whatsapp`), template `painel_whatsapp.html`, rotas em `config/urls.py`, atalho no menu (`painel_comum.py` e `views_acesso.py`) e `whatsapp/admin.py`.
- [x] 4.2 Validar E2E Playwright + `axe-core` (0 violações em 1280px) e executar toda a suíte (`npm run css`, `ruff`, `makemigrations --check`, `check --deploy`, `gerar_glossario_dados`, `pytest -q`, `openspec validate --all --strict`).
