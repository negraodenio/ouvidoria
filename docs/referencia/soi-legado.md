# Referência: SOI (Sistema de Ouvidoria e Informações) – GDF/Codeplan, anos 2000

Material do sistema anterior do Carlos, usado só como referência de domínio. Nada aqui é requisito até ser
aprovado e entrar no OpenSpec. **Em caso de conflito ou dúvida, vale a Lei 13.460/2017 (e a LAI), não o SOI**
(decisão do Carlos, 16/12/2026): o SOI é dos anos 1990/2000, anterior à lei e à LGPD. **Sem dado pessoal:** os originais (telas, lista de usuários, relatórios) ficam
fora do repositório.

## Ouvidoria (telas de filtro e de cadastro)
- Hierarquia em rede: governo (GDF) → órgão ou entidade (secretarias, autarquias, empresas, Central de
  Atendimento, postos Na Hora) → setor. Usuário com órgão principal e atuação em outros.
- Situações no painel do usuário: Aberto, Andamento (com atrasadas em vermelho), Pendente, Retornado, Concluído.
- Ações em lote: tramitar em grupo, concluir em grupo.
- Solicitante PF ou PJ (CPF/CNPJ), busca de solicitante existente, vários telefones por tipo, endereço do
  solicitante separado do local da ocorrência, busca por CEP.
- Atendimento: rechamada (reiteração) com referência ao protocolo anterior, criticidade, forma, origem, tipo,
  órgão → tema → assunto em cascata, descrição com contador.
- Filtros: tipo de conclusão, tipo de retorno, chancela (aprovação da resposta), área estratégica, RA,
  "CQ 1º nível" (controle de qualidade), visão, tipo admin., datas de início, conclusão e retorno.
- Regras escondidas no nome do usuário ("NÃO ALOCAR:", "OUVIDORA SUBSTITUTA:") → viram campos.

## Informações (relatórios Na Hora e SEDEST, 2012)
- Hierarquia: órgão/entidade → categoria → grupo → item → descrição. 306 itens no Na Hora, 74 na SEDEST.
- No Na Hora, categoria = posto de atendimento (Taguatinga, Ceilândia, Gama...), grupo = órgão presente no posto
  (CEB, Detran, INSS, Defensoria...), item = serviço. Ou seja, uma matriz serviço × local.
- Metadados escritos dentro do texto: FONTE, INSERIDO EM, ATUALIZADO EM, REVISADA EM, responsável e a marca
  CQ_CODEPLAN (controle de qualidade, 779 ocorrências). Rodapé "Validação / Data" para o órgão conferir.
- Problemas observados: informação temporária (calendários de pagamento) misturada com a permanente, sem
  validade; categorias duplicadas com grafias diferentes; conteúdo de 2010–2011 sem revisão; texto em caixa alta.
- Lições: metadados como campos; vigência e data de revisão obrigatórias; fluxo redação → controle de qualidade
  → validação do órgão → publicação; vocabulário controlado; serviço e local como entidades separadas.

## Manual do SOIWEB – 3. Tramitação e conclusão (Ouvidoria-Geral do DF, jul/2009)
- Sistema oficial do GDF para demandas de todos os órgãos e do 156; acesso só pela rede do governo (GDFnet).
- Portaria nº 39/2004 da Corregedoria-Geral do DF (DODF 06/08/2004) cita o SOI WEB e fixa os prazos.
- **Quando tramitar:** demanda fora das atribuições do órgão → devolver ao CQ (Controle de Qualidade, central),
  que redistribui a outro órgão; sem a opção de CQ → devolver à ouvidoria do próprio órgão. Demanda que precisa
  de mais de um setor → tramitação em sequência, cada setor dá o parecer e passa ao seguinte
  (ex.: obra sem licença com entulho → fiscalização de obras, depois limpeza pública).
- **Quando concluir:** quando o setor consegue responder tudo sem outro setor ou órgão.
- Toda tramitação exige despacho escrito.
- A conclusão preenche automaticamente a "resposta ao cidadão", que é repassada ao solicitante.
- "Informações adicionais": endereço atualizado, justificativa de atraso, dificuldade de contato.
- Impressão pergunta se inclui os dados do cidadão (padrão: proteger).
- Menu do usuário: contagem por status das demandas sob sua responsabilidade; o número em vermelho são as
  demandas **ainda não visualizadas** pelo responsável.
- Prazos (Portaria 39/2004), em dias úteis a partir do registro: até o 5º, informação preliminar; até o 15º,
  resposta definitiva; depois, cobrança ao órgão; descumprimento injustificado → procedimento apuratório da
  Corregedoria, registrado no próprio sistema.
- Tela inicial com gráficos de desempenho do atendimento por órgão.

## Manuais 1 (cadastro) e 2 (localização) do SOIWEB, jul/2009
- Cadastro: preferir nome e telefone fixo para retorno; lupa recupera solicitante já cadastrado; anônimo só por
  vontade do solicitante (impede o retorno); rechamada com o número do atendimento anterior; criticidade
  alta, média ou baixa.
- Forma = como a demanda chegou (canal); Origem = de onde veio (ex.: Sistema de Ouvidorias, 156).
- Tipo: denúncia só quando trata de ato ilícito de servidor público.
- Tema → assunto; cada órgão mantém os seus assuntos; o assunto traz um texto-padrão editável que orienta o
  relato; local e cidade da ocorrência obrigatórios no relato.
- Local da ocorrência com busca por CEP ou parte do endereço; serve para relatórios e para evitar vistorias
  duplicadas.
- Ao gravar, gera o código do atendimento, informado ao solicitante.
- Acompanhamento por código em todos os órgãos, só leitura; dados do cidadão ocultos até o usuário pedir para ver.
- Busca por nome do solicitante.
- Detalhe em blocos: solicitante, encaminhamentos, desfecho, informações complementares, resposta ao cidadão.
- Filtro padrão: última semana, dentro do perfil do usuário.
- Ícones na lista: visualizada, andamento, concluída, pendente, retornada, reiterada; criticidade em cores fixas;
  total de dias desde o registro.
- **A partir de duas reiterações, a demanda vai automaticamente para a Ouvidoria-Geral.**

O DDL "DB_SOIWEB_V3_SCRIPT_COMPLETO_1.sql" é idêntico byte a byte ao primeiro (mesmo MD5); vale um só.
