# Design — E12: Geo-inteligência, ROI executivo e experiência do cidadão

## Contexto e objetivo

Entregar as 8 evoluções disruptivas sobre a base geoespacial, analítica e de IA já entregue (E0–E11), mantendo rigorosamente as regras de arquitetura do `AGENTS.md`: 3FN sem JSONB, 100% `db_comment`, isolamento multi-órgão em duas camadas (`OrgaoManager` + RLS sob `ouvidoria_app`) e zero CDN.

## Decisões de arquitetura

1. **App dedicado `web/geointeligencia/` com 5 tabelas 3FN:**
   - `ApoioGeografico` (`apoios_geograficos`): apoios/reivindicações em 1 clique vinculados a uma manifestação pública próxima.
   - `AlertaCriseTerritorial` (`alertas_crise_territorial`): detecção automática de picos de ocorrências no mesmo raio em janela de horas.
   - `RotaRegional` (`rotas_regionais`): mapeamento `orgao + regiao + assunto (opcional) -> unidade` para roteamento automático por polígono.
   - `BoletimExecutivo` (`boletins_executivos`): resumo semanal persistido com top 3 regiões, gargalos vencendo, destaque positivo e texto pronto para envio.
   - `EvidenciaResolucao` (`evidencias_resolucao`): registros "antes" e "depois" com controle de visibilidade pública (proibido `publica=True` para `denuncia`).
2. **Privacidade e sigilo (`RN-DEN-01`, LGPD):**
   - Chamados próximos (`RF-GEO-01`) e mapa público de transparência (`RF-GEO-02`) **nunca** retornam manifestações do tipo `denuncia` nem dados pessoais. No mapa público, coordenadas são arredondadas em 3 casas decimais (~110 m).
   - Evidências de resolução (`RF-GEO-08`) bloqueiam publicação (`publica=True`) quando a manifestação é `denuncia`.
   - Triagem multimodal (`RF-GEO-05`) mascara CPF, CNPJ, e-mail e telefone antes da classificação e não envia resposta ao cidadão.
3. **Zero CDN:**
   - O mapa de calor/clusters do painel e o mapa público de transparência são renderizados em SVG interativo nativo + Tailwind/Alpine.js, sem dependência de scripts externos.

## Riscos e cuidados

- Garantir que `registrar_manifestacao` só execute roteamento regional e alerta de crise quando `local_lat` e `local_lng` forem fornecidos (preservando 100% dos fluxos existentes).
- Garantir que toda tabela nova tenha `GRANT`, `ENABLE/FORCE ROW LEVEL SECURITY`, `CHECK` constraints e trigger de auditoria.

## Plano de verificação

- ATDD em `web/geointeligencia/tests/test_rls_e_schema_e12.py` e `web/geointeligencia/tests/test_aceite_e12_geo_inteligencia.py`.
- `npm run css`, `migrate`, `gerar_glossario_dados`, `ruff`, `makemigrations --check`, `check --deploy`, `pytest -q geointeligencia/tests/` e `openspec validate --all --strict`.
