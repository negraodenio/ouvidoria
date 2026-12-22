# VOX.ia – kit da trilha de IA para o Denio

Dec 16, 2026 · @Carlos Negrao

## O VOX.ia e o seu papel

Denio, você é o dono do serviço de IA do VOX.ia e trabalha em trilha paralela ao MVP, das semanas 2 a 5. A IA entra na demonstração se estiver pronta; o MVP não espera por ela.

**VOX.ia — Plataforma Inteligente de Ouvidoria e Gestão de Manifestações** (“Toda voz importa.”) é o SaaS da IA4ALL para ouvidoria, e-SIC/LAI e canal de denúncias, vendido a prefeituras, câmaras, conselhos profissionais e estatais. O MVP tem 5 semanas e foca no que os editais cobram: registro, tramitação, prazos legais, avisos e relatórios.

- **Repositório:** `ouvidoria-saas`. A sua parte fica em `services/ia/` (FastAPI, Python 3.12), que já tem o esqueleto: `/health` e `/sugestoes` protegida por chave interna, devolvendo 501 até a E8.
- **Fonte da verdade:** `openspec/changes/e8-ia-apoio/` (os seus requisitos), `docs/SPEC.md` (contexto) e `AGENTS.md` (regras de trabalho).
- **Quem decide o quê:** Carlos decide produto; Claude é arquiteto e revisor; você decide como a IA funciona por dentro (modelo, prompts, avaliação), dentro do contrato e das regras deste kit.

## Escopo da IA no MVP

São 7 requisitos na mudança `e8-ia-apoio`, todos de apoio ao servidor: a IA sugere, uma pessoa decide. Cada um tem cenários dado / quando / então no OpenSpec, que viram os seus testes de aceite.

| Código | O que a IA faz | Meta ou regra | Prioridade |
| --- | --- | --- | --- |
| RF-IA-02 | Classifica: tipo, assunto, unidade e urgência | Acerto de assunto ≥ 80% e de unidade ≥ 75% no lote de referência; menos de 5 s | 1 |
| RNF-IA-03 | Mascara dados pessoais (CPF, telefone, e-mail, nome, endereço) antes de qualquer envio a modelo externo | Nenhum dado pessoal sai sem máscara | 1 |
| RN-IA-01 | Registra cada sugestão como aceita, editada ou rejeitada | Nada chega ao cidadão sem aceite de um servidor | 1 |
| RF-IA-07 | Sugere a resposta ao cidadão consolidando os pareceres das unidades e os modelos do órgão | O ouvidor só revisa e aprova; evita a fila de demandas paradas esperando resposta | 2 |
| RF-IA-08 | Sugere a unidade de destino quando o assunto não tem unidade padrão ou o parecer veio “fora da atribuição” | Sugestão com justificativa curta | 2 |
| RF-IA-06 | Resume relato e pareceres em até 3 linhas | Mostrado como sugestão | 3 |
| RF-IA-04 | Transcreve áudio do portal (no WhatsApp, quando o canal existir) | Texto editável; áudio original anexado | 3 |

**Fora do MVP:** respostas automáticas no WhatsApp a partir da Carta de Serviços (RF-IA-05, vai com a E7), consulta em linguagem natural (fase 3) e inteligência de políticas públicas (fase 4).

**Lote de referência:** 100 manifestações fictícias rotuladas (assunto e unidade certos), geradas por você a partir da base de demonstração “Prefeitura de Vila Esperança”. Nenhum dado real de cidadão.

## Contrato entre a aplicação web e o serviço de IA

O serviço de IA é **sem estado**: não acessa o banco. A aplicação web manda tudo o que ele precisa em JSON, recebe a sugestão e grava o registro em `ia_sugestoes` (aceita, editada ou rejeitada). Assim você troca modelo e provedor sem tocar no resto do sistema.

| Rota | Entrada | Saída |
| --- | --- | --- |
| `POST /v1/sugestoes` | Tipo (classificacao, resumo, resposta ou destino), id do órgão, manifestação e contexto | Resultado, confiança (0 a 1), justificativa, modelo, versão do prompt, latência |
| `POST /v1/transcricoes` | Áudio (ogg, mp3, m4a ou wav, até 10 MB) | Texto, duração, modelo |
| `GET /health` | — | Estado, versão e provedor configurado |

Exemplo de pedido de classificação:

```json
{
  "tipo": "classificacao",
  "orgao_id": "vila-esperanca",
  "manifestacao": {"id": "2026000123", "canal": "web", "texto": "Tem um buraco enorme na rua [ENDERECO] há duas semanas..."},
  "contexto": {
    "assuntos": [{"id": 12, "nome": "Buraco na via"}, {"id": 13, "nome": "Iluminação pública"}],
    "unidades": [{"id": 4, "nome": "Secretaria de Obras"}]
  }
}
```

