# 0003 – Incorporar os requisitos do edital da URBAM e usar Cytoscape.js no grafo de vínculos

**Data:** 2026-12-10 · **Status:** aceita

## Contexto
O pregão LCE 103/2026 da URBAM (ouvidoria e canal de denúncias SaaS) traz uma prova de conceito com 50 itens,
32 eliminatórios. Sete deles não estavam no plano. O Carlos definiu como fundamentais a tramitação entre setores,
colaboradores e entes externos (já existia no software antigo dele) e o vínculo entre manifestações representado em grafo.

## Decisão
- Os 50 itens viram o checklist de aceite do MVP (`docs/aceite/poc-urbam.md`).
- Nova entrega E10 (denúncias, comissão de apuração, pseudonimização e grafo de vínculos); tramitação ampla e
  mensagens internas entram na E3; status e formulário configuráveis na E1; indicadores de integridade na E6.
- O MVP passa de 5 para 6 semanas.
- Grafo com **Cytoscape.js** servido pelo próprio projeto (sem CDN), sempre acompanhado de lista textual dos vínculos
  para acessibilidade.

## Consequências
- O MVP cobre os 32 eliminatórios de um edital real e abre o mercado de estatais (Lei 13.303/2016).
- Cytoscape.js adiciona cerca de 440 KB, carregados só na tela da manifestação.
