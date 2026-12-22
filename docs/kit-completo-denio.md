# VOX.ia – kit completo para o Denio

Dec 16, 2026 · @Carlos Negrao

## Resumo

Denio, a partir de agora você é o dono da linha de negócio VOX.ia: produto, desenvolvimento e venda. O Carlos fica com o monitor de editais e te passa as oportunidades. Este kit reúne tudo o que foi decidido para você ir do primeiro dia até o MVP vendido.

**VOX.ia — Plataforma Inteligente de Ouvidoria e Gestão de Manifestações** (“Toda voz importa.”) é o SaaS da IA4ALL para ouvidoria, e-SIC/LAI e canal de denúncias, vendido a prefeituras, câmaras, conselhos profissionais e estatais. Um sistema só atende muitos órgãos, com dados isolados entre eles.

**Onde estamos em 16/12/2026:**

| Frente | Situação |
| --- | --- |
| Especificação | Pronta: `docs/SPEC.md` e 117 requisitos com código e cenário no OpenSpec |
| Código | Fundação pronta: Django rodando, kit visual com 17 componentes, 5 telas de protótipo, serviço de IA em esqueleto, CI, 11 testes passando |
| Infraestrutura | A criar: GitHub, Supabase (São Paulo) e Render |
| Mercado | Monitor do PNCP rodando de segunda a sexta; ouvidoria tem edital abrindo toda semana |
| Prazo | MVP em 5 semanas a partir do início da E1 |

O que estava espalhado em conversas e documentos está aqui, com o caminho de cada arquivo no fim.

## Papéis e decisões

Cada decisão tem um dono só. Foi a falta disso que fez o GOVERNYX andar em círculos.

| Quem | Papel | Decide |
| --- | --- | --- |
| **Denio** | Dono da linha de negócio VOX.ia | Escopo de cada entrega, prioridades, arquitetura dentro das decisões registradas, preço, quais editais disputar, quando o MVP está pronto |
| **Carlos** | Monitor de mercado e sócio | Repassa editais e oportunidades; é consultado em mudanças que alterem o rumo do produto |
| **Claude** | Arquiteto e revisor | Revisa cada plano (`design.md` e `tasks.md`) e cada PR antes do merge; não decide produto |
| **IBM Bob e OpenCode** | Executores | Planejam e programam dentro do `AGENTS.md`; nunca fazem merge do próprio PR |

**Regras de decisão:**

1. Em dúvida sobre regra de negócio, vale a Lei 13.460/2017 e a LAI (Lei 12.527/2011).
2. Mudou arquitetura ou regra importante: registra em `docs/decisoes/NNNN-titulo.md` (contexto, decisão, consequência). Já existem as decisões 0001 a 0009.
3. Ideia nova durante uma entrega não entra nela: vai para `docs/backlog.md`.
4. Se uma semana atrasar, corta-se escopo da semana 5. O MVP não estica.

## O negócio

Ouvidoria é obrigação legal de todo órgão público (Lei 13.460/2017 e LAI), e no PNCP aparece edital novo toda semana. Lemos cerca de 95 editais: o VOX.ia planejado atende em média 81% dos requisitos de 50 deles, e 94% do que é só ouvidoria.

**Segmentos, em ordem de prioridade:**

| Segmento | Por que | O que costumam pedir |
| --- | --- | --- |
| Prefeituras | Maior volume de editais | Ouvidoria, e-SIC, WhatsApp, relatórios, prova de conceito |
| Conselhos profissionais e autarquias | Compram só o canal de denúncias e assédio, contrato pequeno e rápido | Canal de denúncia sigiloso, comissão de apuração, 2FA |
| Câmaras municipais | Lei nova: transparência de emendas parlamentares (STF, ADPF 854) a partir de 2026 | Ouvidoria + WhatsApp + emendas (fase 2) |
| Estatais | Lei 13.303 exige canal de denúncias | Apuração formal, integração, LDAP |

**Preços que vimos em contratos e editais (referência, não tabela):**

| Órgão | Objeto | Valor |
| --- | --- | --- |
| CAU-DF | Canal de denúncias | R$ 8.670 |
| CAU-PR | Canal de denúncias | R$ 16.307 |
| Faculdade de Medicina de Jundiaí | Ouvidoria e canal de denúncias | R$ 34.106 |
| CREA-PR | Canal de denúncias | R$ 77.400 estimado; R$ 46.100 homologado |
| Caixa | Canal de denúncias corporativo | R$ 2,06 milhões |

