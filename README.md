# SEPLAG Inteligente

Plataforma de atendimento ao cidadão da SEPLAG-MT com IA — projeto final FIC_DEV.

Esqueleto inicial seguindo a arquitetura completa definida no planejamento:
Streamlit (frontend) · FastAPI (backend) · PostgreSQL + pgvector · LangChain · n8n ·
Whisper / Tesseract / PyMuPDF / Pandas · Pydantic · Plotly / Superset · Pytest · Docker.

## Estrutura

```
frontend/                 Streamlit — 3 perfis (cidadão, analista, gestor)
backend/                  FastAPI — regras, estados, protocolo, permissões, auditoria
inteligencia_artificial/  RAG (chunking, embeddings, recuperação), agentes, prompts
processamento/            Leitores dos 8 formatos do RF02
n8n/workflows/            WF01–WF08 (exportados do n8n em JSON)
engenharia_dados/         Bronze → Silver → Gold, Apache Hop, qualidade, governança
banco/schemas/            SQL de criação dos schemas e da extensão vector
acervo/                   Documentos oficiais + catalogo_documental.csv
analytics/                Consultas SQL dos indicadores e configuração do Superset
testes/                   Pytest
```

## Como rodar (desenvolvimento)

```bash
# 1. Infraestrutura (PostgreSQL com pgvector + n8n)
cp .env.example .env
docker compose up -d

# 2. Ambiente Python
python -m venv .venv
.venv\Scripts\activate        # Windows  (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt

# 3. Banco: cria schemas, extensão vector, tabelas e dados fictícios
py -m backend.criar_banco
py -m banco.gerar_dados

# 4. Atalho no Windows: iniciar.bat sobe o backend e o frontend juntos
#    (ou rode os dois comandos abaixo, cada um em um terminal)
# Backend
py -m uvicorn backend.main:app --reload          # http://localhost:8000/docs

# Frontend
py -m streamlit run frontend/app.py              # http://localhost:8501

# 6. Testes
py -m pytest
```

Contas de demonstração (fictícias), senha `Seplag2026`:
`ana@exemplo.com` (cidadão) · `carlos@exemplo.com` (analista) · `beatriz@exemplo.com` (gestor).
Novos cidadãos podem criar conta na aba **Criar conta**.

```bash
```

## Status deste esqueleto

| Parte | Situação |
|---|---|
| Estados da solicitação (RF04, contrato p. 8) | Implementado e testado |
| Dicionário de resposta (RF10) | Implementado (Pydantic) e testado |
| Protocolo e registro de solicitação (RF01) | Implementado |
| Leitura dos formatos (RF02/RF03) | JSON, CSV, XLSX, texto, PDF prontos; OCR, áudio e DOCX com dependência a confirmar |
| Revisão humana individual (RF10) | Endpoint implementado |
| Auditoria (RF12) | Registro básico implementado |
| Cadastro e login | Cadastro de cidadão, login com e-mail e senha, sessão por token, perfis verificados no backend |
| RAG (RF05) | Chunking implementado; embeddings/indexação/recuperação com pgvector esboçados |
| Chatbot (RF06) | Encaminha para webhook do n8n (WF01) |
| Dados fictícios (100 usuários, 500 solicitações) | `py -m banco.gerar_dados` |
| Dashboard (RF07): 5 gráficos, 5 tabelas, filtros | Implementado e testado (`/gestao/indicadores`) |
| Agente (RF11), relatório gerencial (RF08/RF09) | A implementar |
