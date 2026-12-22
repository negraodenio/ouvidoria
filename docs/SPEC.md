# VOX.ia – especificação técnica do MVP

Nov 27, 2026 · @Carlos Negrao

VOX.ia — Plataforma Inteligente de Ouvidoria e Gestão de Manifestações (“Toda voz importa.”) é um SaaS multi-órgão de ouvidoria e e-SIC, com canal WhatsApp e IA de apoio, pronto para passar numa prova de conceito em cerca de 5 semanas. O MVP tem 8 entregas (E0 a E6 e E9, com a IA em trilha paralela; E7, E10 e E11 vêm logo depois) para o IBM Bob e o OpenCode executarem em sequência, cada uma com critérios de aceite verificáveis.

- **Escopo:** os 24 itens obrigatórios da análise de editais. Registro e acompanhamento de manifestações e pedidos LAI, tramitação entre setores, motor de prazos legais, recursos, notificações, pesquisa de satisfação, relatórios, painel e exportação. Mais conformidade: LGPD, acessibilidade, auditoria e SLA.
- **Stack:** Django 5.2 LTS com Tailwind e HTMX no Render (web + cron); Supabase (Postgres e Storage) na região São Paulo; serviço de IA em Python/FastAPI no Render, a cargo do Denio; WhatsApp pela API oficial da Meta através de um BSP parceiro.
- **Fora do MVP:** login gov.br, app nativo (o MVP é PWA), zeladoria com equipe de campo, portal, diário oficial e o módulo de câmaras e assembleias (fase 2, na penúltima seção).
- **Meta da semana 5:** demo completa numa prefeitura fictícia ("Prefeitura de Vila Esperança"), seguindo o roteiro das provas de conceito de Mariana, URBAM e Salgado.

| Semana | Entregas | Resultado |
| --- | --- | --- |
| 1 | E0 Fundação, E1 Órgãos e acesso | Projeto no ar; órgão com unidades, pessoas e entes externos; perfis, login em dois fatores, auditoria |
| 2 | E2 Registro | Portal e registro interno, ouvidoria e LAI, solicitante pessoa física ou jurídica, local por CEP e mapa |
| 3 | E3 Tramitação | Encaminhar, reencaminhar e devolver com despacho e parecer; ciência; cinco situações; resposta consolidada |
| 4 | E4 Prazos e recursos, E5 Avisos | Prazos legais com alertas, recurso LAI, e-mails ao cidadão, pesquisa de satisfação |
| 5 | E6 Relatórios, E9 Ensaio | Painel, exportação, relatório anual, ensaio da prova de conceito |
| Em paralelo | E8 IA de apoio (Denio) | Classificação e sugestão de resposta; entra na demonstração se estiver pronta |
| 6 a 8 (pós-MVP) | E7 WhatsApp e SMS, E10 Denúncias e vínculos, E11 Automação, lote e reiteração | Na ordem em que os editais pedirem |

Em 16/12/2026 o MVP foi enxugado para 5 semanas (decisão 0007): entra o que os editais cobram e a prova de conceito testa. Se uma semana atrasar, corta-se do que entra na semana 5, sem esticar o prazo. Os dias indicados em cada entrega abaixo eram do plano anterior; vale esta tabela.

Este documento exporta para Markdown. A ideia é salvá-lo no repositório como `docs/SPEC.md` e passar aos agentes uma entrega por vez.

## Arquitetura

Três serviços no Render e um projeto Supabase. Toda regra de negócio crítica (estado, prazo, acesso) passa por uma camada de serviços única no Django, com auditoria e restrições também no Postgres. Assim, portal, painel, WhatsApp e IA obedecem às mesmas regras, sem duplicar lógica.

*Diagram: Os dados ficam só no Supabase em São Paulo; o Render só processa (arquitetura do MVP · canais, Render e Supabase)*

| Componente | Tecnologia | Por quê |
| --- | --- | --- |
| Aplicação web | Django 5.2 LTS (Python 3.12, uv), Tailwind 4, HTMX + Alpine.js | Um só projeto para portal, painel, admin e API; páginas geradas no servidor facilitam a acessibilidade; o time já domina |
| Banco | Supabase Postgres (São Paulo), migrações pelo Django, RLS como segunda trava, pgcrypto, pgvector | Banco gerenciado no Brasil; isolamento entre órgãos em duas camadas |
| Login | Django (servidores); cidadão por protocolo + código, sem conta | O cidadão não precisa se cadastrar; gov.br fica para a fase 2 |
| Arquivos | Supabase Storage (API S3, via django-storages), bucket privado | Anexos nunca públicos; acesso por URL assinada com validade curta |
| Tarefas agendadas | Cron job no Render + tabela `jobs` | Prazos, alertas e envios sem precisar de fila externa |
| IA | FastAPI (Python) no Render | O Denio trabalha isolado; o web chama por HTTP com chave interna |
| WhatsApp | BSP homologado pela Meta (a escolher) | A API oficial é exigência na maioria dos editais de WhatsApp |
| E-mail | Provedor transacional (a escolher) | Entrega confiável e registro de envio |

Decisão registrada em `docs/decisoes/0002-django-tailwind-htmx.md` (troca do Next.js pelo Django em 10/12/2026).

## Modelo de dados

Toda tabela de negócio tem `orgao_id`, e o isolamento entre órgãos tem duas camadas: filtro por órgão em todo acesso pela aplicação e RLS no Postgres como segunda trava. Manifestação de ouvidoria e pedido LAI ficam na mesma tabela, diferenciados pelo campo `fluxo`. Assim o motor de prazos, a tramitação e os relatórios são um só.

| Tabela | Campos principais | Observações |
| --- | --- | --- |
| `orgaos` | id, nome, tipo (prefeitura, camara, assembleia, autarquia), cnpj, uf, municipio\_ibge, slug, configuração em orgao\_configuracao (1 para 1, colunas tipadas) | O tenant. `config` guarda prazos, dias corridos/úteis, logo, cores, textos legais |
| `unidades` | id, orgao\_id, nome, sigla, tipo (interna, externa), natureza, unidade\_pai\_id, email, ativo | Árvore de unidades que recebem demandas: setores do órgão e entes externos (companhia de energia, outro órgão, conselho) na mesma tabela |
| `lotacoes` | id, pessoa\_id, unidade\_id, papel, inicio, fim | Liga pessoa a unidade e papel (admin, ouvidor, respondente, gestor, autoridade\_recurso, respondente\_externo). Uma pessoa pode estar em mais de uma unidade e de um órgão; fim preenchido = desligada, histórico preservado |
| `solicitantes` | id, orgao\_id, tipo\_pessoa (fisica, juridica), nome, cpf\_cifrado, cnpj, email, endereco\_id, consentimento\_em, origem | CPF cifrado com pgcrypto; CPF, CNPJ e telefone guardados como texto; contatos em solicitante\_contatos (tipo, valor); nunca exposto ao setor respondente |
| `assuntos` | id, orgao\_id, nome, unidade\_padrao\_id, prazo\_dias (opcional), ativo | Roteamento automático pelo assunto |
| `manifestacoes` | id, orgao\_id, protocolo, codigo\_acesso\_hash, fluxo (ouvidoria, lai), tipo, assunto\_id, canal, identificacao, solicitante\_id, descricao, local\_ocorrencia\_id (endereco), local\_complemento, local\_referencia, status, prazo\_final, prorrogada, suspensa\_desde, dias\_suspensos, criado\_em, respondida\_em, encerrada\_em | Tipos: reclamacao, denuncia, sugestao, elogio, solicitacao, pedido\_informacao. Identificação: identificada, sigilosa, anonima. Canais: web, whatsapp, email, presencial, telefone, app |
| `tramites` | id, manifestacao\_id, evento, encaminhamento\_id, autor\_pessoa\_id, texto, visivel\_cidadao, criado\_em | Histórico imutável (só insert). Eventos: registro, triagem, encaminhamento, reencaminhamento, devolucao, resposta\_intermediaria, pedido\_complementacao, complementacao\_recebida, prorrogacao, resposta\_conclusiva, recurso, decisao\_recurso, encerramento, reabertura, nota\_interna |
| `anexos` | id, manifestacao\_id, tramite\_id, storage\_path, nome, mime, tamanho, origem (cidadao, servidor) | Bucket privado no Supabase Storage; acesso por URL assinada |
| `modelos_resposta` | id, orgao\_id, assunto\_id, titulo, corpo | Com variáveis ({{protocolo}}, {{nome}}) |
| `carta_servicos` | id, orgao\_id, servico, descricao, requisitos, prazo, canais, unidade\_id | Obrigação da Lei 13.460 e base de conhecimento da IA |
| `feriados` | id, orgao\_id (nulo = nacional), data, descricao | Usado quando o órgão conta prazo em dias úteis |
| `pesquisas_satisfacao` | id, manifestacao\_id, nota (1 a 5), resolvido, comentario, respondido\_em | Disparada após a resposta conclusiva |
| `notificacoes` | id, manifestacao\_id, canal, destino, template, status, tentativas, enviado\_em, erro | Fila de envio de e-mail e WhatsApp |
| `conversas_whatsapp` | id, orgao\_id, telefone\_hash, estado, contexto (jsonb), manifestacao\_id, atualizado\_em | Máquina de estados do atendimento guiado |
| `ia_sugestoes` | id, manifestacao\_id, tipo (classificacao, resumo, resposta), conteudo, modelo, aceita, criado\_em | Toda saída da IA é registrada e marcada como aceita ou rejeitada |
| `auditoria` | id, orgao\_id, user\_id, acao, entidade, entidade\_id, antes, depois, ip, criado\_em | Preenchida por triggers; só insert |
| `jobs` | id, tipo, payload, executar\_em, status, tentativas, erro | Fila simples com `FOR UPDATE SKIP LOCKED`; evita outra infraestrutura |

