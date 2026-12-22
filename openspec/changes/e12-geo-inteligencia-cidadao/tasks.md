# Tasks — E12: Geo-inteligência, ROI executivo e experiência do cidadão

## 1. Testes de aceite primeiro (ATDD)

- [x] 1.1 Criar suítes ATDD (`web/geointeligencia/tests/test_rls_e_schema_e12.py` e `web/geointeligencia/tests/test_aceite_e12_geo_inteligencia.py`) cobrindo `RF-GEO-01` a `RF-GEO-08`, sigilo de denúncias, RLS sob `ouvidoria_app`, 3FN e comentários, confirmando fase vermelha inicial.

## 2. App `geointeligencia`, migrações e RLS

- [x] 2.1 Criar app `web/geointeligencia`, registrar em `INSTALLED_APPS`, criar models 3FN (`ApoioGeografico`, `AlertaCriseTerritorial`, `RotaRegional`, `BoletimExecutivo`, `EvidenciaResolucao`) com 100% de `db_comment`, gerar `0001_initial.py` e criar `0002_rls_triggers_geointeligencia.py`; aplicar `migrate` e `gerar_glossario_dados`.

## 3. Serviços e integração no registro

- [x] 3.1 Implementar `web/geointeligencia/servicos.py` (Haversine, chamados próximos, apoio em 1 clique, mapas de clusters/calor, alerta de crise, ponto-em-polígono + rota regional, triagem multimodal mascarada, termômetro ROI, boletim semanal e carteira de impacto), comando `gerar_boletim_semanal` e gancho geográfico em `web/manifestacoes/servicos.py`.

## 4. Views, APIs, templates, rotas e verificação completa

- [x] 4.1 Implementar `web/geointeligencia/views.py`, `admin.py`, templates `painel_geo.html` e `portal_mapa.html` (zero CDN), blocos integrados em `nova_manifestacao.html` e `consultar.html`, rotas em `config/urls.py` e atalhos no menu.
- [x] 4.2 Executar verificação completa (`npm run css`, `ruff`, `makemigrations --check`, `check --deploy`, `gerar_glossario_dados`, `pytest -q geointeligencia/tests/`, `openspec validate --all --strict`), migrar Supabase e publicar na Vercel.
