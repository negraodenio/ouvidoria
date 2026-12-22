# Tasks — E6: Relatórios, camada analítica, exportações e relatório anual

## 1. Testes de aceite primeiro (ATDD)

- [x] 1.1 Transformar todos os cenários de `relatorios` em suítes de aceite que falham inicialmente (`web/relatorios/tests/test_aceite_e6_relatorios.py`, `web/relatorios/tests/test_rls_e_camada_analitica_e6.py` e `web/relatorios/tests/test_aceite_e6_painel_e2e.py`), cobrindo `RF-REL-01` (indicadores batem exatamente com SQL de referência), `RF-REL-02` (exportação CSV, XLSX, PDF e DOCX com mesmos números da tela + auditoria/base estruturada), `RN-REL-03` (dados abertos sem dado pessoal nem relato), `RF-REL-04` (relatório anual Lei 13.460 art. 15 em um clique) e `RNF-REL-06` (papel `ouvidoria_analitico` somente leitura em `analitico`, interrupção por `statement_timeout` e ausência total de colunas pessoais nas views analíticas), confirmando fase vermelha antes da implementação.

## 2. Novo app `relatorios`, camada analítica (`analitico`), `PainelSalvo` e RLS (após aprovação)

- [x] 2.1 Criar o app `web/relatorios`, registrá-lo em `INSTALLED_APPS` e criar o model 3FN `PainelSalvo` (`paineis_salvos`) com 100% de `db_comment` (`relatorios/migrations/0001_initial.py`) para painéis salvos pelo órgão (`RF-REL-01`).
- [x] 2.2 Criar `relatorios/migrations/0002_camada_analitica_e_rls.py` criando o schema `analitico`, o papel `ouvidoria_analitico` (somente leitura, sem acesso a `public`), as materialized views e views seguras com `app.orgao_id` e zero colunas pessoais, a função `analitico.atualizar_camada_analitica()`, 100% de comentários SQL no Postgres e políticas `ENABLE/FORCE ROW LEVEL SECURITY` + auditoria em `paineis_salvos`; atualizar `docs/glossario-dados.md` e validar com `test_rls_e_camada_analitica_e6.py` (`RNF-REL-06`, `RNF-DAD-02`).

## 3. Executor analítico, indicadores, dados abertos, relatório anual e exportadores

- [x] 3.1 Implementar `web/relatorios/servicos_analiticos.py` (`executar_consulta_analitica` com `SET LOCAL ROLE ouvidoria_analitico`, `READ ONLY` e `statement_timeout`, `atualizar_camada_analitica`, `calcular_indicadores_painel`, `listar_dados_abertos` sem dado pessoal e `gerar_dados_relatorio_anual` Lei 13.460 art. 15 + indicadores de integridade) e comando `python manage.py atualizar_analitico` (`RF-REL-01`, `RN-REL-03`, `RF-REL-04`, `RNF-REL-06`).
- [x] 3.2 Implementar `web/relatorios/exportadores.py` gerando arquivos válidos em CSV (UTF-8 BOM), XLSX (OOXML multi-abas), DOCX (OOXML), PDF multipágina (incluindo relatório anual art. 15 em 1 clique) e pacote ZIP estruturado (auditoria e base do órgão), além dos CRUDs de `PainelSalvo` em `web/relatorios/servicos_paineis.py` (`RF-REL-02`, `RF-REL-04`).

## 4. Painel gerencial, API `/api/relatorios/*`, Admin, seed e verificação completa

- [x] 4.1 Implementar `web/relatorios/forms.py`, `web/relatorios/views.py` (`painel_relatorios` em `/painel/relatorios` e `api_relatorios` em `/api/relatorios/<tipo>`), templates acessíveis usando apenas `base_painel.html` e componentes do kit (`painel_relatorios.html`), rotas em `web/config/urls.py` e link no menu do painel (`painel_comum.py` e `views_acesso.py`) (`RF-REL-01`..`RF-REL-04`, `RNF-VIS-01`).
- [x] 4.2 Implementar testes Playwright ponta a ponta (acesso como `GESTOR` em `/painel/relatorios`, salvar filtro, baixar exportações/relatório anual e validar `axe-core` com 0 violações em 1280px), registrar `PainelSalvo` no Admin, atualizar `seed_desenvolvimento.py` (populando `PainelSalvo` demonstrativo e atualizando a camada `analitico`) e executar toda a suíte (`npm run css`, `ruff`, `makemigrations --check`, `check --deploy`, `seed_desenvolvimento` 2x, `atualizar_analitico`, `gerar_glossario_dados`, `pytest -q` contra Postgres, `openspec validate --all --strict`).