**Tabelas incorporadas do edital da URBAM:**

| Tabela | Campos principais | Observações |
| --- | --- | --- |
| `pessoas` | id, nome, email, telefone, user\_id (opcional: só quem entra com login) | Todas as pessoas que atuam nas demandas, do órgão ou dos entes externos (que são unidades do tipo externa) |
| `encaminhamentos` | id, manifestacao\_id, encaminhamento\_origem\_id, de\_unidade\_id, de\_pessoa\_id, para\_unidade\_id, para\_pessoa\_id, motivo, prazo\_final, situacao, respondido\_em | Cada envio, reencaminhamento e devolução; encaminhamento\_origem\_id liga cada passo ao anterior (cadeia de ida e volta). A pessoa externa responde com login ou por link, guardado em acessos\_encaminhamento (token\_hash, expira\_em, usado\_em), e só vê a versão pseudonimizada |
| `mensagens_internas` | id, manifestacao\_id, de\_pessoa\_id, para\_unidade\_id, para\_pessoa\_id, texto, lida\_em | Conversa entre áreas e colaboradores dentro da manifestação; nunca visível ao cidadão |
| `vinculos` | id, orgao\_id, origem\_id, destino\_id, tipo (mesmo fato, mesmo manifestante, mesmo assunto, mesmo local, duplicada, desdobramento), justificativa, criado\_por, origem (manual ou sugerido) | Base do grafo de vínculos; sugestões automáticas só valem depois de aceitas |
| `comissoes` e `comissao_membros` | id, orgao\_id, nome; comissao\_id, pessoa\_id, papel | Comissão de apuração com acesso restrito às denúncias atribuídas a ela |
| `apuracoes` | id, manifestacao\_id, comissao\_id, criticidade, status, parecer, decisao (procedente, improcedente, parcialmente procedente, outras parametrizadas), decidido\_em | Registro da análise, do parecer e da decisão final, com anexos |
| `versoes_pseudonimizadas` | id, manifestacao\_id, texto\_editado, anexos\_ocultos, autor\_id, criado\_em | O que as áreas e a comissão veem. O original fica só com a ouvidoria |
| `formulario_campos` | id, orgao\_id, chave, rotulo, tipo, opcoes, obrigatorio, publico, condicao, ordem, ativo | Campos extras configurados pelo órgão; respostas em `valor_campo` (uma linha por campo e manifestação, com valor tipado) |
| `status_exibicao` | orgao\_id, estado\_interno, nome\_exibido, cor | Cada órgão nomeia as etapas; o motor de prazos continua usando os estados internos |

Novos campos em `manifestacoes`: `perfil_manifestante` (munícipe, colaborador, fornecedor, outro), `classificacao_original` (guardada na reclassificação) e `criticidade`. Em `orgao_configuracao`: `whatsapp_avisos_ativos` (falso para órgãos que só aceitam WhatsApp receptivo).

**Protocolo:** `AAAA` + sequencial de 6 dígitos por órgão (ex.: `2026000123`), gerado por função SQL com sequência por órgão e ano. O cidadão recebe também um **código de acesso** de 8 caracteres. Guarde só o hash; protocolo e código juntos dão acesso sem login.

**Regras de acesso (RLS):**

- **Duas travas:** na aplicação, todo model de negócio usa um manager que filtra pelo órgão da requisição. No banco, o middleware grava o órgão com `set_config('app.orgao_id', ...)` e toda política RLS compara `orgao_id` com esse valor. Se a aplicação errar, o banco barra.
- **Ouvidor, gestor e admin:** veem todas as manifestações do órgão.
- **Respondente:** vê só as que estão ou estiveram no seu setor (`setor_atual_id` ou trâmite para o setor). Nunca vê dados do cidadão quando a identificação é sigilosa ou anônima: o acesso a `cidadaos` passa por uma view que mascara os campos.
- **Autoridade de recurso:** vê as manifestações LAI em recurso.
- **Cidadão:** não acessa tabelas direto. As views públicas do Django validam protocolo + código e só então consultam a manifestação, devolvendo só os trâmites com `visivel_cidadao = true`. Limite de tentativas por IP.
- `tramites` e `auditoria` aceitam só `insert` (sem update/delete) para todos os papéis.

**3FN e comentários (decisão 0006):** o transacional fica na terceira forma normal. As únicas exceções em JSON são o antes e depois da auditoria, a carga bruta recebida das integrações e o estado da conversa do WhatsApp, que é temporário. A configuração do órgão vira a tabela `orgao_configuracao`, com colunas tipadas, e os campos extras do formulário viram `campo_formulario` e `valor_campo`. Toda tabela, coluna, view e função tem comentário em português no banco, e o glossário de dados é gerado desses comentários (RNF-DAD-01 a 03).

**Endereço, contatos e respostas em 3FN (decisão 0008):**

| Tabela | Campos principais | Observações |
| --- | --- | --- |
| `ufs` | sigla, nome | Chave = sigla |
| `municipios` | codigo\_ibge, uf\_sigla, nome | Chave = código IBGE, que a API de CEP já devolve |
| `bairros` | id, municipio\_codigo, nome | Um bairro por município, sem repetição de grafia |
| `enderecos` | id, bairro\_id, cep (texto de 8 dígitos), logradouro, lat, lng | Sem UF nem município repetidos: vêm pelo bairro. Usado pelo solicitante e pelo local da ocorrência |
| `regioes` | id, orgao\_id, nome, contorno | Bairros oficiais ou RA do órgão; a manifestação recebe a região pelo ponto no mapa |
| `solicitante_contatos` | id, solicitante\_id, tipo, valor | Telefones e e-mails extras, um por linha |
| `respostas` | id, manifestacao\_id, tipo (intermediária, conclusiva), texto, autor\_id, meio, enviada\_em | Uma linha por resposta (1 para N); o relato original fica na manifestação |

O endereço chega da API de CEP em JSON e é gravado por "busca ou cria": município pelo código IBGE, bairro pelo nome dentro do município, endereço pelo CEP e logradouro; a manifestação guarda só o id. A mesma rotina serve à migração de dados antigos. Textos longos ficam na própria tabela (o Postgres guarda texto grande à parte, sem limite de linha); tabela 1 para 1 só para subtipo (denúncia) ou dado com acesso mais restrito (versão pseudonimizada).

**Localização pelo celular (RF-POR-16):** quando o cidadão envia a localização, o sistema faz a geocodificação reversa no próprio banco (PostGIS com o mapa de municípios e o CNEFE do IBGE): descobre município, endereço mais próximo e região, pede confirmação e grava o endereço (busca ou cria) e o ponto exato com a precisão. O ponto é atributo da ocorrência, não do endereço. Plano B: Nominatim (OpenStreetMap).

## Regras de negócio

Ouvidoria e LAI seguem o mesmo fluxo de status. O que muda são os prazos e o recurso, que só existe na LAI. Os prazos padrão vêm da lei, mas ficam em `orgao_configuracao`, porque cada município pode regulamentar os seus.

*Diagram: Todo caminho termina em Encerrada; só a LAI tem recurso (fluxo de status da manifestação · 8 estados)*

### Situações da manifestação

A fila, os painéis e o cidadão enxergam cinco situações; o motor de prazos continua usando os estados internos do diagrama. O atraso aparece como semáforo de prazo, nunca como situação. Os nomes das situações são configuráveis por órgão (RN-ATE-10).

| Situação | Estados internos | Com quem está |
| --- | --- | --- |
| Aberta | Recebida | Ouvidoria, ainda sem triagem |
| Em andamento | Em triagem, Recurso LAI | Ouvidoria ou autoridade de recurso |
| Pendente | No setor (encaminhada a unidade ou ente), Aguardando complementação | Unidade, ente externo ou cidadão |
| Respondida | Respondida | Cidadão, com a resposta em mãos |
| Encerrada | Encerrada, Arquivada | Ninguém; só reabre com justificativa |

Cada encaminhamento tem também situação própria: pendente, em tratamento, respondido, devolvido, reencaminhado ou vencido (RF-TRA-08). Toda tramitação exige despacho, e a unidade conclui com parecer estruturado (RN-TRA-09, RF-TRA-10).

### Prazos padrão (configuráveis por órgão)

| Situação | Prazo padrão | Base |
| --- | --- | --- |
| Resposta conclusiva da ouvidoria | 30 dias, prorrogável uma vez por mais 30, com justificativa | Lei 13.460/2017, art. 16 |
| Setor responder à ouvidoria | 20 dias, prorrogável uma vez por mais 20 | Lei 13.460/2017, art. 16, parágrafo único |
| Cidadão complementar a manifestação | 20 dias; o prazo da resposta fica suspenso; sem resposta, arquiva | Decreto federal 9.492/2018 (referência; confirmar regra municipal) |
| Resposta a pedido LAI | 20 dias, prorrogável por mais 10, com justificativa | Lei 12.527/2011, art. 11 |
| Interpor recurso LAI | 10 dias a partir da ciência da resposta | Lei 12.527/2011, art. 15 |
| Autoridade decidir o recurso | 5 dias | Lei 12.527/2011, art. 15, parágrafo único |

### Motor de prazos

