# ClimaBrasil API

API de previsao do tempo para municipios brasileiros com persistencia propria, ingestao agendada, historico operacional e foco em consumo publico previsivel.

## Sumario

- [Visao Geral](#visao-geral)
- [Problema Que o Projeto Resolve](#problema-que-o-projeto-resolve)
- [Posicionamento Tecnico](#posicionamento-tecnico)
- [Principais Capacidades](#principais-capacidades)
- [Stack](#stack)
- [Estrutura do Projeto](#estrutura-do-projeto)
- [Arquitetura em Camadas](#arquitetura-em-camadas)
- [Fluxos Principais](#fluxos-principais)
- [Modelo de Dados](#modelo-de-dados)
- [Configuracao](#configuracao)
- [Como Rodar Localmente](#como-rodar-localmente)
- [Como Rodar com Docker](#como-rodar-com-docker)
- [Migrations e Seeds](#migrations-e-seeds)
- [Testes](#testes)
- [Endpoints](#endpoints)
- [Exemplos de Uso](#exemplos-de-uso)
- [Observabilidade e Operacao](#observabilidade-e-operacao)
- [Troubleshooting](#troubleshooting)
- [Documentacao Complementar](#documentacao-complementar)
- [Roadmap](#roadmap)

## Visao Geral

ClimaBrasil API foi pensada como uma API backend pronta para portfolio e demonstracao tecnica. O projeto nao consulta um provider climatico a cada request publica. Em vez disso, ele:

1. carrega municipios brasileiros para um banco proprio
2. executa ingestoes periodicas contra um provider externo
3. persiste previsoes normalizadas em PostgreSQL
4. expoe uma API publica rapida, estavel e desacoplada do provider

Esse desenho melhora previsibilidade para frontend, reduz dependencia direta de rede externa no momento da consulta e cria uma base realista para evolucao futura.

Janela de previsao adotada hoje:

- a ingestao busca ate 16 dias no provider como folga operacional
- a API publica expoe no maximo 14 dias a partir da data local atual
- se a ingestao trouxer um dia anterior por diferenca de virada de data do provider, esse dado nao entra na janela publica

## Problema Que o Projeto Resolve

Consumir previsao do tempo diretamente de um provider externo em cada request da aplicacao costuma trazer problemas:

- latencia variavel
- risco de rate limit
- dependencia direta da disponibilidade do provider
- ausencia de historico operacional interno
- dificuldade de auditar falhas de ingestao
- contratos publicos pouco controlados

A ClimaBrasil API resolve isso com persistencia local, jobs de ingestao, modelagem propria e endpoints publicos desenhados para consumo de apps, dashboards e integracoes.

## Posicionamento Tecnico

O projeto foi estruturado para demonstrar:

- arquitetura em camadas com separacao clara entre API, services, repositories e providers
- uso de FastAPI com contratos tipados e OpenAPI
- persistencia relacional com SQLAlchemy e Alembic
- ingestao confiavel com retry, reprocessamento e rastreabilidade
- observabilidade operacional proporcional a uma v1
- testes automatizados rapidos e deterministas

## Principais Capacidades

- API publica para consulta de municipios e previsoes
- ingestao manual protegida por `X-API-Key`
- scheduler diario opcional com APScheduler
- historico de runs de ingestao
- falhas estruturadas por municipio
- observabilidade basica de progresso e status das runs
- historico auxiliar exclusivo das runs diarias agendadas
- seeds locais e carga completa de municipios via IBGE
- suite de testes cobrindo contratos publicos, services, scheduler e ingestao mockada

## Stack

- Python 3.13
- FastAPI
- SQLAlchemy 2
- Alembic
- PostgreSQL
- APScheduler
- Pydantic / pydantic-settings
- HTTPX
- Pytest
- Docker / Docker Compose

## Estrutura do Projeto

```text
climabrasil-api/
  app/
    api/
      routes/
      dependencies.py
      router.py
    core/
      config.py
      exceptions.py
      logging.py
    db/
      session.py
    jobs/
      scheduler.py
      ingestion_job.py
      cleanup_job.py
      run_ingestion_once.py
    models/
    repositories/
    schemas/
    seeds/
    services/
      providers/
    main.py
  alembic/
    versions/
  docs/
  tests/
  .env.example
  alembic.ini
  docker-compose.yml
  Dockerfile
  README.md
  requirements.txt
  v1_0.md
```

## Arquitetura em Camadas

### API

Responsavel por:

- definir rotas HTTP
- validar parametros de entrada
- aplicar autenticacao basica de endpoints administrativos
- serializar respostas com schemas Pydantic

### Services

Responsavel por:

- coordenar regras de negocio
- validar regras de dominio
- compor repositories
- executar fluxos de ingestao

### Repositories

Responsavel por:

- encapsular queries SQLAlchemy
- isolar acesso ao banco
- manter a camada de service livre de detalhes de persistencia

### Providers

Responsavel por:

- integrar com fontes externas de previsao
- transformar payload externo em `ProviderForecastRecord`
- encapsular falhas de rede e normalizacao

### Jobs

Responsavel por:

- disparar ingestao diaria
- disparar limpeza de previsoes expiradas
- registrar contexto operacional do scheduler

## Fluxos Principais

### Fluxo de Ingestao

```text
Scheduler ou endpoint admin
  -> IngestionService
  -> resolve municipios alvo
  -> consulta provider por municipio
  -> faz upsert de previsoes
  -> registra falhas estruturadas quando necessario
  -> atualiza status e progresso da run
  -> finaliza a run com resumo operacional
```

Comportamentos importantes:

- retry por municipio com backoff linear
- reprocessamento automatico dos municipios que falharem na primeira passagem
- persistencia de `forecast_runs` e `forecast_run_failures`
- historico auxiliar de execucoes diarias em `scheduled_forecast_run_histories`

### Fluxo de Consulta Publica

```text
Cliente HTTP
  -> endpoint publico
  -> service de leitura
  -> repository
  -> banco proprio
  -> resposta JSON padronizada
```

A API publica nao depende de chamadas em tempo real ao Open-Meteo. Ela consulta os dados persistidos localmente.

Regra de disponibilidade publica:

- a consulta publica sempre considera a data local configurada em `INGESTION_TIMEZONE`
- o limite exposto ao cliente continua sendo de 14 dias
- a ingestao pode persistir um buffer maior para evitar perda de cobertura na ponta da janela

## Modelo de Dados

### `municipios`

Base de municipios ativos na plataforma.

Campos principais:

- `codigo_ibge`
- `nome`
- `uf`
- `latitude`
- `longitude`
- `ativo`

### `daily_forecasts`

Tabela de previsoes persistidas.

Campos principais:

- `municipio_id`
- `run_id`
- `forecast_date`
- `temp_min`
- `temp_max`
- `precipitation_sum_mm`
- `precipitation_probability_max`
- `wind_speed_max`
- `weather_code`
- `source_provider`
- `collected_at`

Restricao importante:

- unicidade por `municipio_id + forecast_date + source_provider`

### `forecast_runs`

Historico principal das execucoes de ingestao.

Campos relevantes:

- `provider`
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
- `total_registros_salvos`
- `erro`

### `forecast_run_failures`

Falhas estruturadas por municipio dentro de uma run.

Campos relevantes:

- `run_id`
- `municipio_id`
- `codigo_ibge`
- `municipio_nome`
- `uf`
- `attempts`
- `retry_passes`
- `transient`
- `resolved`
- `last_error`
- `first_failed_at`
- `last_failed_at`
- `resolved_at`

### `scheduled_forecast_run_histories`

Tabela auxiliar para historico apenas das execucoes diarias agendadas.

Campos relevantes:

- `forecast_run_id`
- `operation_status`
- `municipios_tentados`
- `municipios_inseridos`
- `total_registros_salvos`
- `started_at`
- `finished_at`

### `scheduled_cleanup_histories`

Tabela auxiliar para historico das limpezas agendadas.

Campos relevantes:

- `operation_status`
- `retention_days`
- `cutoff_date`
- `registros_candidatos`
- `registros_removidos`
- `skipped`
- `started_at`
- `finished_at`

## Providers Climaticos e Abstracao

O projeto usa uma abstracao simples e objetiva:

- interface: `WeatherProvider`
- contrato de saida: `ProviderForecastRecord`
- implementacao atual: `OpenMeteoProvider`

Essa escolha permite trocar o provider sem quebrar services, repositories ou contratos publicos.

O `OpenMeteoProvider` hoje:

- chama `GET /forecast` do Open-Meteo
- solicita agregados diarios
- normaliza o payload para o formato interno
- converte falhas HTTP e timeout para `ProviderError`

## Configuracao

As configuracoes sao carregadas por `pydantic-settings` a partir de `.env`.

Variaveis mais importantes:

```env
APP_NAME=ClimaBrasil API
APP_VERSION=1.0.0
APP_ENV=development
DEBUG=true
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/climabrasil
OPEN_METEO_BASE_URL=https://api.open-meteo.com/v1
INGESTION_ENABLED=true
INGESTION_HOUR=2
INGESTION_MINUTE=0
INGESTION_TIMEZONE=America/Sao_Paulo
FORECAST_CLEANUP_ENABLED=true
FORECAST_CLEANUP_HOUR=12
FORECAST_CLEANUP_MINUTE=0
FORECAST_RETENTION_DAYS=0
INGESTION_DAYS_DEFAULT=16
INGESTION_DAYS_MAX=16
PUBLIC_FORECAST_DAYS_MAX=14
INGESTION_RETRY_ATTEMPTS=3
INGESTION_RETRY_BACKOFF_SECONDS=1.0
REQUEST_TIMEOUT_SECONDS=20
REQUEST_CONNECT_TIMEOUT_SECONDS=5
REQUEST_READ_TIMEOUT_SECONDS=20
INTERNAL_API_KEY=troque-por-uma-chave-interna-segura
```

## Como Rodar Localmente

### Requisitos

- Python 3.13
- PostgreSQL
- ambiente com `pip`

### Passo a passo

```bash
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python -m app.seeds.seed_municipios
uvicorn app.main:app --reload
```

Swagger:

- `http://localhost:8001/docs`

OpenAPI JSON:

- `http://localhost:8001/openapi.json`

## Como Rodar com Docker

No `.env`, ajuste o `DATABASE_URL` para o host do container PostgreSQL:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@postgres:5432/climabrasil
```

Suba os containers:

```bash
docker-compose up --build
```

Rode migrations e seed:

```bash
docker-compose exec app alembic upgrade head
docker-compose exec app python -m app.seeds.seed_municipios
```

## Migrations e Seeds

### Aplicar migrations

```bash
alembic upgrade head
```

### Ver revision atual

```bash
alembic current
```

### Criar nova migration

```bash
alembic revision --autogenerate -m "descricao_da_mudanca"
```

### Seed inicial de exemplo

```bash
python -m app.seeds.seed_municipios
```

Esse seed usa `app/seeds/data_municipios_exemplo.json` para bootstrap rapido.

### Carga completa de municipios

```bash
python -m app.seeds.load_all_municipios_ibge
```

Esse script consulta:

- API de Localidades do IBGE
- API de Malhas do IBGE

Ele calcula latitude e longitude a partir da geometria municipal e possui fallback explicito para um caso conhecido de indisponibilidade da malha.

## Testes

Rodar a suite completa:

```bash
pytest -q
```

Rodar um arquivo especifico:

```bash
pytest tests/test_api_public_endpoints.py -q
```

Escopo coberto hoje:

- contratos da API publica
- validacoes e services principais
- autenticacao basica de endpoints administrativos
- scheduler
- ingestao com provider fake/mock
- observabilidade operacional

## Endpoints

### Endpoints Publicos

| Metodo | Rota | Descricao |
| --- | --- | --- |
| `GET` | `/api/v1/health` | Saude da API |
| `GET` | `/api/v1/municipios` | Lista municipios ativos com paginacao |
| `GET` | `/api/v1/municipios/{codigo_ibge}` | Detalhe de municipio por codigo IBGE |
| `GET` | `/api/v1/municipios/buscar` | Busca municipios por nome |
| `GET` | `/api/v1/previsoes/{codigo_ibge}` | Lista previsoes por municipio |
| `GET` | `/api/v1/previsoes/{codigo_ibge}/latest` | Ultima coleta consolidada do municipio |
| `GET` | `/api/v1/previsoes/cidade` | Busca previsoes agrupadas por nome de cidade |
| `GET` | `/api/v1/previsoes/uf/{uf}` | Lista previsoes por UF com paginacao |

### Endpoints Administrativos

Todos exigem `X-API-Key`.

| Metodo | Rota | Descricao |
| --- | --- | --- |
| `POST` | `/api/v1/ingestoes/executar` | Dispara ingestao manual |
| `GET` | `/api/v1/ingestoes/runs` | Lista runs recentes |
| `GET` | `/api/v1/ingestoes/runs/{run_id}` | Detalha uma run especifica |

## Exemplos de Uso

### 1. Healthcheck

Request:

```bash
curl http://localhost:8001/api/v1/health
```

Response:

```json
{
  "status": "ok",
  "service": "ClimaBrasil API",
  "version": "1.0.0",
  "environment": "development"
}
```

### 2. Listar municipios

Request:

```bash
curl "http://localhost:8001/api/v1/municipios?page=1&page_size=2"
```

Response esperada:

```json
{
  "items": [
    {
      "id": 1,
      "codigo_ibge": "3304557",
      "nome": "Rio de Janeiro",
      "uf": "RJ",
      "latitude": -22.9068,
      "longitude": -43.1729,
      "ativo": true,
      "created_at": "2026-03-22T12:00:00Z",
      "updated_at": "2026-03-22T12:00:00Z"
    }
  ],
  "total": 1,
  "page": 1,
  "page_size": 2,
  "count": 1,
  "total_pages": 1,
  "has_next": false,
  "has_previous": false
}
```

### 3. Buscar previsao por municipio

Observacao:

- a ingestao interna usa ate 16 dias como buffer operacional
- o maximo publico continua sendo 14 dias a partir da data local atual
- exemplo: em `24/03/2026`, `dias=14` retorna previsoes de `24/03/2026` ate `06/04/2026`

Request:

```bash
curl "http://localhost:8001/api/v1/previsoes/3304557?dias=7"
```

Response resumida:

```json
[
  {
    "id": 101,
    "municipio_id": 1,
    "run_id": 25,
    "forecast_date": "2026-03-23",
    "temp_min": 23.0,
    "temp_max": 29.0,
    "precipitation_sum_mm": 3.5,
    "precipitation_probability_max": 65,
    "wind_speed_max": 18.0,
    "weather_code": 61,
    "source_provider": "open-meteo",
    "collected_at": "2026-03-22T03:00:00Z",
    "municipio": {
      "codigo_ibge": "3304557",
      "nome": "Rio de Janeiro",
      "uf": "RJ"
    },
    "weather_code_legend": {
      "code": 61,
      "descricao": "Chuva fraca"
    }
  }
]
```

### 4. Ultima coleta consolidada

Request:

```bash
curl "http://localhost:8001/api/v1/previsoes/3304557/latest?dias=7"
```

Response resumida:

```json
{
  "municipio": {
    "codigo_ibge": "3304557",
    "nome": "Rio de Janeiro",
    "uf": "RJ"
  },
  "collected_at": "2026-03-22T03:00:00Z",
  "source_provider": "open-meteo",
  "total_registros": 7,
  "dias_solicitados": 7,
  "disponivel": true,
  "forecasts": []
}
```

### 5. Executar ingestao manual

Request:

```bash
curl -X POST "http://localhost:8001/api/v1/ingestoes/executar?dias=7&uf=RJ" \
  -H "X-API-Key: troque-por-uma-chave-interna-segura"
```

Response resumida:

```json
{
  "run": {
    "id": 42,
    "provider": "open-meteo",
    "status": "completed",
    "requested_days": 7,
    "target_scope": "uf",
    "target_scope_value": "RJ",
    "total_municipios_alvo": 92,
    "total_municipios_processados": 92,
    "total_municipios_sucesso": 92,
    "total_municipios_falha": 0,
    "progress_percent": 100.0,
    "status_message": "Run finalizada em 2026-03-22T03:10:00+00:00 com status=completed, municipios_sucesso=92, municipios_falha=0, registros_salvos=644.",
    "last_heartbeat_at": "2026-03-22T03:10:00Z",
    "total_registros_salvos": 644,
    "erro": null
  },
  "municipios_processados": 92,
  "municipios_sucesso": 92,
  "municipios_falha": 0,
  "registros_salvos": 644
}
```

### 6. Consultar runs recentes

Request:

```bash
curl "http://localhost:8001/api/v1/ingestoes/runs?limit=10" \
  -H "X-API-Key: troque-por-uma-chave-interna-segura"
```

### 7. Consultar detalhe de uma run

Request:

```bash
curl "http://localhost:8001/api/v1/ingestoes/runs/42" \
  -H "X-API-Key: troque-por-uma-chave-interna-segura"
```

## Observabilidade e Operacao

Observabilidade implementada na v1:

- logs de inicio, progresso, falha e resumo final da ingestao
- heartbeat operacional da run
- progresso percentual
- contadores de municipios alvo, processados, sucesso e falha
- historico de falhas estruturadas por municipio
- consulta administrativa de runs recentes e detalhe da run
- historico auxiliar das execucoes diarias agendadas
- historico das limpezas agendadas

Status finais da run:

- `completed`
- `completed_errors`
- `failed`

Separacao entre uso publico e administrativo:

- rotas publicas sao voltadas para consumo externo
- rotas administrativas servem operacao interna e observabilidade
- o banco proprio e parte central dessa estrategia porque desacopla consulta publica do provider externo

## Troubleshooting

### A API sobe mas o scheduler nao inicia

Verifique:

- `INGESTION_ENABLED`
- `FORECAST_CLEANUP_ENABLED`
- `INGESTION_TIMEZONE`

Se ambos estiverem `false`, a API sobe normalmente sem scheduler.

### A ingestao manual retorna `401` ou `403`

Verifique:

- se o header `X-API-Key` foi enviado
- se o valor enviado coincide com `INTERNAL_API_KEY`

### `alembic upgrade head` falha

Verifique:

- se o PostgreSQL esta ativo
- se o `DATABASE_URL` esta apontando para o host correto
- se o banco existe

### Endpoints publicos retornam vazio

Causas comuns:

- seed inicial nao executado
- ingestao ainda nao rodada
- previsoes expiradas removidas pela limpeza

### A carga completa do IBGE falhou

Causas comuns:

- indisponibilidade temporaria das APIs do IBGE
- timeout de rede
- resposta de geometria inconsistente

Nesse caso, rode novamente o script de carga completa.

## Documentacao Complementar

- [Arquitetura](docs/architecture.md)
- [Fluxo de Ingestao](docs/ingestion.md)
- [Operacao e Observabilidade](docs/operation.md)
- [Decisoes Tecnicas](docs/technical-decisions.md)
- [Roadmap](docs/roadmap.md)
- [Escopo v1.0](v1_0.md)

## Roadmap

Itens naturais para evolucao futura:

- multiplos providers climaticos
- filtros mais ricos para historico administrativo
- endpoint dedicado para historico das runs diarias agendadas
- metricas exportaveis para stack externa
- alertas operacionais
- cache e agregacoes de consulta
- autenticacao administrativa mais completa

## Licenca e Uso

Projeto voltado para estudo, portfolio e demonstracao tecnica.
