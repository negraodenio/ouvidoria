# Tasks — E9: Preparação para a prova de conceito, migração e encerramento

## 1. Testes de aceite primeiro (ATDD)

- [x] 1.1 Criar suítes de aceite ATDD que falham inicialmente (`web/migracao/tests/test_aceite_e9_migracao_lgpd.py`, `web/migracao/tests/test_rls_e_schema_e9.py` e `web/migracao/tests/test_ensaio_poc_vila_esperanca.py`) cobrindo `RF-MIG-01` (CSV com linha válida e linha sem data recusada com motivo), `RF-MIG-02` e `RN-MIG-03` (exportação confirmada + exclusão comprovada do órgão + termo em PDF), `RNF-CON-01` (dados de 1 titular sem vazar terceiros), `RNF-CON-02` (anonimização após retenção preservando estatísticas analíticas), RLS/3FN/comentários das novas tabelas e seed Vila Esperança + ensaio PoC, confirmando fase vermelha antes da implementação.

## 2. App `migracao`, ajuste histórico em `manifestacoes`, retenção e RLS (após aprovação)

- [x] 2.1 Ajustar `Manifestacao.criado_em` (`auto_now_add=True` -> `default=timezone.now`, mantendo trigger imutável no `UPDATE`) em `manifestacoes/migrations/0007_criado_em_default_now.py` e adicionar `retencao_dados_meses` em `OrgaoConfiguracao` (`nucleo/migrations/0006_configuracao_e9_retencao.py`).
- [x] 2.2 Criar o app `web/migracao`, registrá-lo em `INSTALLED_APPS`, implementar os models 3FN (`LoteImportacao`, `LinhaImportacaoRecusada`, `ProtocoloDevolucaoExclusao`) com 100% de `db_comment` (`migracao/migrations/0001_initial.py`) e aplicar RLS + auditoria + constraints em `migracao/migrations/0002_rls_triggers_migracao.py`, atualizando `docs/glossario-dados.md` e validando `test_rls_e_schema_e9.py`.

## 3. Serviços de importação CSV, LGPD, exclusão comprovada e seed Vila Esperança

- [x] 3.1 Implementar `web/migracao/servicos_importacao.py` (`importar_manifestacoes_csv` e `exportar_relatorio_recusadas_csv`) e comando `python manage.py importar_csv_legado` (`RF-MIG-01`).
- [x] 3.2 Implementar `web/migracao/servicos_lgpd.py` (`exportar_dados_titular`, `anonimizar_dados_retencao` + comando `anonimizar_dados_retencao`) e `web/migracao/servicos_encerramento.py` (`confirmar_exportacao_orgao`, `executar_exclusao_comprovada_orgao`, emissão do Termo de Exclusão em PDF) (`RNF-CON-01`, `RNF-CON-02`, `RF-MIG-02`, `RN-MIG-03`).
- [x] 3.3 Implementar o comando idempotente `python manage.py seed_vila_esperanca` criando o cenário completo da Prefeitura de Vila Esperança (`12` setores, `40` assuntos, `300` manifestações em `6` meses cobrindo todos os estados + camada `analitico`).

## 4. Painel `/painel/migracao`, documentos PoC, ensaio ponta a ponta e verificação completa

- [x] 4.1 Implementar `web/migracao/forms.py`, `web/migracao/views.py` (`/painel/migracao` exclusivo de `ADMIN_ORGAO`), template acessível (`web/templates/migracao/painel_migracao.html` usando apenas `base_painel.html` e kit de componentes), rota em `web/config/urls.py`, atalho no menu (`painel_comum.py` e `views_acesso.py`) e registro em `web/migracao/admin.py`.
- [x] 4.2 Criar `docs/aceite/roteiro-demo-vila-esperanca.md` e `docs/aceite/checklist-conformidade-mvp.md`, atualizar a coluna `Situação` em `docs/aceite/poc-urbam.md`, validar ensaio Playwright + `axe-core` (0 violações em 1280px) + checagem de desempenho da fila e executar toda a suíte (`npm run css`, `ruff`, `makemigrations --check`, `check --deploy`, `seed_desenvolvimento`, `seed_vila_esperanca`, `gerar_glossario_dados`, `pytest -q` completo contra Postgres, `openspec validate --all --strict`).
