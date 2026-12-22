# configuracao-orgao Specification

## Purpose

Permite que cada órgão adapte nomes, formulário, prazos e identidade sem mudar código e sem violar os campos legais.

## Requirements

### Requirement: RF-CFG-01 Nomes de status por órgão
Cada órgão SHALL poder renomear os status exibidos sem alterar o status interno nem as regras de transição.

#### Scenario: Status renomeado
- **GIVEN** o órgão renomeia `em_analise` para "Em apuração"
- **WHEN** o cidadão consulta o protocolo
- **THEN** ele vê "Em apuração" e as regras de prazo continuam as mesmas

### Requirement: RF-CFG-02 Formulário configurável
O admin SHALL adicionar campos extras de texto, lista e data, com condição de exibição por tipo ou público, sem remover os campos legais fixos.

#### Scenario: Campo condicional
- **GIVEN** um campo "Unidade de saúde" condicionado ao assunto Saúde
- **WHEN** o cidadão escolhe o assunto Saúde
- **THEN** o campo aparece; em outro assunto, não aparece

#### Scenario: Campo legal
- **GIVEN** o admin editando o formulário
- **WHEN** ele tenta remover o campo de relato
- **THEN** o sistema não permite

### Requirement: RN-CFG-03 Registro imutável
Depois de registrada, o conteúdo original de uma manifestação MUST NOT ser editável por ninguém; correções entram como novo trâmite.

#### Scenario: Tentativa de edição
- **GIVEN** uma manifestação registrada
- **WHEN** o ouvidor tenta alterar o relato original
- **THEN** o sistema recusa e oferece registrar uma nota ou reclassificação

### Requirement: RF-CFG-04 Prazos e feriados configuráveis
Cada órgão SHALL configurar prazos, contagem em dias corridos ou úteis e seus feriados, partindo dos padrões legais.

#### Scenario: Município com regra própria
- **GIVEN** um órgão que define 15 dias para o setor
- **WHEN** uma manifestação é encaminhada
- **THEN** o prazo do setor usa 15 dias, não o padrão de 20

### Requirement: RF-CFG-05 Identidade visual por órgão
Portal e painel SHALL usar nome, brasão e cores configurados pelo órgão, mantendo contraste mínimo WCAG AA.

#### Scenario: Cor de baixo contraste
- **GIVEN** o admin escolhe uma cor primária com contraste insuficiente
- **WHEN** ele salva
- **THEN** o sistema avisa e não aplica a cor
