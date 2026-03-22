# Roadmap

## Estado Atual

A v1 atual entrega:

- API publica funcional
- persistencia local
- ingestao manual e agendada
- confiabilidade com retry e reprocessamento
- observabilidade operacional basica
- testes automatizados

## Proximos Passos Naturais

### Curto Prazo

- endpoint administrativo dedicado para historico das runs diarias agendadas
- filtros por status e periodo nas consultas administrativas
- comando de reconciliacao para runs antigas em `running`
- exemplos adicionais de resposta no Swagger

### Medio Prazo

- multiplos providers climaticos
- fallback entre providers
- cache de consultas mais quentes
- consolidacao de snapshots por coleta

### Longo Prazo

- metricas exportaveis
- alertas operacionais
- tracing distribuido
- autenticacao administrativa mais completa
- deploy com worker separado para jobs

## Itens Fora de Escopo da v1

- Prometheus / Grafana
- multi-tenant
- rate limiting por consumidor
- sistema complexo de permissao administrativa