Resposta:

```json
{
  "tipo": "classificacao",
  "resultado": {"tipo": "reclamacao", "assunto_id": 12, "unidade_id": 4, "urgencia": "media"},
  "confianca": 0.91,
  "justificativa": "Relato de buraco em via pública há duas semanas.",
  "modelo": "<provedor/modelo>",
  "versao_prompt": "classificacao-v1",
  "latencia_ms": 1840
}
```

**Regras do contrato:**

- Toda chamada leva o cabeçalho `X-Chave-Interna`; sem ele, 401.
- A IA só escolhe entre os ids que vieram no contexto; nunca inventa assunto ou unidade.
- Para resposta (RF-IA-07), o contexto traz os pareceres e os modelos de resposta do órgão.
- Provedor fora do ar ou acima de 5 s: o serviço devolve 503 e a tela segue sem sugestão. A IA nunca trava o atendimento.
- Provedor e modelo vêm de variáveis de ambiente (`IA_PROVEDOR`, `IA_MODELO`), já previstas em `services/ia/app/config.py`.

O contrato fica escrito em `services/ia/CONTRATO.md` e testado nos dois lados: você testa o serviço, o Bob testa a chamada no web com um serviço falso.

## Regras inegociáveis

Estas regras valem acima de qualquer meta de acerto. Se uma técnica nova bater de frente com alguma delas, a técnica fica de fora.

1. **A IA nunca responde ao cidadão sozinha** no fluxo de ouvidoria. Ela sugere; um servidor aceita, edita ou rejeita, e isso fica registrado (RN-IA-01).
2. **Nenhum dado pessoal sai sem máscara** para modelo externo: CPF, CNPJ, telefone, e-mail, nome e endereço viram marcadores como `[CPF]` e `[ENDERECO]` (RNF-IA-03). A web já não envia os dados cadastrais do solicitante; o seu serviço ainda procura dado pessoal no texto livre antes de chamar o modelo.
3. **Denúncia sigilosa** só vai à IA na versão pseudonimizada, nunca no original.
4. **Sem dado real de cidadão** em teste, prompt, exemplo ou avaliação. Só dados fictícios.
5. **Sem treinar modelo com dado de cliente** e sem provedor que use o conteúdo enviado para treinar. Isso vai escrito no contrato com o órgão.
6. **Tudo rastreável:** cada sugestão registra modelo, versão do prompt e latência, para explicar ao órgão de controle por que a IA sugeriu aquilo.
7. **Provedor trocável por variável de ambiente,** sem mudar código: hoje pode ser um provedor externo; amanhã, um modelo rodando no Brasil, se um edital exigir.
8. **Segredos só em variável de ambiente,** nunca no código nem no repositório.

## Como trabalhar

O método é o mesmo do resto do projeto: requisito com código, teste antes do código, PR pequeno e demonstração na sexta. Você pode usar as ferramentas que preferir; o IBM Bob e o OpenCode já vêm configurados no repositório e leem o `AGENTS.md` sozinhos.

1. **Leia** `AGENTS.md`, `openspec/changes/e8-ia-apoio/` e a seção “E8 – IA de apoio” do `docs/SPEC.md`.
2. **Planeje** no modo Plan do Bob (ou `/openspec-propose` no OpenCode): ele gera `design.md` e `tasks.md` dentro da mudança. Claude revisa antes de você implementar.
3. **Escreva os testes de aceite primeiro:** cada cenário do OpenSpec vira um teste em `services/ia/tests/`, citando o código do requisito (ex.: `test_rnf_ia_03_mascara_cpf`).
4. **Implemente** uma tarefa por sessão (`/openspec-apply-change`), em branch própria (`e8/<tarefa>`), com PR de até \~400 linhas.
5. **Avalie** com o lote de referência: um script em `services/ia/avaliacao/` mede acerto de assunto, de unidade e latência, e o resultado vai no PR.
6. **Revisão:** o agente `revisor` do OpenCode (somente leitura) confere requisito por requisito; depois Claude revisa e Carlos aprova.
7. **Sexta:** demonstração curta do que ficou pronto, com os números da avaliação.

**Comandos do serviço:**

```bash
cd services/ia
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8001
ruff check . && ruff format --check . && pytest -q
```

**Limites:** peça aprovação antes de mudar o contrato da API, adicionar dependência nova ou escolher o provedor de produção. Nunca faça merge do próprio PR.

## Cronograma das semanas 2 a 5

