# geo-inteligencia Specification

## Purpose

Agrega geo-inteligência territorial, triagem assistida multimodal, termômetro de ROI, boletim executivo semanal e carteira de impacto ao VOX.ia sem comprometer sigilo ou isolamento multi-órgão.

## Requirements

### Requirement: RF-GEO-01 Anti-duplicidade com apoio em 1 clique
O sistema SHALL localizar manifestações públicas abertas próximas por raio geográfico e permitir apoiar o mesmo ponto em 1 clique sem duplicar protocolo.

#### Scenario: Chamado próximo
- **GIVEN** uma reclamação aberta com coordenadas em um raio de 200 m e menos de 30 dias
- **WHEN** outro cidadão informa coordenadas próximas e clica em apoiar
- **THEN** o apoio é registrado no mesmo protocolo e denúncias nunca são exibidas

### Requirement: RF-GEO-02 Mapa territorial de clusters e transparência pública
O painel SHALL agrupar manifestações georreferenciadas em clusters territoriais e o portal público SHALL exibir versão anonimizada sem denúncias nem dados pessoais.

#### Scenario: Transparência sem sigilo
- **GIVEN** uma reclamação e uma denúncia com coordenadas
- **WHEN** o mapa público de transparência é gerado
- **THEN** apenas a reclamação aparece com coordenadas arredondadas

### Requirement: RF-GEO-03 Alerta preventivo de crise local
Quando atingido o limiar de ocorrências no mesmo raio e janela de tempo, o sistema SHALL registrar alerta preventivo de crise territorial.

#### Scenario: Pico local
- **GIVEN** um limiar de 3 ocorrências em 300 m e 24 horas
- **WHEN** a terceira ocorrência próxima é registrada
- **THEN** um alerta de crise territorial é aberto automaticamente

### Requirement: RF-GEO-04 Roteamento automático por polígono regional
Quando a coordenada pertencer ao polígono de uma `Regiao` com `RotaRegional` ativa, o sistema SHALL preencher a região e encaminhar automaticamente à unidade responsável.

#### Scenario: Polígono regional
- **GIVEN** uma região com polígono GeoJSON/WKT e rota configurada para a regional
- **WHEN** uma manifestação é registrada dentro do polígono
- **THEN** a região é associada e o encaminhamento automático é criado

### Requirement: RF-GEO-05 Triagem multimodal mascarada
O serviço de triagem assistida SHALL aceitar texto, áudio e coordenadas, mascarando dados pessoais antes de sugerir assunto, unidade, urgência e região.

#### Scenario: Mascaramento prévio
- **GIVEN** um relato contendo CPF e e-mail
- **WHEN** a triagem multimodal é executada
- **THEN** o texto processado sai mascarado e retorna sugestões sem enviar resposta automática

### Requirement: RF-GEO-06 Termômetro de ROI por secretaria
O painel SHALL calcular tempo médio de resolução por unidade, índice de reiteração, demandas resolvidas no prazo e economia estimada.

#### Scenario: Indicadores ROI
- **GIVEN** manifestações respondidas e reiteradas no órgão
- **WHEN** o gestor consulta o termômetro de ROI
- **THEN** o cálculo retorna tempo médio por secretaria, taxa de reiteração e economia estimada

### Requirement: RF-GEO-07 Boletim executivo semanal
O sistema SHALL gerar e persistir boletim executivo semanal com top 3 regiões, gargalos vencendo, destaque positivo e texto pronto para envio.

#### Scenario: Geração do boletim
- **GIVEN** manifestações ativas e respondidas nos últimos 7 dias
- **WHEN** o boletim semanal é gerado
- **THEN** o registro é persistido com texto pronto para e-mail ou WhatsApp

### Requirement: RF-GEO-08 Carteira de impacto antes e depois
A manifestação SHALL permitir anexar evidências de "antes" e "depois", exibindo impacto total ao cidadão e bloqueando publicação quando for denúncia.

#### Scenario: Bloqueio de denúncia pública
- **GIVEN** uma manifestação do tipo denúncia
- **WHEN** alguém tenta publicar evidência de resolução como pública
- **THEN** o sistema recusa a operação
