# Arquitetura da ClimaBrasil API

## Objetivo Arquitetural

A ClimaBrasil API foi desenhada para separar consulta publica, ingestao de dados e operacao interna. O projeto nao expoe o provider externo como dependencia direta dos consumidores da API.

## Visao em Camadas

```text
HTTP Client
  -> FastAPI Routes
  -> Services
  -> Repositories
  -> PostgreSQL

Scheduler / Admin Endpoint
  -> IngestionService
  -> WeatherProvider
  -> Repositories
  -> PostgreSQL
```

## Camadas

### `app/api`

Define rotas, dependencias, autenticacao basica e contratos HTTP.

Arquivos relevantes:

- `app/api/router.py`
- `app/api/dependencies.py`
- `app/api/routes/health.py`
- `app/api/routes/municipios.py`
- `app/api/routes/previsoes.py`
- `app/api/routes/ingestoes.py`

### `app/services`

Concentra regras de negocio e orquestracao.

Services atuais:

- `MunicipioService`
- `ForecastService`
- `IngestionService`

### `app/repositories`

Centraliza acesso ao banco:

- `MunicipioRepository`
- `ForecastRepository`
- `ForecastRunRepository`
- `ForecastRunFailureRepository`
- `ScheduledForecastRunHistoryRepository`

### `app/models`

Define a modelagem relacional usada pelo SQLAlchemy.

### `app/services/providers`

Cria uma fronteira explicita entre o dominio e a API do provider externo.

Contrato atual:

- interface `WeatherProvider`
- DTO `ProviderForecastRecord`
- implementacao `OpenMeteoProvider`

### `app/jobs`

Responsavel por operacao automatizada:

- scheduler APScheduler
- ingestao diaria
- limpeza diaria de previsoes expiradas

## Por Que Persistir em Banco Proprio

Persistir dados climaticos localmente permite:

- reduzir latencia das consultas publicas
- evitar acoplamento direto ao provider
- manter historico interno de execucoes
- auditar falhas operacionais
- controlar contratos de resposta da API

## Fronteiras de Responsabilidade

### Rotas nao fazem regra de negocio

As rotas delegam o trabalho para services e ficam focadas em HTTP.

### Services nao conhecem detalhes de rede

O service de ingestao depende de uma abstracao de provider e nao do Open-Meteo diretamente.

### Repositories nao decidem comportamento de negocio

Repositories fazem consulta e persistencia. Regras de validacao e escolha de fluxo ficam nos services.

## Decisoes Estruturais Importantes

### API publica desacoplada da ingestao

Consultas publicas usam apenas dados persistidos. Isso torna a API mais previsivel para consumo.

### Observabilidade na propria modelagem

Runs, falhas por municipio e historico auxiliar das runs agendadas ficam no banco principal. Isso e suficiente para uma v1 sem introduzir stack externa.

### Scheduler embutido na API

O scheduler roda no processo da aplicacao para manter a v1 simples. Em ambientes mais robustos, esse papel pode migrar para um worker dedicado.
