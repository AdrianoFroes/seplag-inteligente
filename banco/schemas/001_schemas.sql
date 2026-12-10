-- Executado automaticamente na primeira subida do container PostgreSQL.
-- Separa registros operacionais, conhecimento (RAG), camadas analíticas e auditoria (RF04).

CREATE EXTENSION IF NOT EXISTS vector;

CREATE SCHEMA IF NOT EXISTS operacional;   -- usuários, solicitações, documentos, decisões
CREATE SCHEMA IF NOT EXISTS conhecimento;  -- acervo, chunks e embeddings
CREATE SCHEMA IF NOT EXISTS auditoria;     -- histórico de operações (RF12)
CREATE SCHEMA IF NOT EXISTS bronze;        -- dados brutos para análise
CREATE SCHEMA IF NOT EXISTS silver;        -- dados tratados
CREATE SCHEMA IF NOT EXISTS gold;          -- indicadores
CREATE SCHEMA IF NOT EXISTS quarentena;    -- registros inválidos
CREATE SCHEMA IF NOT EXISTS qualidade;     -- resultados de verificações
CREATE SCHEMA IF NOT EXISTS governanca;    -- metadados internos
CREATE SCHEMA IF NOT EXISTS controle;      -- execuções e versões
