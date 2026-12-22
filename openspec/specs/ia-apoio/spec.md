# ia-apoio Specification

## Purpose

Define as sugestões de IA para triagem e resposta, sempre revisadas por um servidor.

## Requirements

### Requirement: RN-IA-01 IA nunca responde sozinha
No fluxo de ouvidoria, nenhuma sugestão da IA MUST chegar ao cidadão sem aceite de um servidor; cada sugestão MUST ser registrada como aceita, editada ou rejeitada.

#### Scenario: Sugestão aceita
- **GIVEN** uma sugestão de resposta
- **WHEN** o ouvidor edita e envia
- **THEN** o cidadão recebe o texto editado e o registro marca "editada"

### Requirement: RF-IA-02 Classificação sugerida
A IA SHALL sugerir tipo, assunto, setor e urgência com acerto de assunto ≥ 80% e setor ≥ 75% no lote de referência, em menos de 5 s.

#### Scenario: Lote de referência
- **GIVEN** 100 manifestações rotuladas
- **WHEN** a IA classifica todas
- **THEN** o acerto e o tempo ficam dentro das metas

### Requirement: RNF-IA-03 Mascaramento antes do modelo
Dados pessoais MUST ser mascarados antes de qualquer envio a modelo externo.

#### Scenario: CPF no relato
- **GIVEN** um relato com CPF e telefone
- **WHEN** ele é enviado ao modelo
- **THEN** o texto enviado traz os dados mascarados

### Requirement: RF-IA-04 Transcrição de áudio
Manifestação por áudio SHALL ser transcrita para texto revisável, mantendo o áudio original anexado.

#### Scenario: Áudio no WhatsApp
- **GIVEN** um cidadão manda áudio
- **WHEN** a manifestação é registrada
- **THEN** o texto transcrito fica editável e o áudio anexado

### Requirement: RF-IA-06 Resumo da manifestação
A IA SHALL gerar um resumo de até 3 linhas do relato e dos pareceres, exibido ao servidor como sugestão.

#### Scenario: Relato longo
- **GIVEN** uma manifestação com relato de 2 páginas e 3 pareceres
- **WHEN** o ouvidor abre o detalhe
- **THEN** vê um resumo de até 3 linhas marcado como sugestão da IA

### Requirement: RF-IA-07 Sugestão de resposta consolidada
A IA SHALL propor a resposta ao cidadão a partir dos pareceres das unidades e dos modelos de resposta do órgão, para o ouvidor revisar e aprovar.

#### Scenario: Retorno das unidades
- **GIVEN** uma manifestação com pareceres de Obras e da companhia de energia
- **WHEN** o ouvidor pede sugestão de resposta
- **THEN** recebe um texto que consolida os dois pareceres no tom dos modelos do órgão, pronto para editar

### Requirement: RF-IA-08 Sugestão de destino na triagem
Quando o assunto não tiver unidade padrão ou o parecer for "fora da atribuição", a IA SHALL sugerir a unidade de destino com uma justificativa curta.

#### Scenario: Fora da atribuição
- **GIVEN** um parecer "fora da atribuição" de Parques e Jardins
- **WHEN** a manifestação volta para a triagem
- **THEN** a IA sugere Obras com a justificativa e o ouvidor confirma ou troca