- `prazo_final` = data de registro + prazo do fluxo + dias prorrogados + dias suspensos. É recalculado a cada evento de prorrogação, suspensão ou retomada.
- **Contagem:** dias corridos por padrão. Se `config.dias_uteis = true`, pula fins de semana e a tabela `feriados`. Prazo que vence em dia sem expediente passa para o próximo dia útil.
- **Prorrogação:** uma única vez por manifestação, só pelo ouvidor, com justificativa obrigatória que fica visível ao cidadão.
- **Alertas:** job diário marca e notifica: 5 dias antes (amarelo), 1 dia antes (laranja) e vencido (vermelho), para o setor e para o ouvidor.
- **Indicadores derivados:** tempo médio de resposta, % no prazo, % prorrogadas e resolutividade (pela pesquisa de satisfação).

### Identificação: anônima é diferente de sigilosa

- **Identificada:** dados visíveis ao ouvidor; o setor vê só o nome, se o ouvidor liberar.
- **Sigilosa:** o cidadão se identifica, mas só o ouvidor vê quem é. O setor trabalha com "manifestante sigiloso". É o padrão para denúncia. O cidadão acompanha e recebe resposta normalmente.
- **Anônima:** nenhum dado pessoal é coletado. Acompanhamento só por protocolo + código. Pedido LAI não pode ser anônimo (a lei exige identificação); o formulário bloqueia.

### Outras regras

- **Resposta intermediária:** informa providências sem encerrar; não para o relógio.
- **Triagem:** a ouvidoria pode reclassificar tipo e assunto, juntar duplicadas (a filha aponta para a mãe) e arquivar o que está fora do escopo, sempre com justificativa visível ao cidadão.
- **Encaminhamento:** vários setores ao mesmo tempo são permitidos; a manifestação só é respondida quando a ouvidoria consolida.
- **Reabertura:** o ouvidor pode reabrir uma encerrada em até 30 dias (configurável), com justificativa.

## Perfis, telas e API

São seis perfis e duas áreas: o portal público do cidadão, sem login obrigatório, e o painel interno, com login. Cada órgão tem seu endereço (`/{slug}`) e sua identidade visual.

| Perfil | Telas | Pode |
| --- | --- | --- |
| Cidadão | Portal: início, nova manifestação, novo pedido LAI, consultar protocolo, Carta de Serviços, pesquisa de satisfação | Registrar (identificado, sigiloso ou anônimo), anexar, acompanhar, complementar, recorrer (LAI), avaliar |
| Ouvidor | Fila, detalhe da manifestação, triagem, respostas, modelos, Carta de Serviços | Classificar, encaminhar, devolver, prorrogar, pedir complementação, responder, arquivar, reabrir, registrar atendimento presencial ou telefônico |
| Respondente (setor) | Minha fila, detalhe (dados pessoais mascarados) | Responder à ouvidoria, anexar, pedir prorrogação ao ouvidor, nota interna |
| Autoridade de recurso | Fila de recursos LAI | Decidir recurso de 1ª ou 2ª instância |
| Gestor | Painel, relatórios | Ver tudo do órgão, exportar, gerar relatório anual |
| Admin do órgão | Configurações | Setores, usuários, assuntos, prazos, feriados, identidade visual, textos legais |

**Tela-chave da prova de conceito:** o detalhe da manifestação. Mostra, numa coluna, o relato, os anexos, o mapa e a linha do tempo dos trâmites. Na outra, o prazo com semáforo, as ações disponíveis para o papel do usuário e as sugestões da IA (aceitar, editar ou descartar).

### API

Views do Django com validação por formulários do Django. As internas exigem login e respeitam o órgão e o papel do usuário. As públicas validam protocolo + código, com limite de requisições e captcha. As rotas abaixo são o contrato; as telas usam HTMX sobre elas.

| Método e rota | Quem | Faz |
| --- | --- | --- |
| `POST /api/public/{slug}/manifestacoes` | Cidadão | Registra manifestação ou pedido LAI; devolve protocolo e código |
| `POST /api/public/{slug}/consulta` | Cidadão | Protocolo + código devolvem status, prazo e trâmites visíveis |
| `POST /api/public/{slug}/manifestacoes/{protocolo}/complemento` | Cidadão | Envia complementação e anexos |
| `POST /api/public/{slug}/manifestacoes/{protocolo}/recurso` | Cidadão | Abre recurso LAI dentro do prazo |
| `POST /api/public/{slug}/pesquisa/{token}` | Cidadão | Responde a pesquisa de satisfação |
| `POST /api/public/{slug}/anexos/upload-url` | Cidadão | URL assinada para upload (máx. 10 MB por arquivo; pdf, imagem, vídeo curto) |
| `GET /api/manifestacoes` | Interno | Fila com filtros (status, setor, tipo, assunto, prazo, canal, texto) e paginação |
| `GET /api/manifestacoes/{id}` | Interno | Detalhe, trâmites, anexos e sugestões da IA |
| `POST /api/manifestacoes/{id}/acoes` | Interno | Uma rota para todas as ações: `{acao: 'encaminhar' \| 'responder' \| 'prorrogar' \| ..., dados}`. O serviço `executar_acao()` valida papel e estado e grava o trâmite na mesma transação |
| `POST /api/manifestacoes` | Interno | Registro de atendimento presencial ou telefônico pelo servidor |
| `GET /api/relatorios/{tipo}` | Gestor | Dados agregados para painel e exportação (`?formato=csv\|xlsx\|pdf`) |
| `POST /api/webhooks/whatsapp` | BSP | Recebe mensagens e status de entrega; valida assinatura |
| `POST /api/ia/sugestoes` (serviço de IA) | Interno | Pede classificação, resumo ou sugestão de resposta para uma manifestação |

A regra de transição de estados vive num serviço único (`executar_acao()`), não nas views, com constraint no banco para os estados válidos. Assim, painel, WhatsApp e IA passam pelo mesmo controle e geram o mesmo rastro de auditoria.

## Requisitos verificáveis (OpenSpec)

São 117 requisitos com código e 130 cenários testáveis, 80 deles no MVP de 5 semanas (sem contar a IA), guardados no repositório em `openspec/` (OpenSpec 2.2, decisão 0005). Esta spec dá o contexto; o OpenSpec é o contrato que os agentes implementam e que o CI valida a cada PR.

- **Código:** `RF-` funcional, `RN-` regra de negócio, `RNF-` não funcional, mais a sigla da capacidade (ex.: `RN-PRZ-03 Dias úteis e feriados`). Aparece no teste, no commit e no PR.
- **Cenário:** dado / quando / então, com datas, papéis e valores concretos. Cada cenário vira um teste antes do código.
- **Fonte da verdade:** `openspec/specs/` (já entregue) → `openspec/changes/<entrega>/` (em curso) → esta spec (contexto, arquitetura e regras).
- **Rastreabilidade:** `docs/rastreabilidade.md` liga cada requisito à entrega, à fase, à capacidade e ao teste que o cobre.

| Entrega | Fase | Requisitos | Cenários |
| --- | --- | --- | --- |
| E0 Fundação | MVP, semana 1 | 4 | 6 |
| E1 Órgãos e acesso | MVP, semana 1 | 20 | 24 |
| E2 Registro | MVP, semana 2 | 16 | 18 |
| E3 Tramitação | MVP, semana 3 | 23 | 27 |
| E4 Prazos e recursos | MVP, semana 4 | 8 | 8 |
| E5 Avisos | MVP, semana 4 | 3 | 3 |
| E6 Relatórios | MVP, semana 5 | 5 | 6 |
| E9 Ensaio | MVP, semana 5 | 1 | 1 |
| E8 IA de apoio | Em paralelo (Denio) | 7 | 7 |
| E7 WhatsApp e SMS | Pós-MVP | 7 | 7 |
| E10 Denúncias e vínculos | Pós-MVP | 8 | 8 |
| E11 Automação, lote e reiteração | Pós-MVP | 6 | 6 |
| Transversais | Desde a semana 1 | 9 | 9 |

## Entregas

Cada entrega é uma mudança OpenSpec, com começo, meio e fim, e só começa quando a anterior passou nos critérios de aceite. Os requisitos com código e os cenários de cada uma estão em openspec/changes/\<entrega>/; o resumo abaixo é o contexto. Eu reviso o resultado (código e testes) antes de liberar a próxima.

### E0 – Fundação (dias 1 e 2)

- **Objetivo:** repositório e ambientes no ar, vazios mas prontos.
- **Escopo:** monorepo (`web/` Django 5.2 + Tailwind + HTMX; `services/ia` FastAPI; `docker-compose.yml` com Postgres local); projeto Supabase de teste na região São Paulo; deploy do web no Render (serviço web + cron job); CI no GitHub Actions (lint, testes com Postgres, migrações pendentes, checagem de produção, auditoria de dependências e de segredos); variáveis de ambiente documentadas em `.env.example`; Dockerfile do web e do serviço de IA, para poder trocar de provedor. **Status em 10/12/2026:** esqueleto pronto (ver `docs/planos/E0.md`).
- **Fora:** qualquer tela de negócio.
- **Aceite:** um push na `main` roda o CI e publica no Render; a página `/health` responde com a versão e a conexão com o banco OK.

### E1 – Órgãos, usuários e acesso (dias 3 a 5)

