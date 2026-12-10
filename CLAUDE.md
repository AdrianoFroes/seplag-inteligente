# SEPLAG Inteligente — contexto para o Claude Code

Projeto final do curso FIC_DEV (equipe de 4, 60 h): plataforma web de atendimento ao cidadão
da SEPLAG-MT com IA, RAG, revisão humana e dashboard gerencial. Contexto acadêmico e simulado.
Requisitos oficiais: `../1 - projeto_final.pdf` e `../SEPLAG_situacao_problema.pdf` (12 RFs).

## Regras da equipe (obrigatórias)
- Usar SOMENTE ferramentas ensinadas no curso. Antes de adicionar qualquer biblioteca nova, pergunte.
- Código escrito do zero; nomes e comentários em português.
- Dados institucionais reais; dados pessoais sempre fictícios.
- A IA nunca calcula indicadores, muda estados, libera respostas ou altera permissões —
  isso é feito pelo backend (RF11). Sem evidência no RAG → revisão humana, nunca inventar.
- Resposta individual só chega ao cidadão depois de aprovação humana registrada (RF10).

## Stack
Python · Streamlit (frontend) · FastAPI (backend) · PostgreSQL + pgvector · SQLAlchemy · Pydantic ·
LangChain · n8n (chatbot e fluxos) · Sentence Transformers · Gemini/Groq · Whisper · Tesseract ·
PyMuPDF · Pandas · Plotly · Apache Superset/Hop/OpenMetadata (fase posterior) · Pytest · Docker.

## Comandos
```bash
pip install -r requirements.txt
py -m backend.criar_banco        # tabelas + usuários fictícios
py -m banco.gerar_dados          # 100 usuários e 500 solicitações fictícias
py -m uvicorn backend.main:app --reload    # API em http://localhost:8000/docs
py -m streamlit run frontend/app.py        # interface em http://localhost:8501
pytest                               # testes (usam SQLite, não precisam de Docker)
docker compose up -d                 # PostgreSQL+pgvector e n8n (opcional no início)
```
Sem `.env`, o backend usa SQLite local (`seplag_dev.db`).

## Autenticação
Cadastro só para cidadão (`/auth/cadastro`, CPF validado, senha com PBKDF2 da biblioteca padrão).
Login por e-mail e senha (`/auth/login`) devolve token; o frontend envia `Authorization: Bearer`.
Contas de demonstração em `backend/criar_banco.py` (senha `Seplag2026`).

## Mapa do código
- `backend/estados.py` — máquina de estados da solicitação (contrato p. 8 do PDF)
- `backend/schemas.py` — Pydantic, incluindo o DicionarioResposta (RF10)
- `backend/servicos.py` — protocolo, mudança de estado, decisão do analista
- `backend/rotas/` — solicitacoes (cidadão), analise (analista + entrada do agente), gestao (gestor), chat (→ n8n)
- `backend/indicadores.py` — indicadores do dashboard (RF07), regras documentadas no topo
- `processamento/leitores.py` — leitura dos 8 formatos (RF02/RF03); DOCX pendente
- `inteligencia_artificial/rag/` — chunking pronto; base_vetorial (pgvector) esboçada
- `frontend/telas/{cidadao,analista,gestor}/` — telas Streamlit por perfil
- `banco/gerar_dados.py` — dados fictícios
- `testes/` — pytest

## Pendências conhecidas
- Agente LangChain (RF11), relatório gerencial com IA (RF08/RF09), workflows n8n, RAG com acervo real
- Biblioteca de DOCX a confirmar nos materiais do curso
- Acervo oficial dos 10 serviços a baixar e catalogar em `acervo/catalogo_documental.csv`
- Ajustes visuais: acento em "Cidadão" no menu; rótulos do gráfico 1 do dashboard

## Chatbot (RF06) — atualizado em 10/12/2026
- Fluxo: `/chat` tenta o n8n (WF01). Se o n8n estiver fora do ar, o backend responde sozinho:
  guardrails → busca no acervo (RAG) → OpenAI via LangChain (`gpt-4o-mini`) com citação [DOC00X].
