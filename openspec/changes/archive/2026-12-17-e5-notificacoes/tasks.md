# Tasks — E5: Notificações e pesquisa de satisfação

## 1. Testes de aceite primeiro (ATDD)

- [x] 1.1 Transformar todos os cenários de `notificacoes` em suítes de aceite que falham inicialmente (`web/notificacoes/tests/test_aceite_e5_notificacoes.py` e `web/notificacoes/tests/test_aceite_e5_pesquisa_e2e.py`), cobrindo `RF-NOT-01` (aviso com modelo do órgão e link do protocolo para cada evento visível ao cidadão), `RNF-NOT-02` (provedor indisponível gera 3 retentativas e registra cada falha em `tentativas_notificacao`) e `RF-NOT-04` (pesquisa de satisfação por link único respondível uma só vez, e fluxo E2E Playwright 360px + `axe-core`), confirmando fase vermelha antes da implementação.

## 2. Novo app, esquema 3FN, migrações e RLS (após aprovação)

- [x] 2.1 Adicionar `sms_avisos_ativos` e `url_base_portal` em `OrgaoConfiguracao` (`nucleo/migrations/0005_configuracao_e5_notificacoes.py`), criar o app `web/notificacoes`, registrá-lo em `INSTALLED_APPS` e criar os 4 models 3FN (`TemplateNotificacao`, `Notificacao`, `TentativaNotificacao`, `PesquisaSatisfacao`) com 100% de `db_comment` (`notificacoes/migrations/0001_initial.py`) (`RF-NOT-01`, `RNF-NOT-02`, `RF-NOT-04`).
- [x] 2.2 Criar `notificacoes/migrations/0002_rls_triggers_notificacoes.py` com `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app` nas 4 tabelas, `CHECK` constraints, triggers de auditoria e comentários SQL; criar `web/notificacoes/tests/test_rls_e_schema_e5.py` e atualizar `docs/glossario-dados.md`.

## 3. Serviços de fila, retentativa, SMS e pesquisa de satisfação

- [x] 3.1 Implementar `web/notificacoes/provedores.py` (e-mail e SMS configurável via ambiente com registro de custo) e `web/notificacoes/servicos.py` (`obter_template_notificacao`, `enfileirar_notificacao_evento`, `processar_fila_notificacoes` com `FOR UPDATE SKIP LOCKED` e até 3 retentativas registrando cada falha) + comando `python manage.py processar_notificacoes` (`RF-NOT-01`, `RNF-NOT-02`).
- [x] 3.2 Integrar `enfileirar_notificacao_evento()` nos eventos visíveis ao cidadão de `manifestacoes` (`registrar_manifestacao`, `executar_acao`, `enviar_complementacao`, `interpor_recurso_lai`, `decidir_recurso_lai`) mantendo compatibilidade total com E2–E4 (`RF-NOT-01`).
- [x] 3.3 Implementar `web/notificacoes/servicos_pesquisa.py` (`garantir_pesquisa_satisfacao`, `obter_pesquisa_por_token`, `responder_pesquisa_satisfacao`) vinculado à resposta conclusiva com link único não repetível (`RF-NOT-04`).

## 4. Portal, painel, API, Admin, seed e verificação completa

- [x] 4.1 Implementar rota e página pública de pesquisa (`/<slug>/pesquisa/<token>`, `pesquisa_satisfacao.html`), endpoint JSON (`POST /api/public/<slug>/pesquisa/<token>`) e tela do painel (`/painel/notificacoes`, `painel_notificacoes.html` com fila e edição de modelos por órgão) usando apenas `base_portal.html`/`base_painel.html` e componentes do kit (`RF-NOT-01`, `RF-NOT-04`, `RNF-VIS-01`).
- [x] 4.2 Implementar testes Playwright ponta a ponta (responder pesquisa pelo link único, reabrir mostrando avaliação salva sem repetir, e `axe-core` sem violações no portal e painel de notificações), registrar models no Admin, atualizar `seed_desenvolvimento` e executar toda a suíte (`npm run css`, `ruff`, `makemigrations --check`, `check --deploy`, `seed_desenvolvimento`, `gerar_glossario_dados`, `pytest -q` contra Postgres, `openspec validate --all --strict`).
