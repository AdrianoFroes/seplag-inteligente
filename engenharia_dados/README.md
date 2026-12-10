# Engenharia de dados

Arquitetura Medallion sobre o PostgreSQL (schemas criados em `banco/schemas/001_schemas.sql`):

- `bronze/` — cargas brutas a partir do schema `operacional` (pipelines Apache Hop em `apache_hop/`)
- `silver/` — dados tratados: normalização, duplicidades, campos ausentes (inválidos → `quarentena`)
- `gold/` — indicadores prontos para o dashboard (Plotly/Superset) e para o relatório gerencial
- `qualidade/` — regras e resultados de verificação
- `governanca/` — catalogação e linhagem (OpenMetadata)

A fazer.
