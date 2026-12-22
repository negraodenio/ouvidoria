# Tasks — E3: Painel do ouvidor e do setor, com tramitação

## 1. Testes de aceite primeiro (ATDD)

- [x] 1.1 Transformar todos os 27 cenários de `atendimento-interno` e `tramitacao` em suítes de aceite que falham inicialmente (`web/manifestacoes/tests/test_aceite_e3_atendimento.py`, `web/manifestacoes/tests/test_aceite_e3_tramitacao.py` e `web/manifestacoes/tests/test_aceite_e3_painel_e2e.py`), citando cada requisito (`RN-ATE-01` a `RN-ATE-12`, `RF-ATE-02` a `RF-ATE-13`, `RF-TRA-01` a `RF-TRA-10`) e verificando falha esperada antes da implementação.

## 2. Esquema 3FN, migrações, RLS e permissões (após aprovação)

- [x] 2.1 Adicionar configurações de reabertura e roteamento em `OrgaoConfiguracao` (`nucleo/migrations/0003_configuracao_e3_tramitacao.py`) e os 9 models + campos de `e3` em `manifestacoes` com `db_comment` em 100% das tabelas/colunas (`manifestacoes/migrations/0003_tramitacao_atendimento.py`), atualizando `web/nucleo/permissoes.py` com as novas ações do painel e tramitação (`RN-ATE-03`, `RN-ATE-09`, `RN-ATE-12`, `RF-ATE-13`, `RF-TRA-05`, `RF-TRA-06`).
- [x] 2.2 Criar migração SQL `manifestacoes/migrations/0004_rls_triggers_e3.py` com `ENABLE/FORCE ROW LEVEL SECURITY` para `ouvidoria_app`, `CHECK` de estados válidos/despacho/auto-vínculo/motivo, trigger imutável em `acessos_dados_pessoais`, auditoria e comentários SQL; adicionar testes de isolamento multi-órgão e cobertura de comentários em `web/manifestacoes/tests/test_rls_e_schema_e3.py` e atualizar `docs/glossario-dados.md`.

## 3. Motor de estados, atendimento e cadeia de tramitação

- [x] 3.1 Implementar `web/manifestacoes/servicos_fluxo.py` (`executar_acao()`, matriz de transições e papéis, 5 situações configuráveis + semáforo, resposta intermediária, resposta conclusiva consolidada com justificativa quando houver pendentes, reclassificação com classificação original preservada, juntada de duplicadas, arquivamento e reabertura dentro do prazo) (`RN-ATE-01`, `RF-ATE-03`, `RN-ATE-04`, `RN-ATE-05`, `RN-ATE-09`, `RN-ATE-10`).
- [x] 3.2 Implementar `web/manifestacoes/servicos_tramitacao.py` (múltiplos destinos internos/pessoa/ente externo, encaminhamento automático por assunto no modo sugerir/direto integrado ao `registrar_manifestacao()`, reencaminhamento em cadeia, retorno pela cadeia inversa, devolução, parecer estruturado, despacho obrigatório, vínculo manual e link seguro de uso único/expiração para ente externo com versão pseudonimizada) (`RF-ATE-13`, `RF-TRA-01` a `RF-TRA-10`).
- [x] 3.3 Implementar `web/manifestacoes/servicos_atendimento.py` (filtros combinados e paginação da fila, atendimento presencial/telefônico, CRUD e renderização de modelos de resposta com `{nome}`, `{protocolo}`, `{prazo}`, registro de ciência na primeira abertura, troca e leitura de mensagens internas invisíveis ao cidadão, máscara para respondente e revelação sob demanda auditada para ouvidor) (`RF-ATE-02`, `RN-ATE-06`, `RF-ATE-07`, `RF-ATE-08`, `RF-ATE-11`, `RN-ATE-12`, `RF-TRA-04`).

## 4. Painel HTMX, rotas internas, link externo e verificação ponta a ponta

- [x] 4.1 Implementar formulários, views HTML/HTMX (`/painel/fila`, `/painel/manifestacoes/<id>`, `/painel/registrar`, `/painel/modelos`, `/externo/encaminhamento/<token>`), endpoints JSON (`/api/manifestacoes`, `/api/manifestacoes/<id>`, `/api/manifestacoes/<id>/acoes`, `/api/manifestacoes/<id>/revelar-solicitante`, `/api/manifestacoes/<id>/mensagens`, `/api/mensagens/<id>/ler`, `/api/manifestacoes/<id>/vinculos`) e templates usando apenas `base_painel.html` + componentes do kit (`RF-ATE-02`..`RF-TRA-10`, `RNF-VIS-01`).
- [x] 4.2 Implementar testes Playwright ponta a ponta (ciclo completo do diagrama, cadeia Ouvidoria → Obras → Ente Externo → Obras → Ouvidoria com link seguro e expiração, acessibilidade com `axe-core` sem violações), registrar os novos models no Admin, atualizar `seed_desenvolvimento` (incluindo modelos de resposta e massa para fila filtrada) e executar toda a suíte (`ruff`, `makemigrations --check`, `pytest -q` contra Postgres, `npm run css`, `check --deploy`, `gerar_glossario_dados`, `openspec validate --all --strict`).
