# 0008 – Endereço em 3FN com coordenadas; textos sem tabela 1 para 1 por tamanho

**Data:** 2026-12-16 · **Status:** aceita

## Contexto
O Carlos sempre modelou endereço normalizado (base dos Correios) e separava textos em tabelas 1 para 1 por causa
do limite de linha do SQL Server. Agora o endereço vem de API de CEP (JSON) e o banco é Postgres.

## Decisão
- **Endereço em 3FN:** `ufs` → `municipios` (chave = código IBGE) → `bairros` → `enderecos` (CEP texto de 8
  dígitos, logradouro, lat, lng), sem UF ou município repetidos. Usado pelo solicitante e pelo local da ocorrência.
  Gravação por busca-ou-cria a partir da API (ViaCEP ou BrasilAPI; API oficial dos Correios se um cliente exigir).
  O JSON da API não é guardado. `regioes` do órgão com contorno; a manifestação recebe a região pelo ponto.
  Requisito RNF-DAD-04.
- **CPF, CNPJ, telefone e CEP como texto,** com máscara só na tela.
- **Textos longos na própria tabela** (Postgres guarda texto grande à parte, sem limite de linha). Tabela 1 para 1
  só para subtipo (denúncia) ou para dado com acesso mais restrito (versão pseudonimizada).
- **Eventos são 1 para N:** respostas (intermediária e conclusiva), pareceres e trâmites, uma linha por evento.

## Consequências
- BI por município, bairro e região com JOIN simples; na camada analítica, dimensão de local achatada.
- Detecção de duplicadas por proximidade fica possível pelas coordenadas.