A semana 1 é a fundação da aplicação web; a sua trilha começa na semana 2 e corre em paralelo. O ponto de decisão é o fim da semana 3: se a classificação não bater as metas, a IA fica desligada na demonstração e o MVP segue sem ela.

| Semana | Entrega da IA | Pronto quando |
| --- | --- | --- |
| 2 | Contrato da API, mascaramento (RNF-IA-03), lote de referência com 100 casos, proposta de provedor e modelo | `CONTRATO.md` aprovado; testes de máscara passando; lote rotulado no repositório |
| 3 | Classificação (RF-IA-02) e registro das sugestões (RN-IA-01, junto com o Bob no web) | Assunto ≥ 80%, unidade ≥ 75%, menos de 5 s no lote. **Ponto de decisão** |
| 4 | Resposta consolidada (RF-IA-07) e sugestão de destino (RF-IA-08) | Ouvidor aprova a resposta sugerida com pouca ou nenhuma edição em pelo menos 7 de 10 casos de teste |
| 5 | Resumo (RF-IA-06), transcrição de áudio (RF-IA-04) e ensaio da demonstração | Tudo ligado na base de Vila Esperança; roteiro ensaiado com o Carlos |

Se uma semana atrasar, o que corta primeiro é o que está na semana 5 (resumo e áudio), nunca o mascaramento nem o registro.

## Decisões que são suas

Você propõe, com números, até o fim da semana 2; Carlos aprova. Cada decisão vira um registro em `docs/decisoes/`.

| Decisão | O que considerar |
| --- | --- |
| Provedor e modelo de produção | Acerto no lote de referência, latência, custo por mil manifestações, política de não treinar com os dados enviados e região dos servidores |
| Plano para “tudo no Brasil” | Um terço dos editais pede dados no Brasil. Qual modelo roda em nuvem brasileira ou em servidor próprio, e quanto perde em qualidade |
| Técnica de mascaramento | Regras (expressões regulares para CPF, CNPJ, telefone, e-mail, CEP) mais um detector de nomes e endereços; meta de nenhum CPF ou telefone vazado no lote |
| Transcrição de áudio | Qualidade em português com sotaque e ruído, custo por minuto e se pode rodar localmente |
| Busca nos modelos de resposta | No MVP o contexto vem na chamada; se os modelos crescerem, busca semântica com pgvector no Postgres |
| Hospedagem do serviço | Mesmo provedor da aplicação (Render, em Docker) ou outro, sem mudar o contrato |

## Depois do MVP

O que vem a seguir é onde a IA vira o maior diferencial do VOX.ia. Nada disto entra agora, mas vale desenhar o serviço já pensando nisto.

| Quando | O que a IA fará | Base |
| --- | --- | --- |
| Pós-MVP (semanas 6 a 8) | WhatsApp: perguntar o que falta no relato, transcrever áudio e responder dúvidas pela Carta de Serviços, com transbordo para humano (RF-IA-05) | Canal da E7 |
| Pós-MVP | Sugerir vínculos entre manifestações (mesmo fato, mesmo local) | Grafo da E10 |
| Fase 2 | Responder pelo módulo de Informações (serviços, locais e horários do órgão) | Busca semântica |
| Fase 3 | Consulta em linguagem natural: o gestor pergunta em português e recebe tabela ou gráfico, com o SQL visível | Comentários do banco como dicionário; só leitura no schema `analitico` |
| Fase 4 | Inteligência para políticas públicas: sugerir o que criar, ajustar ou encerrar, com evidência e grau de confiança | Camada analítica + dados abertos (IBGE, orçamento) |

Na fase 3, o banco terá todos os objetos comentados em português e uma camada analítica sem dado pessoal; é a base pensada para o seu texto-para-SQL.

## Checklist do primeiro dia

- [ ] Receber acesso ao repositório `ouvidoria-saas` no GitHub (o Carlos cria e convida)
- [ ] Ler `AGENTS.md`, `openspec/changes/e8-ia-apoio/` e a seção E8 do `docs/SPEC.md`
- [ ] Rodar o serviço localmente e ver `/health` responder
- [ ] Copiar `.env.example` para `.env` e preencher `IA_CHAVE_INTERNA`, `IA_PROVEDOR` e `IA_MODELO` (nunca commitar o `.env`)
- [ ] Escrever `services/ia/CONTRATO.md` com as rotas deste kit e abrir o primeiro PR
- [ ] Montar o lote de referência com 100 manifestações fictícias rotuladas
- [ ] Rodar o modo Plan do Bob na mudança `e8-ia-apoio` e mandar o `design.md` para revisão
- [ ] Trazer até o fim da semana 2 a proposta de provedor e modelo, com números
