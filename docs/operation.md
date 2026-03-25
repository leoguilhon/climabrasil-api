# Operacao e Observabilidade

## Visao Geral

A observabilidade da v1 foi desenhada para ser simples, local e util. O projeto nao depende de Prometheus, Grafana ou tracing distribuido para entregar visibilidade operacional basica.

## O Que Pode Ser Observado

### Runs de ingestao

Tabela principal:

- `forecast_runs`

Campos operacionais importantes:

- `status`
- `requested_days`
- `target_scope`
- `target_scope_value`
- `total_municipios_alvo`
- `total_municipios_processados`
- `total_municipios_sucesso`
- `total_municipios_falha`
- `progress_percent`
- `status_message`
- `last_heartbeat_at`
- `erro`

### Falhas estruturadas por municipio

Tabela:

- `forecast_run_failures`

Permite responder perguntas como:

- qual municipio falhou
- quantas tentativas ocorreram
- se a falha era transitoria
- se o municipio foi recuperado no reprocessamento

### Historico das runs diarias agendadas

Tabela:

- `scheduled_forecast_run_histories`

Uso:

- acompanhar apenas execucoes do scheduler
- verificar status da operacao diaria
- comparar municipios tentados vs municipios inseridos

Colunas mais importantes:

- `operation_status`
- `municipios_tentados`
- `municipios_inseridos`
- `total_registros_salvos`

### Historico das limpezas agendadas

Tabela:

- `scheduled_cleanup_histories`

Uso:

- auditar a limpeza diaria
- verificar cutoff aplicado
- confirmar se a execucao foi `completed` ou `skipped`
- comparar candidatos a remocao vs registros realmente removidos

## Logs

Eventos registrados:

- inicio da ingestao
- resolucao do escopo
- progresso incremental
- falha final por municipio
- resumo final da run
- inicializacao do scheduler
- execucao da limpeza

## Endpoints Administrativos

### `GET /api/v1/ingestoes/runs`

Retorna runs recentes com:

- status
- progresso
- total de falhas estruturadas
- falhas pendentes

### `GET /api/v1/ingestoes/runs/{run_id}`

Retorna detalhe da run com:

- metadados completos da run
- lista de falhas estruturadas por municipio

## Consultas SQL Uteis

### Ultimas runs

```sql
select id, provider, status, progress_percent, total_municipios_processados,
       total_municipios_sucesso, total_municipios_falha, started_at, finished_at
from forecast_runs
order by id desc
limit 20;
```

### Falhas abertas por run

```sql
select run_id, codigo_ibge, municipio_nome, uf, attempts, transient, last_error
from forecast_run_failures
where resolved = false
order by run_id desc, municipio_nome asc;
```

### Historico diario agendado

```sql
select forecast_run_id, operation_status, municipios_tentados, municipios_inseridos,
       total_registros_salvos, started_at, finished_at
from scheduled_forecast_run_histories
order by id desc
limit 30;
```

## Rotina Operacional Basica

1. validar healthcheck
2. consultar runs recentes
3. investigar run com `completed_errors` ou `failed`
4. abrir falhas estruturadas da run
5. decidir reexecucao manual por `uf`, `limit` ou `codigo_ibge`

## Limites da Observabilidade na v1

Nao faz parte desta versao:

- alertas automaticos
- dashboard externo
- metricas exportadas
- distributed tracing
- reconciliacao automatica de runs antigas em `running`
