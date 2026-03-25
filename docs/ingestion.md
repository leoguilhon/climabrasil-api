# Fluxo de Ingestao

## Objetivo

A ingestao existe para carregar previsoes do provider externo, normalizar os dados e persisti-los no banco da aplicacao.

## Entradas Possiveis

A ingestao pode ser disparada por:

- scheduler diario
- endpoint administrativo `POST /api/v1/ingestoes/executar`
- script local `python -m app.jobs.run_ingestion_once`

## Escopos de Ingestao

O `IngestionService` resolve o escopo da execucao com base nos parametros:

- `codigo_ibge`: um municipio especifico
- `uf`: municipios ativos de uma UF
- `limit`: lote limitado de municipios ativos
- sem filtro: todos os municipios ativos

Metadados persistidos na run:

- `requested_days`
- `target_scope`
- `target_scope_value`
- `total_municipios_alvo`

Janela usada hoje:

- a ingestao trabalha com ate 16 dias no provider
- a API publica expoe no maximo 14 dias
- esse buffer reduz o risco de a ponta publica perder cobertura quando o provider devolve um dia anterior na virada da madrugada

## Passo a Passo

```text
1. cria forecast_run com status running
2. resolve municipios alvo
3. atualiza progresso inicial da run
4. processa cada municipio
5. salva previsoes com upsert
6. registra falhas estruturadas quando necessario
7. reprocessa municipios que falharam na primeira passagem
8. finaliza a run com status e resumo
```

## Retry e Reprocessamento

### Retry dentro da tentativa do municipio

Cada municipio pode ter retry de acordo com:

- `INGESTION_RETRY_ATTEMPTS`
- `INGESTION_RETRY_BACKOFF_SECONDS`

### Reprocessamento da run

Depois da primeira passagem, municipios falhos entram em uma segunda passagem dentro da mesma run.

Isso melhora a confiabilidade sem transformar a operacao em um fluxo pesado.

## Classificacao de Falhas

O provider converte falhas externas em `ProviderError`.

Falhas transitorias:

- timeout
- connect error
- HTTP `429`
- HTTP `5xx`

Falhas nao transitorias:

- payload invalido
- erros de normalizacao
- respostas fora do contrato esperado

## Status Finais da Run

- `completed`: todos os municipios alvo foram atualizados
- `completed_errors`: a run terminou, mas ficaram falhas remanescentes
- `failed`: houve falha fatal ou nenhum municipio foi atualizado com sucesso

## Tabelas Envolvidas

### `forecast_runs`

Historico principal da run.

### `forecast_run_failures`

Falhas por municipio, com informacoes de tentativas, erro e resolucao.

### `scheduled_forecast_run_histories`

Historico auxiliar exclusivo das execucoes disparadas pelo scheduler diario.

## Provider Atual

O provider atual e `OpenMeteoProvider`.

De acordo com a documentacao oficial atual do Open-Meteo, o parametro `forecast_days` suporta ate 16 dias de previsao diaria.

Dados diarios solicitados:

- `temperature_2m_max`
- `temperature_2m_min`
- `precipitation_sum`
- `precipitation_probability_max`
- `wind_speed_10m_max`
- `weather_code`

## Script de Execucao Unica

Comando:

```bash
python -m app.jobs.run_ingestion_once --days 7 --uf RJ
```

Opcoes relevantes:

- `--days`
- `--limit`
- `--uf`
- `--codigo-ibge`
