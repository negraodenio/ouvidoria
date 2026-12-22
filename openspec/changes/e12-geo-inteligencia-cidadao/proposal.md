# Proposal: E12 – Geo-inteligência, ROI executivo e experiência do cidadão

**Fase:** Inovação / Pós-MVP

## Why

O VOX.ia já armazena `local_lat`, `local_lng`, `local_precisao_metros`, `regiao` e `local_ocorrencia`. Explorar esses dados com geo-inteligência, triagem assistida, termômetro de ROI e transparência de resultado reduz duplicidades, acelera equipes de campo e aumenta a confiança do cidadão.

## What Changes

Adiciona os requisitos RF-GEO-01 a RF-GEO-08 no novo app `web/geointeligencia/`, em 3FN (zero JSONB, 100% `db_comment`, RLS em duas camadas sob `ouvidoria_app`, zero CDN).

**Fora desta mudança:** servidor próprio de tiles cartográficos e integração com Defesa Civil externa via API real.

## Capabilities

### New Capabilities

- `geo-inteligencia`: Anti-duplicidade com apoio em 1 clique, mapa territorial de clusters/calor, alerta preventivo de crise, roteamento por polígono regional, triagem multimodal mascarada, termômetro ROI, boletim executivo semanal e carteira de impacto "antes e depois".

### Modified Capabilities

Nenhuma.

## Impact

Código em `web/geointeligencia/`, `web/manifestacoes/` (gancho geográfico no registro, card de chamados próximos em `/nova` e carteira de impacto em `/consultar`), `web/config/` e `web/templates/geointeligencia/`.
