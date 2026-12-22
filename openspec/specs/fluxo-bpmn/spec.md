# fluxo-bpmn Specification

## Purpose

Exibe o fluxo configurado de cada órgão como diagrama BPMN 2.0 somente leitura.

## Requirements

### Requirement: RF-BPM-01 Diagrama reflete a configuração
O diagrama SHALL ser gerado da configuração atual (etapas, setores, prazos, caminho da comissão) e MUST NOT ser editável nesta fase.

#### Scenario: Mudança de prazo
- **GIVEN** o admin muda o prazo do setor
- **WHEN** o diagrama é aberto
- **THEN** o novo prazo aparece
