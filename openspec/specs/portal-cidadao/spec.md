# portal-cidadao Specification

## Purpose

Define o registro, o acompanhamento e a complementação de manifestações e pedidos LAI pelo cidadão, sem login obrigatório.

## Requirements

### Requirement: RF-POR-01 Registro com protocolo e código
Ao registrar, o sistema SHALL devolver um protocolo único e um código de acesso, na tela e por e-mail quando houver e-mail.

#### Scenario: Registro identificado
- **GIVEN** um cidadão no portal do órgão
- **WHEN** ele envia uma reclamação identificada
- **THEN** recebe protocolo e código na tela e por e-mail

### Requirement: RN-POR-02 Três modos de identificação
O cidadão SHALL escolher identificada, sigilosa ou anônima; na anônima o sistema MUST NOT coletar nenhum dado pessoal.

#### Scenario: Anônima
- **GIVEN** o cidadão escolhe anônima
- **WHEN** ele envia
- **THEN** nenhum campo pessoal é exibido nem gravado e o acompanhamento é só por protocolo e código

#### Scenario: Sigilosa
- **GIVEN** o cidadão escolhe sigilosa
- **WHEN** a manifestação chega ao setor
- **THEN** o setor vê "manifestante sigiloso" e só o ouvidor vê a identidade

### Requirement: RN-POR-03 Pedido LAI exige identificação
Pedido de acesso à informação MUST NOT ser anônimo.

#### Scenario: LAI anônimo
- **GIVEN** o cidadão escolhe o tipo pedido LAI
- **WHEN** ele tenta marcar anônimo
- **THEN** a opção fica indisponível com a explicação legal

### Requirement: RF-POR-04 Consulta por protocolo
Protocolo e código válidos SHALL mostrar status, prazo e trâmites visíveis ao cidadão; combinação inválida MUST NOT revelar se o protocolo existe.

#### Scenario: Código errado
- **GIVEN** um protocolo existente
- **WHEN** alguém consulta com o código errado
- **THEN** a mensagem é a mesma de protocolo inexistente

### Requirement: RF-POR-05 Complementação
Quando a ouvidoria pede complementação, o cidadão SHALL enviar texto e anexos pela consulta do protocolo.

#### Scenario: Complemento enviado
- **GIVEN** uma manifestação aguardando complementação
- **WHEN** o cidadão envia o complemento
- **THEN** ela volta para análise e o prazo é retomado

### Requirement: RF-POR-06 Anexos seguros
Anexos MUST ter no máximo 10 MB cada, tipo verificado pelo conteúdo (pdf, imagem, vídeo curto) e upload por URL assinada.

#### Scenario: Executável disfarçado
- **GIVEN** um arquivo `.exe` renomeado para `.pdf`
- **WHEN** o cidadão anexa
- **THEN** o upload é recusado

### Requirement: RN-POR-07 Consentimento LGPD registrado
Registro com dados pessoais MUST guardar o aceite do termo, com data, hora e versão do texto.

#### Scenario: Aceite
- **GIVEN** um registro identificado
- **WHEN** ele é gravado
- **THEN** o aceite com data e versão do termo fica vinculado

### Requirement: RNF-POR-08 Proteção das rotas públicas
Rotas públicas MUST ter captcha e limite de requisições por IP.

#### Scenario: Abuso
- **GIVEN** mais de 20 registros de um mesmo IP em 10 minutos
- **WHEN** chega o próximo
- **THEN** ele é recusado com aviso para tentar depois

### Requirement: RNF-POR-09 Portal acessível e móvel
O portal MUST ter nota ≥ 95 no Lighthouse de acessibilidade, ser navegável só por teclado e funcionar em tela de 360 px.

#### Scenario: Teclado
- **GIVEN** um usuário sem mouse
- **WHEN** ele registra uma manifestação do início ao fim
- **THEN** consegue concluir só com teclado e foco visível

### Requirement: RF-POR-10 Link para a Carta de Serviços
O portal SHALL apontar para a Carta de Serviços publicada pelo órgão (o módulo de Informações vem na fase 2).

#### Scenario: Link
- **GIVEN** um órgão com a carta publicada no seu site
- **WHEN** o cidadão clica em Carta de Serviços
- **THEN** abre a carta do órgão

### Requirement: RF-POR-11 Solicitante pessoa física ou jurídica
O solicitante SHALL ser pessoa física (CPF) ou jurídica (CNPJ), com documento validado.

#### Scenario: Empresa
- **GIVEN** um comerciante reclamando em nome da empresa
- **WHEN** ele escolhe pessoa jurídica e informa o CNPJ
- **THEN** o registro guarda o solicitante como pessoa jurídica

### Requirement: RF-POR-12 Solicitante já cadastrado
No registro interno, o sistema SHALL sugerir o solicitante já existente ao digitar nome, CPF, CNPJ ou telefone, evitando duplicata.

#### Scenario: Recorrente
- **GIVEN** um solicitante com 3 manifestações
- **WHEN** o atendente digita o CPF dele
- **THEN** o sistema oferece o cadastro existente e o histórico

### Requirement: RF-POR-13 Endereço do solicitante e local da ocorrência
O sistema SHALL registrar o endereço do solicitante separado do local da ocorrência; o local SHALL aceitar CEP, parte do endereço ou ponto no mapa.

#### Scenario: Ocorrência em outro bairro
- **GIVEN** um morador do Centro relatando buraco em outro bairro
- **WHEN** ele marca o ponto no mapa
- **THEN** o local da ocorrência fica no outro bairro e o endereço dele no Centro

### Requirement: RF-POR-16 Endereço a partir da localização
Quando o cidadão enviar a localização do celular, o sistema SHALL descobrir município, endereço mais próximo e região pelo ponto (geocodificação reversa no próprio banco, com dados do IBGE), pedir confirmação e gravar o ponto exato com a precisão. A localização MUST ser usada só para o local da ocorrência.

#### Scenario: Tapa-buraco
- **GIVEN** um cidadão no celular com a localização ligada, precisão de 15 m
- **WHEN** ele marca o buraco e envia
- **THEN** o sistema mostra "Rua das Flores, perto do nº 120, Centro" para confirmar e grava o endereço e o ponto exato

#### Scenario: Precisão ruim
- **GIVEN** um ponto com precisão de 300 m
- **WHEN** o cidadão envia
- **THEN** o sistema pede para ajustar o pino no mapa antes de gravar

### Requirement: RN-POR-14 Tipo sem valor padrão
O tipo da manifestação MUST NOT vir pré-selecionado e cada tipo SHALL mostrar a sua definição legal.

#### Scenario: Sem escolha
- **GIVEN** o formulário aberto
- **WHEN** o cidadão tenta enviar sem escolher o tipo
- **THEN** o envio é recusado e as definições aparecem

### Requirement: RF-POR-15 Anônima ou sigilosa explicada
Ao escolher anônima, o sistema SHALL explicar que ela impede o retorno e oferecer a sigilosa.

#### Scenario: Escolha anônima
- **GIVEN** o cidadão marca anônima
- **WHEN** a opção é marcada
- **THEN** aparece a explicação e a sugestão de sigilosa
