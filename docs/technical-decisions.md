# Decisoes Tecnicas

## 1. Persistencia propria em vez de proxy direto ao provider

### Decisao

Persistir previsoes no banco e atender consultas publicas a partir dessa base local.

### Motivo

- contratos publicos mais previsiveis
- menor dependencia de disponibilidade externa
- possibilidade de historico operacional
- melhor base para frontend e portfolio

## 2. Abstracao de provider

### Decisao

Usar `WeatherProvider` e `ProviderForecastRecord` como fronteira entre dominio e integracao externa.

### Motivo

- facilita troca de provider
- melhora testabilidade
- reduz acoplamento do service ao Open-Meteo

## 3. Scheduler embutido

### Decisao

Executar o APScheduler dentro da propria API.

### Motivo

- reduz complexidade de deploy na v1
- deixa a demonstracao mais simples
- suficiente para uso local e portfolio

### Trade-off

Em ambiente mais robusto, jobs costumam migrar para um processo worker dedicado.

## 4. Retry por municipio e reprocessamento de run

### Decisao

Aplicar retry local por municipio e depois uma segunda passagem para municipios falhos.

### Motivo

- reduz impacto de falhas transitorias
- melhora taxa de sucesso sem elevar muito o custo operacional

## 5. Observabilidade no banco

### Decisao

Registrar status, progresso e falhas em tabelas proprias do dominio.

### Motivo

- visibilidade operacional sem depender de stack externa
- suporte a consultas administrativas
- facil demonstracao em entrevistas

## 6. Suite de testes rapida e determinista

### Decisao

Usar SQLite isolado para testes leves e provider fake/mock para ingestao.

### Motivo

- evita dependencia de chamadas reais ao Open-Meteo
- mantem feedback rapido
- protege refatoracoes
