# Ouvidoria SaaS – o que os editais pedem

Nov 26, 2026 · @Carlos Negrao

O produto que mais vende hoje não é uma ouvidoria isolada. É um **núcleo de ouvidoria e e-SIC bem feito, com WhatsApp e IA na frente**, vendido por dispensa até R$ 65.492,11 por ano e pronto para passar numa prova de conceito.

Base: 50 editais com documentos legíveis no PNCP. São 16 recebendo propostas hoje e 34 encerrados desde março de 2026. Li o edital, o termo de referência e os anexos de cada um e contei quais funcionalidades aparecem.

- **Ouvidoria pura é minoria.** Só 9 dos 50 têm ouvidoria ou atendimento ao cidadão como objeto principal. Outros 28 compram a ouvidoria dentro de um pacote (portal, diário oficial, transparência, protocolo). Os 13 restantes são WhatsApp/omnicanal com chatbot, a categoria que mais cresce.
- **O básico é igual em todos.** Treinamento e suporte (90%), LGPD (86%), hospedagem com backup (80%), perfis de acesso e API (78%), e-SIC, anexos e acessibilidade (76%).
- **70% exigem prova de conceito.** Quem não demonstra o sistema funcionando ao vivo é desclassificado, mesmo com o menor preço.
- **Compra dedicada ainda é instável.** 4 dos 9 editais de ouvidoria pura foram revogados ou suspensos.

## Editais abertos hoje

Hoje, 14 editais do tema estão recebendo propostas, 4 deles com aderência ALTA. A tabela está em ordem de encerramento. Os 34 encerrados entraram só na contagem de funcionalidades.