- **Objetivo:** multi-órgão funcionando com segurança.
- **Escopo:** models `Orgao`, `Setor`, `Membro`, `Assunto`, `Feriado`, `Auditoria`; manager com filtro por órgão, middleware que grava o órgão na sessão do banco e políticas RLS; login de servidor pelo Django (e-mail + senha, recuperação por e-mail); cadastros no Django Admin (setores, usuários e papéis, assuntos, prazos, identidade visual); triggers de auditoria; seed com 2 órgãos.
- **Fora:** cidadão, manifestações.
- **Base visual:** tokens no Tailwind, cores do órgão por configuração e o kit de componentes da seção "Base visual" (botão, campo, alerta, tabela, cartão, selo de status, modal, cabeçalho e rodapé do órgão, barra de acessibilidade, estado vazio, linha do tempo), com página de catálogo em `/componentes`.
- **Aceite:** teste automatizado prova que um usuário do órgão A não lê nem grava nada do órgão B, em todas as tabelas; toda alteração de cadastro aparece em `auditoria`. Toda tela da E1 usa só componentes do kit, e o catálogo passa no axe sem violações.

**Também na E1 (edital URBAM):** perfil do manifestante; nomes de status por órgão (`status_exibicao`); formulário configurável em versão simples (campos extras de texto, lista e data, com uma condição "mostrar quando o tipo ou o público for X"); campos legais fixos e nada editável depois do registro.

**Segurança de acesso na E1 (editais de 2025 e 2026):** login em dois fatores por aplicativo autenticador (TOTP), com códigos de recuperação, obrigatório para administradores e ouvidores e opcional para os demais; bloqueio temporário após tentativas erradas; encerramento da sessão por inatividade (configurável por órgão); redefinição de senha pelo próprio usuário por e-mail validado.

### E2 – Portal do cidadão (dias 6 a 9)

- **Objetivo:** o cidadão registra e acompanha sem depender de ninguém.
- **Escopo:** portal em `/{slug}` com identidade do órgão; formulário em passos (tipo, assunto, relato, local com mapa opcional, anexos, identificação); pedido LAI com identificação obrigatória; protocolo + código na tela e por e-mail; consulta por protocolo; complementação; Carta de Serviços pública; consentimento LGPD; captcha e limite de requisições; PWA instalável.
- **Fora:** WhatsApp, recurso (vem no E4).
- **Aceite:** registrar, consultar e complementar nos três modos de identificação; nota ≥ 95 no Lighthouse de acessibilidade; navegação completa só com teclado; funciona em celular de 360 px.

### E3 – Painel do ouvidor e do setor (dias 10 a 14)

- **Objetivo:** o ciclo interno completo, do registro à resposta.
- **Escopo:** fila com filtros e busca; detalhe com linha do tempo; serviço `executar_acao()` com todas as transições do diagrama; triagem (reclassificar, juntar duplicadas, arquivar); encaminhar para um ou mais setores; devolução; resposta intermediária e conclusiva; modelos de resposta com variáveis; nota interna; registro de atendimento presencial e telefônico; máscara de dados pessoais para o setor.
- **Fora:** prazos (E4), notificações (E5).
- **Aceite:** teste de ponta a ponta percorre todos os caminhos do diagrama; transição inválida é recusada pelo serviço e por constraint no banco; respondente nunca vê CPF, e-mail ou telefone de manifestação sigilosa.

**Tramitação ampla e comunicação entre áreas (requisito fundamental):**

- Tramitar para um ou mais destinos ao mesmo tempo: **unidade interna**, **pessoa específica** (com aviso pessoal) ou **ente externo** (as pessoas do ente entram com login ou respondem por link seguro com validade; só veem a versão pseudonimizada).
- Cada tramitação tem prazo próprio, responsável e retorno registrados na linha do tempo; devolução, redistribuição e reencaminhamento permitidos; a resposta volta pela mesma cadeia até a ouvidoria, e só a ouvidoria responde ao cidadão.
- **Mensagens internas** entre áreas e colaboradores dentro da manifestação, com aviso e marcação de lida, nunca visíveis ao cidadão.
- **Vínculo manual** entre manifestações (o grafo vem na E10).
- **Encaminhamento automático por assunto (RF-ATE-13):** cada assunto pode ter unidade padrão e prazo; o órgão escolhe entre sugerir (o ouvidor confirma com um clique) ou encaminhar direto, sempre registrado como automático na linha do tempo.
- **Aceite:** uma manifestação vai da ouvidoria para Obras, é reencaminhada à companhia de energia, volta a Obras e depois à ouvidoria com todo o histórico; o ente externo não vê dados do manifestante sigiloso; o link expira e não reabre.

### E4 – Motor de prazos e recursos (dias 15 a 17)

- **Objetivo:** prazos legais confiáveis, o ponto mais cobrado na prova de conceito.
- **Escopo:** cálculo de `prazo_final` (corridos ou úteis, feriados, prorrogação única, suspensão por complementação); job diário de alertas (5 dias, 1 dia, vencido); semáforo na fila; recurso LAI de 1ª e 2ª instância com prazos de interposição e decisão; arquivamento automático quando a complementação não vem.
- **Aceite:** suíte de testes unitários com pelo menos 30 casos de cálculo (virada de mês, feriado, fim de semana, prorrogação após suspensão, recurso fora do prazo).

### E5 – Notificações e pesquisa de satisfação (dias 18 a 19)

- **Escopo:** fila `notificacoes` processada pelo worker com retentativa; e-mails transacionais (registro, andamento, pedido de complementação, resposta, recurso) com templates por órgão; pesquisa de satisfação por link único após a resposta conclusiva (nota 1 a 5, "foi resolvido?", comentário).
- **Aceite:** cada evento visível ao cidadão gera um e-mail; falha de envio fica registrada e é retentada 3 vezes.

**Também na E5:** SMS opcional por órgão (aviso de andamento e código de acesso), por provedor contratado, com custo por mensagem registrado em `notificacoes`.

### E6 – Relatórios e painel (dias 20 a 23)

- **Escopo:** painel com indicadores (volume por tipo, assunto, setor, canal e bairro; tempo médio; % no prazo; satisfação; resolutividade) e filtros de período; exportação CSV, XLSX e PDF; dados abertos sem dados pessoais; **relatório anual de gestão da ouvidoria** gerado em PDF, no formato que a Lei 13.460 pede (art. 15).
- **Aceite:** os números do painel batem com uma consulta SQL de referência no seed; o relatório anual sai em um clique.

**Também na E6:** indicadores de integridade (denúncias por categoria, procedentes e improcedentes, em apuração, tempo médio de apuração); painéis com filtros salvos pelo próprio órgão; exportação em DOCX além de CSV, XLSX e PDF; auditoria exportável.

### E7 – Canal WhatsApp (dias 24 a 27)

- **Escopo:** integração com o BSP escolhido (webhook de entrada com assinatura; envio por API); atendimento guiado por estados (menu, nova manifestação, consultar protocolo, falar com atendente); anexos de foto e áudio; mensagens de modelo aprovadas na Meta para avisos fora da janela de 24 h; fila de atendimento humano no painel; contagem de conversas por órgão para controlar o custo.
- **Fora:** IA na conversa (E8).
- **Aceite:** uma manifestação aberta pelo WhatsApp aparece na fila com canal `whatsapp` e o cidadão recebe o protocolo na conversa.

**Também na E7:** modo só receptivo por órgão (`whatsapp_avisos_ativos = falso`), sem mensagens de andamento pelo WhatsApp.

### E8 – IA de apoio (dias 28 a 31, com o Denio)

- **Escopo:** serviço `services/ia` com três funções: classificar (tipo, assunto, setor sugerido, urgência), resumir e sugerir resposta com base na Carta de Serviços e nos modelos do órgão (busca semântica com pgvector); detecção de dados pessoais no texto; no WhatsApp, respostas a dúvidas frequentes a partir da Carta de Serviços, com transbordo para humano.
- **Regra:** a IA nunca envia nada ao cidadão sozinha no fluxo de ouvidoria. Toda sugestão passa por um servidor e fica em `ia_sugestoes` com aceita ou rejeitada.
- **Aceite:** num lote de 100 manifestações de teste, acerto de assunto ≥ 80% e setor ≥ 75%; tempo de resposta da sugestão < 5 s.

**Também na E8:** manifestação por áudio (WhatsApp e portal) com transcrição automática para texto, que o servidor revisa e edita; o áudio original fica anexado. Dados pessoais mascarados antes de qualquer envio a modelo externo.

### E9 – Preparação para a prova de conceito (dias 32 a 35)

- **Escopo:** seed completo da "Prefeitura de Vila Esperança" (12 setores, 40 assuntos, 300 manifestações em todos os estados, 6 meses de histórico); roteiro de demonstração na ordem dos termos de referência; checklist de conformidade (LGPD, acessibilidade, SLA, backup); teste de carga simples; revisão de segurança (RLS, rotas públicas, uploads); importação em lote (CSV) de manifestações do sistema anterior, para atender os editais que pedem migração.
- **Aceite:** demonstração completa em até 60 minutos, sem erro, ensaiada duas vezes.

**Também na E9:** rodar o checklist completo da prova de conceito da URBAM (50 itens, em `docs/aceite/poc-urbam.md`) como ensaio, com meta de 100% dos eliminatórios; exclusão comprovada dos dados ao fim do contrato e entrega do arquivo de protocolos ao sucessor.

### E10 – Denúncias, comissão de apuração e grafo de vínculos (pós-MVP, semanas 6 a 8)