- Sem OPENAI_API_KEY: modo extrativo (mostra os trechos oficiais com a fonte, sem modelo).
- Sem evidência no acervo: resposta padrão, e o modelo não é chamado.
- CPF e e-mail são mascarados antes de ir para a OpenAI.
- Acervo: `acervo/documentos/*.md` (metadados no cabeçalho) + `acervo/catalogo_documental.csv`.
  Lista dos 56 serviços da SEPLAG no Portal MT: `acervo/servicos_portal_mt.csv`.
- Índice: `armazenamento/indice_rag.json` (gerado sozinho na 1ª pergunta, ou `py -m inteligencia_artificial.rag.indexar`).
  Ao editar o acervo, apague esse arquivo ou rode o indexador. Futuro: migrar para pgvector.

## Transcrição de áudio (RF02)
- `TRANSCRICAO=auto` (padrão): usa o Whisper local se `openai-whisper` estiver instalado; senão, o Whisper da API OpenAI (`whisper-1`) com a mesma OPENAI_API_KEY.
- `TRANSCRICAO=api` força a API (sem PyTorch/ffmpeg); `TRANSCRICAO=local` força o local.
- Atenção (minimização de dados): no modo API o áudio sai da máquina para a OpenAI. Na demo, só áudios com dados fictícios.

## Processamento automático (RF03 + RF10) — 10/12/2026
- `POST /solicitacoes/{p}/enviar` → `backend/processamento.py`: extração (regex, com origem de cada campo) →
  validação (obrigatórios por serviço, classificação, erros de leitura, duplicidade 30 dias) → RAG → minuta
  (OpenAI, prompt `minuta-v1`, sem dados pessoais) → dicionário validado → **Aguardando revisão**.
- Regras do domínio ficam em `backend/regras_negocio.py` (campos obrigatórios e palavras por serviço).
- Ferramentas (futuras tools do agente RF11): `inteligencia_artificial/ferramentas/{extracao,validacao,minuta}.py`.
- A IA nunca muda o estado sozinha para complementação: ela sugere; o analista decide.
- Complementação: `GET /solicitacoes/{p}/pendencias`, `POST /solicitacoes/{p}/complementacao`, depois `/enviar`.
- Falha (ex.: OpenAI fora) → Erro de processamento; analista usa `POST /analise/{p}/reprocessar`.
- Limites: 30 s por chamada ao modelo, 2 novas tentativas. `/enviar` repetido devolve 409 (não duplica).

## Agente (RF11) — 10/12/2026
- `inteligencia_artificial/agentes/coordenador.py`: evento → tarefa → ferramentas permitidas → interpretação → encaminhamento.
- Ferramentas com contrato Pydantic em `inteligencia_artificial/ferramentas/registro.py` (doc: `docs/ferramentas.md`).
- PEAS, limites e divisão agente × aplicação: `docs/agente_PEAS.md`.
- Chat: com OpenAI, o modelo escolhe as ferramentas (bind_tools, até 3 rodadas); sem OpenAI, fluxo extrativo.
- `backend/processamento.processar()` só delega ao agente (tarefa `processar_solicitacao`).

## Relatório gerencial (RF08 + RF09) — 10/12/2026
- Rotas (GESTOR): `POST /relatorios`, `GET /relatorios`, `GET /relatorios/{codigo}`, `POST /relatorios/{codigo}/decisao`,
  `POST /relatorios/{codigo}/reprocessar`. Regras e estados em `backend/relatorios.py`.
- Tabelas: `relatorios_gerenciais` (foto dos indicadores, filtros, versão dos dados, texto, versão) e `historico_relatorios`.
  São criadas sozinhas ao subir a API (`criar()` no `backend/main.py`, não apaga nada).
- O modelo recebe só números agregados; `conferir_numeros` aponta números que não estão nos indicadores e a aprovação
  é recusada se houver número estranho sem justificativa. Sem OpenAI: texto padrão montado por código.
- Telas: `frontend/telas/gestor/relatorios.py` (gerar, fila, revisão com abas Minuta/Dados/Histórico) e
  `historico_relatorios.py` (publicados, download .md). `dashboard.desenhar()` é reutilizado na revisão.