| Encerra | Órgão | Modalidade | Valor estimado (R$) | Aderência | O que compra |
| --- | --- | --- | --- | --- | --- |
| 27/11 | [Concórdia/SC](https://pncp.gov.br/app/editais/83024257000100/2026/505) | Pregão | 1.520.893,60 | MÉDIA | Comunicação interna/externa, processos digitais e central de atendimento (SaaS) |
| 27/11 | [Cairu/BA](https://pncp.gov.br/app/editais/14235907000144/2026/131) | Dispensa | 65.387,96 | MÉDIA | Portal, transparência, acesso à informação e publicações oficiais |
| 30/11 | [Câmara de Jaguaré/ES](https://pncp.gov.br/app/editais/31787922000114/2026/26) | Dispensa | 64.860,00 | BAIXA | Pacote legislativo com ouvidoria e e-SIC |
| 01/12 | [Tauá/CE](https://pncp.gov.br/app/editais/07849532000147/2026/96) | Pregão | 117.185,04 | MÉDIA | Site, ouvidoria e diário oficial |
| 04/12 | [Quirinópolis/GO](https://pncp.gov.br/app/editais/02056737000151/2026/378) | Pregão (SRP) | 231.136,50 | ALTA | Atendimento digital ao cidadão por WhatsApp (API oficial), painel web e app |
| 07/12 | [Câmara de Itu/SP](https://pncp.gov.br/app/editais/50793660000145/2026/175) | Pregão | 1.221.000,00 | BAIXA | Processos eletrônicos e portal LAI |
| 09/12 | [Assembleia Legislativa/RS](https://pncp.gov.br/app/editais/88243688000181/2026/102) | Pregão (SRP) | 6.267.999,99 | ALTA | 9 módulos: WhatsApp com IA, app cidadão com IA, portal, disparos, painel, plataforma municipalista |
| 10/12 | [CISREC, Matozinhos/MG](https://pncp.gov.br/app/editais/01272081000141/2026/62) | Pregão (SRP) | 5.325.516,30 | BAIXA | Gestão de documentos com atendimento ao cidadão, para municípios consorciados |
| 11/12 | [URBAM, São José dos Campos/SP](https://pncp.gov.br/app/editais/45693777000702/2026/189) | Concorrência | 67.656,00 | ALTA | Ouvidoria e canal de denúncias SaaS |
| 14/12 | [Capim Grosso/BA](https://pncp.gov.br/app/editais/13230982000150/2026/206) | Pregão | não informado | MÉDIA | Diário oficial, transparência e ferramentas de atendimento ao cidadão |
| 15/12 | [Pompéu/MG](https://pncp.gov.br/app/editais/18296681000142/2026/253) | Pregão (SRP) | 251.398,87 | MÉDIA | Comunicação digital, mensagens e atendimento multicanal |
| 15/12 | [Defensoria Pública/PA](https://pncp.gov.br/app/editais/34639526000138/2026/32) | Pregão (SRP) | 12.397.966,50 | MÉDIA | WhatsApp e web com chatbot de IA generativa e integração ao GLPI |
| 16/12 | [Mariana/MG](https://pncp.gov.br/app/editais/18295303000144/2026/339) | Pregão (SRP) | 1.454.014,43 | ALTA\* | Sistema de ouvidoria **mais operação**: atendentes, 2 pontos físicos, 0800 |
| 16/12 | [Indaial/SC (saúde)](https://pncp.gov.br/app/editais/11355483000163/2026/103) | Pregão | 64.259,33 | BAIXA | WhatsApp com IA e fila de atendimento para a saúde |

\*Mariana é terceirização do atendimento, não só software. O valor saiu do termo de referência, porque a API ainda não o publicou. A dispensa de Santo Antônio de Posse/SP (licença de ouvidoria digital) está suspensa.

## Lista de funcionalidades

O MVP precisa de 24 itens para passar na prova de conceito. Eles cobrem o núcleo de ouvidoria/e-SIC, o canal WhatsApp básico e a conformidade exigida em quase todo edital. O % é a fração dos 50 editais em que o item aparece no texto (contagem automática por expressões; trate como ordem de grandeza). As colunas O, W e P contam por grupo: ouvidoria pura (9), WhatsApp/omnicanal (13) e pacote (28).

### 1. MVP: sem isto não passa na prova de conceito

| Funcionalidade | % | O / W / P | Observação |
| --- | --- | --- | --- |
| e-SIC: pedido de acesso à informação (LAI 12.527) | 76% | 6 / 5 / 27 | Quase obrigatório em pacote; venda ouvidoria e e-SIC sempre juntos |
| Anexos na manifestação (foto, vídeo, documento) | 76% | 8 / 7 / 23 |  |
| Tramitação entre setores (encaminhar, devolver, redistribuir) | 68% | 4 / 8 / 22 |  |
| Pedido de complementação ao cidadão | 68% | 5 / 8 / 21 | Suspende o prazo |
| Recurso em 1ª e 2ª instância (LAI) | 66% | 5 / 9 / 19 |  |
| Prazos legais com alerta: Lei 13.460 (30+30 dias) e LAI (20+10) | 64% | 6 / 5 / 21 | Contagem em dias corridos, com prorrogação justificada |
| Relatórios estatísticos (tipo, assunto, setor, prazo, canal) | 62% | 5 / 8 / 18 |  |
| Manifestação anônima | 58% | 5 / 5 / 19 |  |
| Protocolo e consulta de andamento pelo cidadão | 56% | 3 / 6 / 19 | Sem login, por número e código |
| Painel de indicadores em tempo real | 56% | 6 / 7 / 15 | Peça central da demonstração |
| Exportação e dados abertos (CSV, XLS, PDF) | 54% | 4 / 2 / 21 |  |
| Classificação por tipo e assunto | 42% | 4 / 3 / 14 | Tipos: reclamação, denúncia, sugestão, elogio, solicitação (38%) |
| Notificação do andamento por e-mail, SMS ou WhatsApp | 42% | 3 / 4 / 14 |  |
| Pesquisa de satisfação após a resposta | 34% | 2 / 4 / 11 |  |
| Histórico da manifestação | 32% | 3 / 2 / 11 |  |
| Canal WhatsApp | 66% | 7 / 12 / 14 | Está em 7 dos 9 editais de ouvidoria pura |
| LGPD (base legal, acesso restrito a dados pessoais) | 86% | 8 / 11 / 24 |  |
| Hospedagem em nuvem com backup | 80% | 6 / 9 / 25 |  |
| Perfis e permissões por usuário e setor | 78% | 6 / 10 / 23 |  |
| API para integração | 78% | 5 / 10 / 24 |  |
| Acessibilidade (eMAG/WCAG, VLibras, alto contraste) | 76% | 8 / 6 / 24 |  |
| Responsivo no celular | 68% | 5 / 7 / 22 |  |
| Trilha de auditoria | 60% | 3 / 7 / 20 |  |
| SLA de disponibilidade ≥ 99% | 60% | 6 / 6 / 18 | A URBAM desconta 5% a 20% da mensalidade abaixo de 99% |

### 2. Diferencial: pesa na escolha e quase ninguém entrega bem

| Funcionalidade | % | O / W / P | Por que importa |
| --- | --- | --- | --- |
| WhatsApp pela API oficial da Meta (BSP) | 26% | 2 / 9 / 2 | Exigido em 9 dos 13 editais de WhatsApp; precisa de BSP próprio ou parceiro |
| Chatbot com transbordo para atendente e fila multiagente | 28–30% | 4 / 7–10 / 2–3 | O formato padrão dos editais de WhatsApp |
| Triagem e classificação automática por IA | 32% | 3 / 3 / 10 | Economiza o tempo do ouvidor; ótimo na demonstração |
| IA generativa respondendo com base na Carta de Serviços | 24% | 3 / 5 / 4 | Assembleias e Defensoria já pedem |
| Omnicanal: WhatsApp, web, e-mail, telefone e presencial numa fila só | 32% | 3 / 8 / 5 |  |
| App nativo Android/iOS | 50% | 5 / 5 / 15 | Comece com PWA e publique nas lojas por um empacotador |
| Geolocalização e mapa das ocorrências | 48% | 5 / 4 / 15 | Abre a porta para zeladoria |
| Agendamento de atendimento | 48% | 5 / 7 / 12 |  |
| Registro de atendimento presencial e telefônico pelo servidor | 34–36% | 4 / 6 / 8 | Um balcão só para todos os canais |
| Carta de Serviços ao Usuário | 36% | 2 / 2 / 14 | Obrigação da Lei 13.460; alimenta o chatbot |
| Disparo segmentado de comunicados | 40% | 4 / 9 / 7 | Vende para a comunicação do prefeito |
| Devolução dos dados ao fim do contrato | 42% | 2 / 5 / 14 | Transforme em argumento: "sem aprisionamento" |
| Modelos de resposta | 16% | 1 / 1 / 6 |  |
| Resposta intermediária e conclusiva | 12% | 1 / 0 / 5 | Prática das normas de ouvidoria da CGU; quase ninguém modela |
| Sigilo do manifestante (diferente de anonimato) | 4% | 1 / 1 / 0 | Decreto 10.153/2019; diferencial de quem conhece ouvidoria |
| Relatório anual de gestão da ouvidoria gerado pronto | 4% | 0 / 1 / 1 | Obrigação legal que todo ouvidor faz à mão |
| Login gov.br | 20% | 1 / 1 / 8 |  |

### 3. Pacote adjacente: vender com parceiro ou na fase 2

| Módulo | % | O / W / P | Leitura |
| --- | --- | --- | --- |
| Portal institucional (CMS) | 54% | 2 / 4 / 21 | Metade dos pacotes; sem ele você perde os editais de "site + ouvidoria" |
| Portal da transparência | 44% | 4 / 3 / 15 | Exige integração com o ERP contábil; difícil sem parceiro |
| Diário oficial eletrônico | 40% | 4 / 1 / 15 | Simples de fazer; costuma vir junto com site e ouvidoria |
| Enquetes e consultas públicas | 42% | 1 / 3 / 17 | Extensão natural da ouvidoria |
| Assinatura eletrônica | 66% | 4 / 6 / 23 | Use integração com gov.br/ICP; não desenvolva |
| Protocolo e processo administrativo digital | 34% | 1 / 2 / 14 | Mercado de gestão documental; outro produto |
| Zeladoria urbana com equipe de campo | 12% | 2 / 0 / 4 | Pouco frequente agora, mas a geolocalização já prepara o terreno |
| Integração com Fala.BR / e-OUV (CGU) | 4% | 0 / 0 / 2 | Municípios quase não pedem; não priorize |

Serviços que aparecem em quase todos: treinamento (90%), suporte com prazos (90%), migração de dados (48%) e implantação em até 30 dias (40%). A Câmara de Piracanjuba dá 10 dias corridos, com treinamento presencial.

## Percepções e nuances

O risco principal não está no produto. Está em vender para o comprador certo, no formato de compra certo e contra quem já está instalado. Estas são as nuances que não aparecem lendo só o objeto dos editais.

1. **O teto da dispensa é o preço de referência.** Em 2026 o limite da dispensa para serviços é R$ 65.492,11 ([Decreto 12.807/2025](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/decreto/d12807.htm)). Das 16 dispensas da amostra, 8 ficaram entre R$ 59,6 mil e R$ 65,4 mil: Cairu, Jaguaré, Pedro de Toledo, Santa Tereza do Oeste, Águas Lindas, Campos do Jordão, Equador e Lagoa dos Patos. O órgão desenha o escopo para caber no teto. Um pacote anual abaixo de R$ 65 mil, implantação incluída, encaixa na compra mais rápida que existe.
2. **A dispensa é decidida antes de virar edital.** Na dispensa eletrônica, o termo de referência costuma nascer de orçamentos pedidos a 3 fornecedores. Quem manda o orçamento ajuda a escrever o escopo. O PNCP mostra a dispensa quando ela já está quase decidida. O canal real é estar na lista de quem recebe o pedido de orçamento.
3. **Prova de conceito é o filtro real (70%).** O pregão é de menor preço, mas o primeiro colocado tem de demonstrar o sistema ao vivo contra um roteiro, como em Mariana, URBAM, Salgado e Assembleia/RS. Na URBAM, a habilitação vem 2 horas depois da convocação. Isso pede um ambiente de demonstração sempre pronto, com dados realistas, e um roteiro ensaiado que siga a ordem do termo de referência.
4. **Compra dedicada ainda é imatura.** 4 dos 9 editais de ouvidoria pura foram revogados ou suspensos: Lagoa dos Patos, Indaiatuba, ICISMEP e Santo Antônio de Posse. Somando os de WhatsApp (Lafaiete, CRF-AC, Boa Esperança), são 7 de 22. Termo de referência mal especificado e impugnação derrubam a compra. Isso abre espaço para ajudar o órgão a especificar e oferecer um modelo de termo de referência, sem dirigir a licitação.
5. **O concorrente que importa é o fornecedor do ERP.** Em 12 dos 50 editais quem publicou no PNCP foi o sistema de um fornecedor de gestão pública: Elotech (4), IPM (2), Agili (2), E&L, SMARAPD, Prodata, EMBRAS. Ou seja, o município já roda esse ERP, e esses fornecedores vendem ouvidoria e e-SIC como módulo. Jaguaré (E&L) e Carnaúba dos Dantas (Agili) são casos disso. Contra o módulo do ERP, ganhe em experiência do cidadão, WhatsApp e IA, e se integre ao ERP em vez de disputar com ele.
6. **"Ouvidoria" às vezes significa terceirização.** Mariana (R$ 1,45 mi) renova o contrato 098/2023: software mais atendentes de 30 e 40 horas, coordenador, 2 pontos físicos com imóvel e mobília, e 0800. Um SaaS sozinho não disputa isso. Ou se faz parceria com uma empresa de atendimento, ou se fica fora. Vale ler o quadro de quantitativos antes de se animar com o objeto.
7. **Registro de preços e consórcios multiplicam vendas.** 60% dos editais são registro de preços. Atas de consórcios (CISREC, CIMMVI, ICISMEP) e a da Assembleia/RS, com módulo "Plataforma Web Municipalista" dimensionado para 11,4 milhões de habitantes, permitem que vários municípios contratem sem nova licitação. Vencer uma ata de consórcio vale por dezenas de dispensas.
8. **WhatsApp tem uma exigência técnica e um custo variável escondidos.** 9 dos 13 editais de WhatsApp exigem API oficial da Meta por BSP homologado. O custo por conversa vai junto, e só 18% dos editais preveem pacote por volume. Sem uma franquia de conversas na proposta, a margem pode sumir num mês de campanha.
9. **O que a lei exige e o edital não escreve vira diferencial.** Os editais copiam modelos antigos. Pedem anonimato (58%), mas quase nunca sigilo da identidade (4%). Quase não pedem resposta intermediária (12%) nem o relatório anual de gestão (4%), que o ouvidor tem de publicar. Um produto que faz isso pronto resolve uma dor que o comprador sente e não sabe pedir. A sua experiência em ouvidoria é vantagem difícil de copiar aqui.
10. **O preço é por módulo, com implantação separada.** Salgado/SE estimou R$ 11.813 por mês de licença e R$ 22.133 de implantação (R$ 163,9 mil/ano). A Assembleia/RS cotou mensalidade por módulo mais banco de horas. 70% dos editais falam em quantidade de usuários ou licenças. Tenha tabela por módulo e por faixa populacional, com implantação à parte. Isso permite montar pacotes de dispensa abaixo do teto e propostas maiores para pregão.
11. **Prazo curto de implantação pede configuração, não código.** Os editais dão 10 a 30 dias para implantar. Isso só é viável com cadastro de setores, assuntos, fluxos e prazos por configuração, mais importação em lote da base antiga (48% pedem migração).

## O que fazer agora

A ordem sugerida: fechar o núcleo que passa na prova de conceito, montar o pacote de dispensa e então atacar atas e editais maiores.

1. **Produto (próximas 4 semanas):** construir os 24 itens do MVP, com o WhatsApp através de um BSP parceiro e a triagem por IA. Ouvidoria e e-SIC num motor único de prazos, configurável por órgão.
2. **Demonstração:** montar um ambiente de demonstração com uma prefeitura fictícia e um roteiro de prova de conceito baseado nos termos de referência de Mariana, URBAM e Salgado. Ensaiar em menos de 60 minutos.
3. **Preço:** tabela por módulo e por faixa populacional, com implantação separada e franquia de conversas de WhatsApp. Ter um pacote "ouvidoria + e-SIC + WhatsApp" abaixo de R$ 65.492,11 por ano.
4. **Diferenciais de ouvidor:** sigilo do manifestante, resposta intermediária, relatório anual de gestão automático e Carta de Serviços alimentando o chatbot. Usar como argumento de venda e no modelo de termo de referência.
5. **Comercial:** entrar nas listas de orçamento de câmaras e prefeituras pequenas (o caminho da dispensa) e mapear consórcios que fazem registro de preços.
6. **Parcerias:** um fornecedor de portal e diário oficial, para não perder os 28 editais de pacote. Uma empresa de atendimento terceirizado, para editais como o de Mariana.
7. **Acompanhar:** URBAM (11/12) e Quirinópolis (04/12) são os testes mais próximos do produto. Vale ler os resultados para saber quem ganhou e por quanto.

## Fontes

- Editais e documentos: [PNCP](https://pncp.gov.br/app/editais), API de busca e de consulta, coletados em 26/11/2026.
- Limite de dispensa 2026: [Decreto 12.807/2025](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/decreto/d12807.htm).

## Mudanças no monitor diário

O monitor diário (dias úteis, 06:36) já roda com a nova busca a partir de 27/11. Ele passou a buscar só editais com status "recebendo proposta" e a ler todas as páginas, em vez das 2 primeiras.

| O quê | Antes | Agora |
| --- | --- | --- |
| Busca | 16 termos, 2 páginas cada, todos os status | 19 termos, todas as páginas, só "recebendo proposta" |
| Termos novos | — | cidadao, whatsapp, omnichannel, chatbot, participacao cidada, central de atendimento, aplicativo cidadao, servicos digitais, transparencia portal, protocolo eletronico |
| Filtro de tema | ouvidoria, e-SIC, LAI, atendimento ao cidadão, zeladoria… | + atendimento aos cidadãos / ao público, multicanal, omnicanal, participação cidadã/social, app cidadão, WhatsApp, chatbot, central de atendimento, serviços digitais |
| Filtro de software | sistema, software, plataforma, SaaS… | + solução, tecnologia da informação, digital, cloud, inteligência artificial |
| Ruído | — | revisão manual: WhatsApp de telefonia, mensageria de marketing e mão de obra de atendimento ficam fora; saúde/saneamento com chatbot só como BAIXA |
| Detalhe 404 | edital descartado | mantido como "não informado ainda" |

No teste de hoje, a busca nova devolveu 2.177 editais únicos e 34 candidatos. Pegou os que a antiga perdeu: Mariana/MG, a Assembleia Legislativa do RS, a Defensoria Pública do PA, Capim Grosso/BA e o CISREC. Também apareceram dois que a antiga não via: Quirinópolis/GO (atendimento por WhatsApp) e Indaial/SC (WhatsApp com IA na saúde).