- **Objetivo:** tratar denúncias com sigilo e apuração formal, como exigem estatais (Lei 13.303/2016) e a proteção ao denunciante (Lei 13.608/2018).
- **Escopo:** comissões e membros; atribuição de denúncia à comissão com acesso restrito; criticidade; apuração com parecer, anexos, decisão final parametrizável e devolução para esclarecimentos; pseudonimização (a ouvidoria edita o texto e oculta anexos, o original fica guardado só para ela); **grafo de vínculos** na tela da manifestação (nós = manifestações, arestas = tipo de vínculo, cor = status), com navegação por clique e sugestão automática de vínculos por mesmo manifestante, mesmo endereço ou mesmo assunto em 90 dias. Visualizador do fluxo do órgão em BPMN 2.0 (bpmn-js, só leitura, logo do bpmn.io visível conforme a licença), gerado a partir da configuração: etapas com os nomes do órgão, setores, prazos por tipo e o caminho da comissão de apuração.
- **Fora:** IA na sugestão de vínculos (fica para a E8). Editor de fluxo e execução de BPMN (fase 2, ver decisão 0004).
- **Aceite:** área e ente externo nunca veem o original pseudonimizado; membro de fora da comissão não abre a apuração; o grafo mostra todos os vínculos de uma manifestação em até 2 cliques; indicadores de integridade batem com a consulta de referência. O diagrama BPMN de cada órgão reflete a configuração atual (mudou um nome de etapa ou prazo, o diagrama muda) e abre sem erro nos navegadores suportados.

**Também na E10:** modelo pronto de **canal de denúncias de assédio e discriminação** (categorias, formulário, fluxo com comissão, textos de proteção ao denunciante), ativável por órgão. Atende conselhos profissionais, autarquias e estatais que contratam só o canal de denúncias, sem a ouvidoria completa.

## Requisitos não funcionais

Estes itens aparecem na maioria dos editais e são checados na prova de conceito ou na habilitação. Valem para todas as entregas.

| Tema | Requisito | Como atender |
| --- | --- | --- |
| LGPD | Base legal e consentimento registrados; dados pessoais mínimos; acesso por papel; retenção configurável; atendimento a pedidos do titular | Consentimento com data no registro; CPF cifrado (pgcrypto); máscara para o setor; rotina de anonimização após o prazo de retenção; exportação dos dados de um titular |
| Acessibilidade | eMAG / WCAG 2.1 nível AA, VLibras, alto contraste, aumento de fonte | Templates Django com Tailwind em padrões acessíveis (rótulos, foco visível, ARIA nas trocas por HTMX); widget oficial do VLibras; teste com axe no CI |
| Auditoria | Quem fez o quê, quando e de onde | Triggers em `auditoria` (antes e depois, IP); trâmites imutáveis |
| Segurança | Isolamento entre órgãos, rotas públicas protegidas, uploads seguros | RLS em todas as tabelas; captcha e limite de requisições; URLs assinadas e verificação de tipo de arquivo; segredos só no servidor |
| Disponibilidade | SLA ≥ 99% ao mês (a URBAM desconta 5% a 20% da mensalidade abaixo disso) | Monitor externo de uptime a cada minuto; página de status; plano pago do Render sem hibernação |
| Backup | Diário, com restauração testada | Backup do Supabase (recuperação pontual no plano Pro) + dump semanal para um bucket separado |
| Desempenho | Fila e detalhe em menos de 2 s | Índices por `orgao_id` + `status` + `prazo_final`; paginação no servidor |
| Devolução dos dados | Exportação completa ao fim do contrato | Exportação do órgão inteiro (JSON + CSV + anexos) pelo admin |

**Atenção à hospedagem no Brasil.** Um terço dos editais analisados pede dados hospedados no Brasil. O Supabase atende, porque tem região em São Paulo e é lá que os dados ficam. O Render, até onde sei, não tem região no Brasil, então a aplicação roda fora (confirme as regiões atuais antes de fechar). Para o MVP isso é aceitável, porque nenhum dado fica gravado no Render. Mas, se um edital exigir que **toda a solução** esteja no Brasil, a aplicação precisa ir para um provedor com região em São Paulo. Por isso o projeto deve ficar empacotado em Docker desde o E0: a mudança vira uma troca de deploy, não de código.

## Segurança e LGPD

Ouvidoria e denúncia tratam dado pessoal e, no canal de assédio, dado sensível. Por isso cada fluxo tem ameaça mapeada e mitigação ligada a um requisito, e há um esboço de RIPD (relatório de impacto à proteção de dados) para o órgão completar. Validar com o jurídico ou o encarregado (DPO) do órgão antes de usar em proposta.

### Modelo de ameaças (STRIDE)

| Fluxo | Ameaça principal | Mitigação | Requisito |
| --- | --- | --- | --- |
| Painel multi-órgão | Vazamento entre órgãos; elevação de privilégio | Manager por órgão + RLS; papel por órgão; 2FA | RN-ACE-01, RN-ACE-02, RF-ACE-04 |
| Denúncia | Identificação do denunciante | Sigilo, pseudonimização, acesso só da comissão | RN-DEN-01, RN-DEN-02 |
| Link do ente externo | Link repassado a terceiros | Expira no prazo e após o uso; só versão pseudonimizada | RN-TRA-03 |
| IA externa | Dado pessoal enviado ao modelo | Mascaramento antes do envio | RNF-IA-03 |
| Consulta por protocolo | Enumeração de protocolos | Código de 8 caracteres; mesma resposta para protocolo inexistente e código errado | RF-POR-04 |
| Portal público | Spam e negação de serviço | Captcha e limite por IP | RNF-POR-08 |
| Uploads | Arquivo malicioso | Tipo verificado pelo conteúdo, 10 MB, URL assinada, bucket privado | RF-POR-06 |
| Webhook WhatsApp | Mensagem forjada | Assinatura do provedor obrigatória | RNF-WPP-01 |
| Auditoria | Apagar o rastro | Trâmites e auditoria imutáveis, com trigger no banco | RNF-CON-04 |

### Esboço do RIPD

| Tema | Conteúdo |
| --- | --- |
| Papéis | O órgão é o controlador; a IA4ALL é operadora. Supabase, Render, BSP do WhatsApp, provedores de e-mail e SMS e o provedor do modelo de IA são suboperadores, listados no contrato. |
| Dados tratados | Identificação e contato do manifestante (exceto anônima), CPF cifrado, relato, anexos e áudio. Denúncia de assédio pode conter dado sensível. |
| Base legal | Cumprimento de obrigação legal e execução de políticas públicas (LGPD, art. 7º, II e III, e art. 23), com as Leis 13.460 e 12.527. Dado sensível: LGPD, art. 11, II, a e b. |
| Retenção | Configurável por órgão, conforme a tabela de temporalidade; depois, anonimização mantendo a estatística (RNF-CON-02). |
| Transferência internacional | A aplicação no Render roda fora do Brasil sem gravar dados; o modelo de IA recebe só texto mascarado. Avaliar as cláusulas do art. 33 da LGPD com o órgão. |
| Direitos do titular | Exportação dos dados de um titular pelo ouvidor (RNF-CON-01). |
| Incidentes | Aviso ao órgão em até 24 h, para ele comunicar a ANPD no prazo da Resolução CD/ANPD nº 15/2024 (3 dias úteis). |

## Base visual

Sim, o produto tem uma base visual única, e nenhuma tela inventa estilo. Toda tela é montada só com componentes de um kit, e cada componente já traz o Tailwind e a acessibilidade embutidos. Assim um erro de acessibilidade é corrigido uma vez, para o sistema inteiro.

| Camada | O que é | Onde fica |
| --- | --- | --- |
| Tokens | Cores, tipografia, espaçamentos, raios e sombras como variáveis CSS. As cores do órgão substituem só os tokens de marca | `assets/entrada.css` (`@theme`) + `orgaos.config` |
| Componentes | Templates Django reutilizáveis, com Tailwind e acessibilidade embutidos | `templates/componentes/` |
| Telas | Montagem de componentes, sem estilo próprio | Templates de cada app |

**Kit da E1:** botão (primário, secundário, perigo, link); campo de formulário (rótulo, ajuda e erro ligados ao campo; texto, área, seleção, data, arquivo); alerta e mensagem (anunciados ao leitor de tela); tabela com ordenação e paginação; cartão; selo de status e semáforo de prazo; modal aberto por HTMX; cabeçalho e rodapé com a marca do órgão; barra de acessibilidade (alto contraste, tamanho da fonte, VLibras); estado vazio; linha do tempo de trâmites.

**Regras:**

1. Tela nova usa só componentes do kit. Precisou de algo que não existe? Cria-se o componente no kit, com teste, nunca um estilo solto na tela.
2. Nada de cor ou tamanho fixo nas telas: só tokens.
3. O catálogo em `/componentes` mostra cada componente em todos os estados (normal, foco, erro, desabilitado, carregando). A revisão visual e o teste de acessibilidade (axe) rodam nele.
4. Referência visual: o Padrão Digital de Governo (gov.br), em cores, tipografia e padrões de formulário. Usamos como inspiração dos tokens, sem importar o CSS deles.
5. Mudança num componente muda todas as telas. Por isso componente só muda por PR com o catálogo atualizado.

**O que isso garante:** menos erro (acessibilidade e responsividade resolvidas no componente), menos código (tela vira montagem), manutenção simples (troca-se num lugar só) e identidade de cada órgão por configuração, sem CSS por cliente.

## Matriz de aderência aos editais

O MVP atende 39 dos 59 requisitos que aparecem nos editais e atende em parte outros 6. Quase tudo o que falta é pacote (site, transparência, diário oficial) ou fase 2. O único bloqueio sem solução técnica é o atestado de capacidade técnica.

A coluna % é a fração dos 50 editais analisados (abertos em 26/11/2026 e encerrados desde março) em que o requisito aparece. A coluna de aderência é editável: atualize conforme as entregas forem aceitas.

### Núcleo de ouvidoria e e-SIC