**Como vender:**

1. **Dispensa de licitação** até R$ 65.492,11 em 2026 (Decreto 12.807/2025): o caminho mais rápido para o primeiro contrato e o primeiro atestado.
2. **Atestado de capacidade técnica** é a principal barreira nas licitações maiores. Caminhos: o primeiro contrato por dispensa ou piloto, e pedir à Codeplan (hoje IPEDF) o atestado do contrato do SOI, o sistema de ouvidoria do GDF que o Carlos fez nos anos 2000.
3. **Prova de conceito:** a maioria das licitações médias testa o sistema ao vivo. O MVP foi desenhado para isso; `docs/aceite/poc-urbam.md` tem um checklist real com 50 itens.
4. **Monitor do PNCP:** o Carlos recebe todo dia útil os editais classificados por aderência e te repassa os de aderência alta.

Análises completas: [o que os editais pedem](https://claude.ai/artifact/XeF4dfRL1xkyUhFw1f8bgv) e [nichos GovTech](https://claude.ai/artifact/QSTHkaW4tH6SuH2V8ktndj) (cópias em `docs/mercado/`).

## O produto

O MVP faz bem o núcleo que todo edital cobra; o resto vem depois, na ordem em que os editais pedirem (decisão 0007).

**No MVP:**

- **Órgãos e acesso:** órgão com unidades, pessoas e entes externos (ex.: a companhia de energia com os técnicos dela), papéis, login em dois fatores, isolamento total entre órgãos, auditoria.
- **Registro:** portal do cidadão e registro interno; ouvidoria e pedido LAI; identificada, sigilosa ou anônima; pessoa física ou jurídica; local por CEP, mapa ou localização do celular.
- **Tramitação:** encaminhar, reencaminhar e devolver com despacho e parecer; a resposta volta pela mesma cadeia e só a ouvidoria responde ao cidadão; encaminhamento automático por assunto; registro de ciência; dados pessoais ocultos até alguém pedir para ver, com registro.
- **Situações:** Aberta, Em andamento, Pendente, Respondida e Encerrada; o atraso aparece como semáforo.
- **Prazos:** os da Lei 13.460 (30 + 30 dias) e da LAI (20 + 10), com dias úteis, feriados, suspensão, prorrogação única, alertas e recurso LAI.
- **Avisos e relatórios:** e-mail ao cidadão, pesquisa de satisfação, painel, exportação e relatório anual da Lei 13.460.
- **IA (trilha paralela):** classificação, resposta consolidada, sugestão de destino, resumo e transcrição de áudio.

**Depois do MVP:**

| Quando | O quê |
| --- | --- |
| Semanas 6 a 8 | WhatsApp e SMS (E7); denúncias, comissão e grafo de vínculos (E10); regras de automação, ações em lote e reiteração (E11) |
| Fase 2 | Módulo de Informações (Carta de Serviços completa), rede com ouvidoria-geral e seccionais, gov.br, LDAP, integração com o Fala.BR da CGU, módulo para câmaras |
| Fase 3 | BI e camada analítica, grafo analítico, consulta em linguagem natural |
| Fase 4 | Inteligência para políticas públicas: sugerir o que criar, ajustar ou encerrar, com base nos dados |

**Base técnica:** Django 5.2, Postgres no Supabase (São Paulo), Tailwind, HTMX, serviço de IA em FastAPI, Docker no Render. Banco em 3FN com todos os objetos comentados, endereço normalizado com coordenadas e código IBGE.

## Roteiro do MVP em 5 semanas

Cada semana fecha com demonstração na sexta. Uma entrega só começa quando a anterior passou nos testes de aceite. A pasta de cada entrega está em `openspec/changes/`.

| Semana | Entrega (pasta) | Pronto quando |
| --- | --- | --- |
| 0 (antes) | E0 Fundação (`e0-fundacao`) | Repositório no GitHub, CI verde, `/health` respondendo no Render com banco no Supabase |
| 1 | E1 Órgãos e acesso (`e1-orgaos-acesso`) | Teste prova que o órgão A não lê nem grava nada do órgão B; 2FA; auditoria; unidades e pessoas externas cadastradas |
| 2 | E2 Registro (`e2-portal-cidadao`) | Cidadão registra, consulta e complementa nos três modos; acessibilidade ≥ 95 no Lighthouse; funciona em celular |
| 3 | E3 Tramitação (`e3-painel-tramitacao`) | Uma manifestação vai da ouvidoria a Obras, é reencaminhada à companhia de energia e volta, com todo o histórico |
| 4 | E4 Prazos e E5 Avisos (`e4-prazos-recursos`, `e5-notificacoes`) | 30 casos de teste de cálculo de prazo passando; e-mail a cada etapa; recurso LAI |
| 5 | E6 Relatórios e E9 Ensaio (`e6-relatorios`, `e9-prova-conceito`) | Painel bate com a consulta de referência; relatório anual em um clique; demonstração completa em 60 minutos, ensaiada duas vezes |
| 2 a 5, em paralelo | E8 IA (`e8-ia-apoio`) | Classificação ≥ 80% de acerto no assunto; entra na demonstração se estiver pronta |

**Gatilho para começar a vender:** fim da semana 5, com a demonstração ensaiada na base fictícia “Prefeitura de Vila Esperança”.

## Como desenvolver

O passo a passo de instalação está no `COMECE-AQUI.md`, na raiz do repositório: ferramentas no Mac, GitHub, rodar localmente, Supabase e Render. Use-o no primeiro dia.

**O ciclo de cada entrega:**

1. **Especificar:** a mudança já existe em `openspec/changes/<entrega>/`. Leia e ajuste o que precisar antes de começar.
2. **Planejar:** no IBM Bob, modo **Plan**: “Leia AGENTS.md e openspec/changes/\<entrega>/. Gere design.md e tasks.md. Não escreva código.” Mande o plano para revisão do Claude.
3. **Testes primeiro:** a primeira tarefa transforma cada cenário do OpenSpec em teste que falha, citando o código do requisito.
4. **Implementar:** modo **Agent** do Bob (`/openspec-apply-change`), uma tarefa por sessão, branch por entrega, PR de até \~400 linhas.
5. **Verificar:** agente `revisor` do OpenCode (só leitura) + CI verde + revisão do Claude.
6. **Fechar:** demonstração na sexta; aprovada, `/openspec-archive-change` move os requisitos para `openspec/specs/`.

**Regras que o `AGENTS.md` impõe (e que valem para você também):**

- Isolamento entre órgãos em duas camadas (filtro na aplicação + RLS no banco), com teste em toda tabela nova.
- Regra de negócio só em `servicos.py`, nunca em tela.
- Telas só com componentes do kit visual (`/componentes`).
- Todo objeto do banco com comentário em português; 3FN.
- Nada de segredo no código, dado real de cidadão ou acesso ao banco de produção pelos agentes.

**Métricas para acompanhar a cada sexta:** entregas no prazo, rodadas de revisão por PR (máximo 2), testes de aceite passando, escopo cortado. Abaixo da meta por 2 semanas seguidas: pare e corrija o processo antes de seguir.

## Trilha de IA

A IA é o diferencial do VOX.ia e corre em paralelo às semanas 2 a 5, sem segurar o MVP. O detalhe completo está no [kit da trilha de IA](https://claude.ai/artifact/25xUY1x3sShquWXdbVMmMi) e em `docs/kit-ia-denio.md`: escopo, contrato da API, regras, cronograma e decisões.

- **7 requisitos** em `e8-ia-apoio`: classificação, mascaramento de dados pessoais, registro de aceite, resposta consolidada, sugestão de destino, resumo e transcrição.
- **Serviço sem estado** em `services/ia/`: a aplicação manda tudo em JSON e grava a sugestão; o serviço não acessa o banco.
- **Regras centrais:** a IA nunca responde ao cidadão sozinha; nenhum dado pessoal sai sem máscara; nenhum dado real em teste.
- **Ponto de decisão:** fim da semana 3. Se a classificação não bater 80% de acerto no assunto, a IA fica desligada na demonstração.

Como dono da linha, você também escolhe o provedor e o modelo, com um plano para rodar tudo no Brasil se um edital exigir.

## Decisões em aberto e riscos

**Decisões que agora são suas:**

| Decisão | Prazo sugerido | Observação |
| --- | --- | --- |
| Provedor de WhatsApp (parceiro oficial da Meta) | Já | A aprovação demora semanas; o canal entra logo depois do MVP |
| Provedor de e-mail transacional | Semana 3 | Necessário na semana 4 (avisos ao cidadão) |
| Provedor e modelo de IA | Fim da semana 2 | Com números do lote de referência |
| Preço e forma de licença | Antes da primeira proposta | Use a tabela de preços de referência do negócio |
| Pedido de atestado à Codeplan (IPEDF) | Já | Com o Carlos, que fez o SOI |
| Registro da marca VOX.ia | Antes de divulgar | INPI, classe 42 (software), e domínio voxia.com.br |

**Riscos principais:**

| Risco | Mitigação |
| --- | --- |
| Edital exige atestado que ainda não temos | Primeiro contrato por dispensa ou piloto; atestado do SOI |
| Escopo cresce e o MVP atrasa | Prazo fixo, corte da semana 5, ideia nova no backlog |
| Agente de IA inventa regra de negócio | Requisito com código e cenário; parar diante de dúvida; revisão independente |
| Vazamento de dados entre órgãos | Duas camadas de isolamento e teste em toda tabela |
| Edital exige toda a solução no Brasil | Tudo em Docker; trocar o Render por provedor com região em São Paulo sem mudar código |

## Mapa dos materiais

Tudo o que o projeto produziu está no repositório `ouvidoria-saas` ou em documentos do Claude.

| Material | Onde | Para quê |
| --- | --- | --- |
| Passo a passo de instalação | `COMECE-AQUI.md` | Primeiro dia |
| Especificação completa | `docs/SPEC.md` e o [documento da spec](https://claude.ai/artifact/RXt2WUq8LKRwUD5mtaufNE) | Contexto, arquitetura, regras, modelo de dados |
| Requisitos por entrega | `openspec/changes/` | O que construir e como testar |
| Lista de requisitos com fase | `docs/rastreabilidade.md` | Acompanhar o andamento |
| Decisões | `docs/decisoes/0001` a `0009` | Por que cada escolha foi feita |
| Regras para agentes | `AGENTS.md`, `.bob/`, `.opencode/` | Como o Bob e o OpenCode trabalham |
| Trilha de IA | `docs/kit-ia-denio.md` e o [kit de IA](https://claude.ai/artifact/25xUY1x3sShquWXdbVMmMi) | Serviço de IA |
| Checklist de prova de conceito real | `docs/aceite/poc-urbam.md` | Ensaio da semana 5 |
| Sistema anterior (SOI) | `docs/referencia/` | Regras e modelo de dados que inspiraram o VOX.ia |
| Protótipos de tela | `web/templates/prototipos/` e `/prototipos/...` | Referência visual |
| Ideias para depois | `docs/backlog.md` | Fase 2 em diante |
| Análise de editais e nichos | [Editais](https://claude.ai/artifact/XeF4dfRL1xkyUhFw1f8bgv) e [nichos](https://claude.ai/artifact/QSTHkaW4tH6SuH2V8ktndj) | Mercado e venda |

## Checklist

**Primeiro dia:**

- [ ] Receber do Carlos o `ouvidoria-saas.zip` e acesso aos documentos (spec, kit de IA, editais, nichos)
- [ ] Criar as contas no nome da IA4ALL: GitHub (organização), Supabase e Render
- [ ] Seguir o `COMECE-AQUI.md`: ferramentas, GitHub, rodar localmente e ver `/health` responder
- [ ] Ler este kit, o `AGENTS.md` e o resumo do `docs/SPEC.md`
- [ ] Abrir o contato com um parceiro oficial de WhatsApp e pedir o atestado à Codeplan com o Carlos

**Primeira semana (fecha a E0 e começa a E1):**

- [ ] Proteger a `main` no GitHub (PR e CI verde obrigatórios)
- [ ] Supabase em São Paulo e Render ligados; `/health` respondendo na nuvem
- [ ] Plano da E1 gerado no modo Plan do Bob e revisado pelo Claude
- [ ] Testes de aceite da E1 escritos e falhando (primeira tarefa)
- [ ] Combinar com o Carlos o horário da demonstração de sexta e como ele te repassa os editais do monitor
- [ ] Começar a trilha de IA: contrato da API e lote de referência (semana 2)
