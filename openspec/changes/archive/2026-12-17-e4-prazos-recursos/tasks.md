# Tasks — E4: Motor de prazos e recursos

## 1. Testes de aceite primeiro (ATDD + bateria de cálculo de prazos)

- [x] 1.1 Transformar todos os 8 cenários de `prazos` e `recursos-lai` em suítes de aceite que falham inicialmente (`web/manifestacoes/tests/test_aceite_e4_prazos.py`, `web/manifestacoes/tests/test_aceite_e4_recursos.py` e `web/manifestacoes/tests/test_aceite_e4_painel_e2e.py`) e adicionar suíte unitária com pelo menos 30 casos de cálculo de prazos (virada de mês/ano, fim de semana, feriado nacional e municipal, dias úteis vs corridos, suspensão, retomada e prorrogação única após suspensão, `RN-PRZ-01` a `RF-PRZ-06`, `RN-REC-01`, `RN-REC-02`), confirmando fase vermelha antes da implementação.

## 2. Esquema 3FN, migrações e RLS (após aprovação)

- [x] 2.1 Adicionar prazos configuráveis de prorrogação de setor, complementação e recursos LAI em `OrgaoConfiguracao` (`nucleo/migrations/0004_configuracao_e4_prazos_recursos.py`) e campos de prazo/semáforo/ciência em `Manifestacao` + os 3 models novos (`RecursoLai`, `AlertaPrazo`, `JobAgendado`) em `manifestacoes/migrations/0005_prazos_recursos.py` com 100% dos campos comentados (`db_comment`) (`RN-PRZ-01`, `RN-PRZ-02`, `RF-PRZ-06`, `RN-REC-01`, `RN-REC-02`).
- [x] 2.2 Criar `manifestacoes/migrations/0006_rls_triggers_e4.py` com `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app` nas 3 novas tabelas, `CHECK` constraints, triggers de auditoria e comentários SQL; adicionar testes de isolamento e esquema em `web/manifestacoes/tests/test_rls_e_schema_e4.py` e atualizar `docs/glossario-dados.md`.

## 3. Motor de prazos, job diário e recursos LAI

- [x] 3.1 Implementar `web/manifestacoes/servicos_prazos.py` (`eh_dia_util`, `ajustar_para_proximo_dia_util`, `calcular_data_prazo`, `recalcular_prazo_final`) integrando ao `registrar_manifestacao()`, `enviar_complementacao()`, `pedir_complementacao` e adicionando a ação única `prorrogar` em `executar_acao()` (`RN-PRZ-01`, `RN-PRZ-02`, `RN-PRZ-03`, `RN-PRZ-04`).
- [x] 3.2 Implementar o processo diário `processar_prazos_diarios()` em `servicos_prazos.py` e o comando CLI `python manage.py processar_prazos` registrando `JobAgendado`, arquivando complementações vencidas após 20 dias com justificativa visível ao cidadão e gerando alertas/semáforo 5 dias, 1 dia e no vencimento para setor e ouvidor (`RN-PRZ-05`, `RF-PRZ-06`).
- [x] 3.3 Implementar `web/manifestacoes/servicos_recursos.py` (`interpor_recurso_lai`, `decidir_recurso_lai`) cobrindo prazo de 10 dias a partir da ciência (com data limite na recusa), 1ª e 2ª instâncias, decisão em 5 dias por `AUTORIDADE_RECURSO` e registro de ciência da resposta LAI (`RN-REC-01`, `RN-REC-02`).

## 4. Portal, painel, API, Playwright e verificação completa

- [x] 4.1 Implementar interposição de recurso LAI no portal (`POST /<slug>/recorrer`, `consultar.html`) e API pública (`POST /api/public/<slug>/manifestacoes/<protocolo>/recurso`), ação de prorrogação única em `painel_detalhe.html`, fila/decisão de recursos em `/painel/recursos` (`painel_recursos.html`) e endpoints internos (`/api/recursos/<id>/decidir`, atualização de `api/manifestacoes/<id>/acoes`), usando apenas `base_painel.html`/`base_portal.html` e componentes do kit (`RN-PRZ-04`, `RF-PRZ-06`, `RN-REC-01`, `RN-REC-02`, `RNF-VIS-01`).
- [x] 4.2 Implementar testes Playwright ponta a ponta (recurso LAI em 1ª e 2ª instâncias, prorrogação única e alertas no painel com `axe-core` sem violações), registrar `RecursoLai`, `AlertaPrazo` e `JobAgendado` no Admin, atualizar `seed_desenvolvimento` e rodar toda a suíte (`npm run css`, `ruff`, `makemigrations --check`, `check --deploy`, `seed_desenvolvimento`, `gerar_glossario_dados`, `pytest -q` contra Postgres, `openspec validate --all --strict`).