| Requisito do edital | % | Entrega | Aderência | Observação |
| --- | --- | --- | --- | --- |
| e-SIC: pedido de acesso à informação (LAI) | 76% | E2 | Atende no MVP |  |
| Anexos na manifestação | 76% | E2 | Atende no MVP |  |
| Tramitação entre setores | 68% | E3 | Atende no MVP |  |
| Pedido de complementação | 68% | E3, E4 | Atende no MVP | Suspende o prazo |
| Recurso LAI em 1ª e 2ª instância | 66% | E4 | Atende no MVP |  |
| Prazos legais com alerta | 64% | E4 | Atende no MVP |  |
| Relatórios estatísticos | 62% | E6 | Atende no MVP |  |
| Manifestação anônima | 58% | E2 | Atende no MVP |  |
| Protocolo e consulta de andamento | 56% | E2 | Atende no MVP |  |
| Painel de indicadores | 56% | E6 | Atende no MVP |  |
| Exportação e dados abertos | 54% | E6 | Atende no MVP |  |
| Classificação por assunto | 42% | E1, E3 | Atende no MVP |  |
| Registro por tipo (reclamação, denúncia, sugestão, elogio, solicitação) | 38% | E2 | Atende no MVP |  |
| Carta de Serviços ao Usuário | 36% | E2 | Atende no MVP |  |
| Pesquisa de satisfação | 34% | E5 | Atende no MVP |  |
| Histórico da manifestação | 32% | E3 | Atende no MVP |  |
| Modelos de resposta | 16% | E3 | Atende no MVP |  |
| Geolocalização e mapa | 48% | E2, E6 | Parcial | Local com mapa no registro e volume por bairro; mapa de ocorrências no painel fica para depois |
| Resposta intermediária e conclusiva | 12% | E3 | Atende no MVP | Diferencial |
| Sigilo do manifestante | 4% | E2, E3 | Atende no MVP | Diferencial |
| Relatório anual de gestão | 4% | E6 | Atende no MVP | Diferencial |
| Notificação por e-mail, SMS ou WhatsApp | 42% | E5, E7 | Parcial | E-mail e WhatsApp; SMS fora |

### Canais e IA

| Requisito do edital | % | Entrega | Aderência | Observação |
| --- | --- | --- | --- | --- |
| Canal WhatsApp | 66% | E7 | Atende no MVP |  |
| API oficial da Meta por BSP | 26% | E7 | Atende no MVP | Depende do BSP escolhido |
| Chatbot com transbordo e fila de atendentes | 28% | E7, E8 | Atende no MVP |  |
| IA generativa no atendimento | 24% | E8 | Atende no MVP | Com dados pessoais mascarados antes do envio |
| Triagem e classificação por IA | 32% | E8 | Atende no MVP |  |
| Omnicanal (web, WhatsApp, e-mail, telefone, presencial) | 32% | E3, E7 | Parcial | Telefone e presencial por registro manual; sem telefonia integrada |
| Webchat no site | 14% | — | Fase 2 |  |
| Disparo em massa e comunicados segmentados | 40% | — | Fora | Entra com a comunicação ativa da fase 2 |
| Aplicativo nativo Android/iOS | 50% | E2 | Parcial | PWA instalável; publicação nas lojas por empacotador depois |
| Telefonia, 0800 e URA | 34% | — | Parceiro |  |
| Registro de atendimento presencial e telefônico | 36% | E3 | Atende no MVP |  |
| Agendamento de atendimento | 48% | — | Fase 2 |  |

### Módulos de pacote

| Requisito do edital | % | Entrega | Aderência | Observação |
| --- | --- | --- | --- | --- |
| Portal institucional (site) | 54% | — | Parceiro | Sem ele, ficam de fora os editais de "site + ouvidoria" |
| Portal da transparência | 44% | — | Parceiro | Depende de integração com o ERP contábil |
| Diário oficial eletrônico | 40% | — | Parceiro |  |
| Enquetes e consultas públicas | 42% | — | Fase 2 | Módulo de participação da fase 2 |
| Assinatura eletrônica | 66% | — | Fase 2 | Integrar com gov.br ou ICP-Brasil, não desenvolver |
| Protocolo e processo administrativo digital | 34% | — | Fora | Outro produto (gestão documental) |
| Zeladoria com equipe de campo | 12% | — | Fase 2 |  |

### Conformidade e técnica

| Requisito do edital | % | Entrega | Aderência | Observação |
| --- | --- | --- | --- | --- |
| LGPD | 86% | Todas | Atende no MVP |  |
| Hospedagem em nuvem com backup | 80% | E0, E9 | Atende no MVP |  |
| Perfis e permissões por usuário e setor | 78% | E1 | Atende no MVP |  |
| Acessibilidade (eMAG/WCAG, VLibras) | 76% | E2 | Atende no MVP |  |
| Responsivo no celular | 68% | E2 | Atende no MVP |  |
| Trilha de auditoria | 60% | E1 | Atende no MVP |  |
| Data center no Brasil | 34% | E0 | Parcial | Dados no Supabase São Paulo; a aplicação no Render roda fora do Brasil |
| SLA ≥ 99% | 60% | E9 | Atende no MVP | Plano pago e monitor de disponibilidade |
| API e integração com sistemas | 78% | E3 | Parcial | API própria pronta; integrações específicas sob demanda |
| Login gov.br | 20% | — | Fase 2 |  |
| Integração com Fala.BR / e-OUV | 4% | — | Fora | Municípios quase não pedem |
| Migração de dados do sistema atual | 48% | E9 | Atende no MVP | Importação em lote por CSV |
| Devolução dos dados ao fim do contrato | 42% | E9 | Atende no MVP |  |

### Serviços e habilitação

| Requisito do edital | % | Entrega | Aderência | Observação |
| --- | --- | --- | --- | --- |
| Treinamento dos servidores | 90% | — | Atende no MVP | Serviço: preparar material e roteiro |
| Suporte técnico com prazos | 90% | — | Atende no MVP | Serviço: definir canais e prazos de atendimento |
| Prova de conceito | 70% | E9 | Atende no MVP |  |
| Implantação em até 30 dias | 40% | E1 | Atende no MVP | Por configuração, sem código |
| Atestado de capacidade técnica | 64% | — | Fora | O gargalo: vem dos primeiros contratos por dispensa |

**Ações que saem da matriz:** a migração por CSV entrou na E9; os parceiros de portal e telefonia são decisão comercial; o atestado se resolve vendendo as primeiras dispensas.

## Fase 2: módulo para câmaras e assembleias com IA

Sim, teremos esse módulo, mas como **camadas sobre o mesmo núcleo**, não como outro produto. O edital da Assembleia Legislativa do RS (R$ 6,27 mi, 9 módulos) mostra o pacote que o Legislativo quer. Um pacote parecido, em escala de câmara municipal, sai quase inteiro do que o MVP já constrói.

| Módulo | O que faz | Reaproveita do MVP | IA (Denio) |
| --- | --- | --- | --- |
| Ouvidoria e e-SIC do Legislativo | O MVP, com `tipo = camara/assembleia` | Tudo | Triagem e sugestão de resposta |
| WhatsApp do cidadão com IA | Tira dúvidas sobre a câmara, projetos e serviços; registra demanda | E7 + E8 | Respostas a partir de leis, projetos e Carta de Serviços, com transbordo humano |
| Gabinete digital (painel do vereador) | Demandas do cidadão por vereador, bairro e tema; resposta pelo gabinete | Manifestações, setores = gabinetes, mapa | Agrupar demandas por tema e bairro; gerar resumo semanal para o vereador |
| **Emendas impositivas (ADPF 854)** | Cadastro da emenda, beneficiário, plano de trabalho, execução e painel público de rastreabilidade | Fluxo, prazos, auditoria, dados abertos | Alertas de inconsistência (emenda sem plano, execução parada, beneficiário repetido) |
| Participação: consultas e enquetes sobre projetos | Cidadão opina sobre projetos de lei; resultado público | Portal, identificação, relatórios | Resumo do projeto em linguagem simples; síntese das opiniões |
| Comunicação ativa | Avisos de sessões e audiências por WhatsApp e e-mail, por tema de interesse | E5 + E7 | Segmentar por interesse |

**Sequência:** depois do MVP vem primeiro o módulo de emendas, porque tem prazo legal e ninguém vende software para isso. Em seguida o gabinete digital, que é o que o vereador enxerga e usa politicamente. Participação e comunicação ativa vêm por último.

**Antes de especificar as emendas:** ler a íntegra da decisão da ADPF 854 e as orientações do tribunal de contas do estado-alvo. Os detalhes que viram funcionalidade (plano de trabalho, conta, prazos, formato do painel) dependem desses textos, e até agora li só as notícias do STF.

**Para assembleias estaduais:** o mesmo pacote serve, mas a venda é por pregão grande (como o do RS), com prova de conceito pesada e exigência de atestados. É alvo depois de ter algumas câmaras como referência, não antes.

**Novo segmento: canal de denúncias avulso.** Na ampliação da pesquisa (cerca de 80 editais de 2025 e 2026) apareceram compras só de canal de denúncias e de assédio: CAU-DF (R$ 8.670, dispensa), CAU-PR (R$ 16.307 estimado), Faculdade de Medicina de Jundiaí (R$ 34.106), CREA-PR (estimado R$ 77.400, contratado por R$ 46.100 no terceiro pregão do ano) e Caixa (R$ 2,06 milhões, com analistas). Conselhos profissionais são centenas de autarquias que compram por dispensa. O produto atende esse segmento com o módulo da E10 ligado e a ouvidoria desligada, sem código novo.

**Também na fase 2:** login integrado ao diretório do órgão (LDAP ou Active Directory), pedido em cerca de 20% dos editais analisados, junto com o login gov.br.

**Também na fase 2: integração com o Fala.BR (CGU).** Muitos municípios usam o Fala.BR, plataforma gratuita da CGU. A API dele, aberta a qualquer esfera e poder, permite registrar, consultar, responder e encaminhar manifestações, com perfis de atendente, respondente e observador (OAuth 2.0). Com ela, o órgão recebe na nossa fila o que chega pelo Fala.BR e responde dali, sem trabalho em dobro. O acesso é pedido à Ouvidoria-Geral da União e começa no ambiente de treinamento; só vai para produção depois que a CGU aprova os testes, por isso o pedido deve sair cedo. Fonte: [Como utilizar a API do Fala.BR](https://wiki.cgu.gov.br/images/1/18/Como_utilizar_a_API_do_Fala.BR.pdf).

## Fase 3: BI e camada analítica

O BI fica dentro do próprio sistema e lê o schema `analitico`, no mesmo banco do Supabase: nenhuma infraestrutura nova e nenhum custo fixo a mais (decisão 0006). O painel da E6 já lê dessa camada, então a fase 3 amplia sem retrabalho.

| Componente | O que entrega | Como |
| --- | --- | --- |
| Camada analítica | Fatos (manifestação, tramitação, avaliação) e dimensões (tempo, assunto, setor, canal, bairro, órgão), sem dado pessoal | Views materializadas em modelo estrela, atualizadas de madrugada |
| BI simples | Painéis com filtros, comparação entre períodos e setores, exportação | Telas do próprio sistema com gráficos, sem Metabase ou Superset |
| Comparativo entre órgãos | Posição do órgão frente a órgãos de porte e região parecidos, anonimizada | Só com autorização prevista em contrato |
| Grafo analítico | Recorrência por endereço, assunto e setor; pontos quentes | Tabela de arestas e consultas recursivas no Postgres |
| Consulta em linguagem natural | O gestor pergunta em português e recebe tabela ou gráfico, com o SQL visível | O LLM lê os comentários do banco; só SELECT no schema `analitico`, papel só leitura, filtro por órgão, limite de linhas e de tempo |

**Quando separar o armazenamento:** se a atualização noturna passar de 15 minutos ou a consulta analítica afetar o tempo da fila. Aí entra uma réplica de leitura ou a estrutura própria, e as telas não mudam.

## Fase 4: inteligência para políticas públicas

A fase 4 transforma o que os cidadãos relatam em evidência para o gestor decidir quais políticas criar, ajustar ou encerrar. A base legal já existe: a Lei 13.460 manda a ouvidoria apontar falhas e sugerir melhorias no relatório anual (art. 14) e analisar os pontos recorrentes (art. 15). Nos editais que analisamos isso não aparece como exigência, o que faz dele diferencial e não requisito.

| Sinal nos dados | Sugestão ao gestor | Exemplo |
| --- | --- | --- |
| Tema crescente sem programa correspondente no orçamento | Criar | Reclamações de iluminação num bairro novo sobem 40% no ano, sem ação prevista |
| Serviço com reclamação recorrente e satisfação baixa | Ajustar | Agendamento da UBS com respostas fora do prazo em 3 trimestres seguidos |
| Programa com gasto alto e demanda ou avaliação baixas | Rever ou encerrar | Linha de ônibus com custo alto, pouca demanda registrada e nota baixa |

**Fontes:** camada analítica das manifestações, Carta de Serviços e dados abertos (orçamento no Siconfi, IBGE, DataSUS, INEP).

**Regras:**

1. A IA sugere com evidência e grau de confiança; quem decide é o gestor. Texto neutro, sem juízo político.
2. Quem reclama não representa toda a população: os números são ponderados por bairro e população (IBGE), e o relatório diz isso.
3. Só dado agregado e anonimizado.
4. Cada sugestão mostra os números de origem e entra no relatório anual do art. 14 como proposta de melhoria.

**Produtos:** relatório anual com propostas de melhoria geradas a partir dos dados, e um radar trimestral de políticas para o prefeito ou o presidente da câmara.

## Riscos

O maior risco não é técnico: é o atestado de capacidade técnica que os editais pedem. Os demais têm mitigação já prevista no método e na arquitetura.

| Risco | Probabilidade | Impacto | Mitigação | Dono |
| --- | --- | --- | --- | --- |
| Edital exige atestado que ainda não temos | Alta | Alto | Primeiro contrato por dispensa (até R$ 65.492,11 em 2026) ou piloto que gere atestado | Carlos |
| Escopo cresce e a entrega atrasa | Alta | Alto | Timebox fixo, ideia nova vai para o backlog, demo de sexta | Carlos |
| Agente inventa regra de negócio | Média | Alto | Requisito com código e cenário; parar diante de ambiguidade; revisor independente | Claude |
| Vazamento entre órgãos | Baixa | Crítico | Duas camadas (manager + RLS) e teste de isolamento em toda tabela | Claude |
| Aprovação da conta WhatsApp demora | Média | Médio | Contratar o BSP já; o WhatsApp (E7) ficou para logo depois do MVP | Carlos |
| IA não atinge 80% de assunto e 75% de setor | Média | Médio | A IA é apoio: abaixo da meta, a sugestão fica desligada sem afetar o fluxo | Denio |
| Edital exige toda a solução no Brasil | Média | Médio | Docker desde a E0; levar a aplicação para provedor com região em São Paulo | Carlos |
| Atualização de ferramenta quebra o fluxo (OpenSpec, Bob) | Média | Baixo | Versão fixada no CI; subir versão é decisão registrada | Claude |

## Fora do MVP

O MVP tem 5 semanas (decisão 0007). Tudo abaixo tem destino definido e entra na ordem em que os editais pedirem.

| Item | Destino | Motivo |
| --- | --- | --- |
| WhatsApp e SMS (E7) | Pós-MVP, semanas 6 a 8 | Contratar o provedor já, porque a aprovação demora |
| Denúncias, comissão e grafo de vínculos (E10) | Pós-MVP, semanas 6 a 8 | Segmento de conselhos e estatais; vem logo depois |
| Regras de automação, ações em lote e reiteração (E11) | Pós-MVP, semanas 6 a 8 | Ganho de produtividade, não cai na prova de conceito |
| Módulo de Informações (Carta de Serviços completa) | Fase 2 | No MVP o portal só aponta para a carta do órgão |
| Rede com ouvidoria-geral e seccionais | Fase 2 | Os primeiros clientes são órgãos únicos |
| Login gov.br e LDAP / Active Directory | Fase 2 | Exigem credenciamento e são pedidos por poucos editais |
| Editor e execução de fluxo BPMN | Fase 2 (decisão 0004) | As regras de automação cobrem o essencial |
| Modo offline, integração com telefonia, painel público | Fase 2 | Diferenciais, não requisitos |
| Módulo de câmaras e assembleias | Fase 2 | Ver seção própria |
| App nativo | Não planejado | O PWA cobre instalação e avisos |
| Zeladoria com equipe de campo | Não planejado | Outro produto e outro comprador |
| Portal da transparência ativa e diário oficial | Não planejado | Mercado dominado; só a transparência passiva (e-SIC) entra |
| Certificação ISO 27001 | Depois dos primeiros contratos | Custo e prazo incompatíveis com o MVP |

## Método de execução: como não repetir o GOVERNYX

Nenhum método é infalível. Este foi feito para que um desvio apareça em dias, não em meses. O GOVERNYX andou em círculos porque o "pronto" nunca era verificável, o escopo crescia e o rumo mudava junto com o arquiteto. Aqui, cada entrega tem uma semana, testes escritos antes do código e uma demonstração na sexta, com aceite ou corte de escopo.

*Diagram: Cada entrega fecha em uma semana: teste antes, demo na sexta (ciclo semanal de cada entrega · 5 passos e o aceite)*

### As 7 regras

1. **Uma fonte da verdade.** `docs/SPEC.md` no repositório. Escopo só muda por pull request na especificação, aprovado pelo Carlos.
2. **Um decisor, um arquiteto.** Carlos decide produto. Claude é o único arquiteto e revisor. IBM Bob e OpenCode executam. Denio é dono do serviço de IA. Outro modelo pode dar opinião, mas não muda a arquitetura no meio de uma entrega.
3. **Teste de aceite antes do código.** O primeiro pull request de cada entrega transforma os critérios de aceite em testes que falham (pytest-django e Playwright). A entrega termina quando eles passam, não quando "parece pronta".
4. **Prazo fixo, escopo flexível.** Atrasou, o que sobrou vai para o backlog. O prazo não estica.
5. **Pull request pequeno.** Até cerca de 400 linhas, no máximo 2 voltas de revisão. Travou mais de 1 dia, o Carlos decide na hora.
6. **Demo toda sexta.** Vídeo de 5 minutos da entrega rodando no ambiente de teste, e a matriz de aderência atualizada.
7. **Decisão registrada não se rediscute.** Cada decisão de arquitetura vira um registro curto em `docs/decisoes/` (contexto, decisão, consequência). Só volta à mesa com fato novo.

### Dentro de cada entrega: quatro fases com porta

Cada entrega passa por quatro fases, e nenhuma começa sem a anterior aprovada. O erro mais barato é o que se pega no plano, antes de existir código.

1. **Especificar.** A seção da entrega nesta especificação, com escopo, o que fica de fora e critérios de aceite. Aprovação: Carlos.
2. **Planejar.** O IBM Bob lê o código e a especificação sem alterar nada (modo de planejamento), lista as dúvidas e propõe o plano em `openspec/changes/<entrega>/tasks.md`: arquivos que vai tocar, migrações, riscos e a quebra em tarefas de até meio dia. Aprovação: eu reviso, Carlos dá o sinal verde.
3. **Implementar.** Uma tarefa por vez, cada uma num **contexto limpo**: sessão nova do agente com só a entrega, o plano aprovado e os arquivos daquela tarefa. Nunca arrastar a conversa de uma tarefa para outra. Os testes de aceite são a primeira tarefa.
4. **Verificar.** CI verde, revisão no PR e demo de sexta.

### Métricas do próprio processo

Medidas a cada sexta, junto com a demo, para saber se o método está funcionando e não só se o código está saindo.

| Métrica | Meta | Se ficar abaixo por 2 semanas |
| --- | --- | --- |
| Entregas aceitas na sexta prevista | 100% | Tarefas grandes demais: quebrar mais no plano |
| PRs aprovados na primeira revisão | ≥ 60% | Plano ou especificação vagos: detalhar antes de implementar |
| Tempo entre abrir e fazer merge de um PR | ≤ 1 dia | PR grande demais ou revisão travada |
| Testes de aceite escritos antes do código | 100% | Regra 3 sendo pulada: parar e corrigir |
| Itens que entraram no backlog durante a entrega | Registrados, nenhum implementado | Escopo vazando: voltar à regra 4 |

### Práticas técnicas

| Prática | Ferramenta | O que evita |
| --- | --- | --- |
| Models como fonte única do esquema | Django ORM + `makemigrations --check` no CI | Banco e código fora de sincronia |
| Migrações versionadas e banco descartável | Migrações do Django; Postgres local por docker compose (no Mac ou na relíquia) | Mudança de banco feita à mão e sem volta |
| Validação em toda entrada | Formulários do Django | Dado inválido chegando ao banco |
| Testes em camadas | pytest-django (lógica, isolamento entre órgãos, fluxos), Playwright (ponta a ponta), axe (acessibilidade) | Regressão silenciosa |
| Checagem de segurança do Django | `manage.py check --deploy` no CI | HTTPS, cookies ou cabeçalhos mal configurados |
| Merge só com CI verde | GitHub Actions com regra de proteção na `main` | Código quebrado na base |
| Varredura de segredos em todo PR | Gitleaks no CI + proteção de push do GitHub | Chave vazada no repositório |
| Dependências vulneráveis | Dependabot + `pip-audit` e `npm audit` no CI | Biblioteca com falha conhecida em produção |
| Dependências reprodutíveis | uv com `uv.lock` | "Na minha máquina funciona" |
| Ambiente por pull request | Preview do Render (conferir se o plano inclui) | Testar só depois do merge |
| Erros e disponibilidade visíveis | Sentry + monitor de uptime | Descobrir falha pelo cliente |
| Módulos ligados por órgão | Flags em `orgaos.config` | Deploy para ligar uma função |
| IA medida, não achada | Conjunto fixo de 100 manifestações de teste, rodado a cada mudança de prompt ou modelo | Piorar a IA sem perceber |
| Histórico legível | Commits padronizados e changelog automático | Não saber o que mudou |

### Sinais de alerta: parar e corrigir

- Entrega sem testes de aceite até o segundo dia.
- Pull request aberto há mais de 3 dias.
- A mesma discussão de arquitetura pela segunda vez.
- Escopo novo entrando sem pull request na especificação.
- Sexta-feira sem demo.

## Convenções para os agentes

Coloque esta seção no `AGENTS.md` da raiz do repositório. O IBM Bob e o OpenCode leem esse arquivo automaticamente antes de cada tarefa.

```
web/                 projeto Django 5.2 (Python 3.12, uv)
  config/                 settings, urls, wsgi
  nucleo/                 órgãos, setores, membros, auditoria (E1)
  <app>/                  um app por domínio: manifestacoes, prazos, notificacoes, relatorios...
  templates/              templates base; cada app tem os seus
  assets/entrada.css      fonte do Tailwind (gera static/css/app.css)
  static/vendor/          htmx.min.js, alpine.min.js (sem CDN)
services/ia/         FastAPI (Python 3.12), serviço de IA do Denio
docs/SPEC.md         este documento
docs/planos/         plano de cada entrega
docs/decisoes/       decisões de arquitetura
docker-compose.yml   Postgres local
```

- **Regras de negócio num lugar só:** transição de estado e prazos em serviços (`<app>/servicos.py`), nunca em views ou templates. Auditoria e restrições críticas também no banco, por trigger e constraint.
- **Nomes em português** para tabelas, colunas e domínio (`manifestacoes`, `prazo_final`); inglês só para código técnico genérico.
- **Toda tabela nova** nasce com `orgao`, manager filtrado por órgão, política RLS e teste de isolamento. Sem exceção.
- **Sem segredo no código:** tudo por variável de ambiente (`.env.example`).
- **Testes:** pytest-django para lógica, isolamento entre órgãos e fluxos; Playwright para ponta a ponta a partir da E2.
- **Uma entrega = um branch + um pull request**, com descrição do que foi feito e de como testar. Eu reviso antes do merge.
- **Definition of done:** CI verde; critérios de aceite da entrega demonstrados; migrações aplicadas só no banco de teste; `docs/SPEC.md` atualizado se algo mudou; nenhum dado real usado.

### Limites do agente (também no `AGENTS.md`)

| Nível | O agente... |
| --- | --- |
| **Faz sozinho** | Ler qualquer arquivo; criar e editar código e testes dentro da tarefa aprovada; rodar testes, lint e typecheck; abrir PR |
| **Pede aprovação antes** | Criar ou alterar migração de banco; mudar política de RLS ou papel de acesso; adicionar dependência nova; mudar algo fora dos arquivos previstos no plano; alterar esta especificação |
| **Nunca faz** | Commitar segredo ou `.env`; editar migração já aplicada; acessar ou alterar o banco de produção; desligar teste ou regra de CI para "passar"; usar dado real de cidadão; fazer merge do próprio PR |

**Decisões em aberto (para você fechar):**

- [ ] BSP do WhatsApp (parceiro para a API oficial da Meta) e quem paga as conversas.
- [ ] Provedor de e-mail transacional.
- [ ] Modelo de IA do serviço do Denio e onde ele roda (custo por manifestação).
- [ ] Nome comercial do produto.
- [ ] Estado-alvo para o módulo de emendas (define qual tribunal de contas seguir).

## Glossário

| Termo | Significado |
| --- | --- |
| Manifestação | Reclamação, denúncia, elogio, sugestão, solicitação ou pedido LAI registrado pelo cidadão |
| Pedido LAI (e-SIC) | Pedido de acesso à informação (Lei 12.527); exige identificação e admite recurso |
| Protocolo e código | Número público da manifestação e código secreto de 8 caracteres que dá acesso ao acompanhamento |
| Identificada, sigilosa, anônima | Identificada: dados visíveis ao ouvidor. Sigilosa: só o ouvidor sabe quem é. Anônima: nenhum dado pessoal coletado |
| Tramitação | Envio da manifestação a setor, colaborador ou ente externo, com prazo, responsável e retorno próprios |
| Ente externo | Organização fora do órgão (concessionária, outro órgão) que responde por link seguro, sem login |
| Respondente | Servidor do setor que responde à ouvidoria; vê os dados pessoais mascarados |
| Resposta intermediária | Informa providências sem encerrar e sem parar o prazo |
| Resposta conclusiva | Resposta final da ouvidoria, que encerra a manifestação |
| Complementação | Pedido de mais informações ao cidadão; suspende o prazo |
| Prorrogação | Extensão única do prazo, feita pelo ouvidor, com justificativa visível ao cidadão |
| Pseudonimização | Versão editada do texto sem dados que identifiquem o denunciante; o original fica só com a ouvidoria |
| Comissão de apuração | Grupo que apura uma denúncia com acesso restrito, parecer e decisão |
| Vínculo | Relação registrada entre duas manifestações (mesmo fato, mesmo manifestante, mesmo endereço) |
| Órgão | Cada cliente do SaaS (prefeitura, câmara, conselho, estatal), com dados isolados dos demais |
| Mudança (OpenSpec) | Pacote de requisitos de uma entrega, com proposta, cenários, desenho e tarefas |
| Prova de conceito | Demonstração exigida pelo edital antes da contratação, com itens eliminatórios |

## Histórico de versões

| Data | Versão | Mudança |
| --- | --- | --- |
| 16/12/2026 | 0.5 | Requisitos verificáveis no OpenSpec (117 requisitos, 130 cenários); executores IBM Bob e OpenCode; segurança e LGPD, fora do escopo, riscos e glossário; 3FN com banco comentado, camada analítica, fases 3 e 4 e integração com o Fala.BR; unidades e pessoas de entes externos, reencaminhamento com retorno pela cadeia e cinco situações da manifestação; MVP enxugado para 5 semanas (decisão 0007) com requisitos inspirados no SOI legado |
| 11/12/2026 | 0.4 | 2FA, SMS, transcrição de áudio, canal de assédio e segmento de canal de denúncias |
| 10/12/2026 | 0.3 | Requisitos do edital URBAM: tramitação ampla, grafo de vínculos, BPMN só visualizador e a semana extra (E10) |
| 10/12/2026 | 0.2 | Troca para Django + Tailwind + HTMX e base visual |
| 27/11/2026 | 0.1 | Primeira versão |
