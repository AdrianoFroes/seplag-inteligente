# SEPLAG Inteligente — histórico do desenvolvimento e próximos passos

Atualizado em **10/12/2026, 14h35**. Este arquivo serve para retomar o trabalho em uma nova conversa.

## Como retomar

Em uma nova conversa com o Claude, cole esta mensagem:

> Estamos continuando o projeto final do FIC_DEV (SEPLAG Inteligente), na pasta D:\SEPLAG\seplag-inteligente.
> Leia `docs/HISTORICO_E_PROXIMOS_PASSOS.md` e `CLAUDE.md` e siga dos "Próximos passos".

## Contexto

- O projeto final do curso FIC_DEV (Programador de Sistemas com IA) é feito por uma equipe de 4 pessoas, em 60 horas.
- O tema é uma plataforma de atendimento da **SEPLAG-MT** com IA.
- Os requisitos estão no PDF `D:\SEPLAG\1 - projeto_final.pdf` (RF01 a RF12). O caso está em `SEPLAG_situacao_problema.pdf`.
- **Regras da equipe:**
  - usar só ferramentas vistas em aula;
  - seguir a stack do planejamento feito no ChatGPT;
  - usar apenas dados pessoais fictícios;
  - não usar brasão nem logo oficial;
  - manter o aviso "Protótipo acadêmico".
- **Stack:** Python, FastAPI, Streamlit, SQLAlchemy, Pydantic, SQLite (PostgreSQL com pgvector previsto), LangChain, OpenAI (`gpt-4o-mini` e `text-embedding-3-small`), Whisper, Plotly e Pytest.

## Como rodar (Windows)

| Arquivo `.bat` | O que faz |
|---|---|
| `iniciar.bat` | Sobe a API (porta 8000) e o site (porta 8501) |
| `gerar_dados.bat` | Cria 500 solicitações fictícias para o dashboard |
| `zerar_dados.bat` | 1 = apaga só a simulação · 2 = apaga tudo (pede confirmação) |

- Testes: `py -m pytest`. Na última rodada, **65 passaram**.
- Reconstruir o índice do acervo: `py -m inteligencia_artificial.rag.indexar`.
- **Sempre** rode os comandos dentro de `D:\SEPLAG\seplag-inteligente`, e com `py` em vez de `python`.
- A chave da OpenAI fica em `.env`, na linha `OPENAI_API_KEY=...`. Ela já foi testada: a indexação com vetores funcionou.

**Contas de teste** (senha `Seplag2026` para todas):

| Perfil | Contas |
|---|---|
| Cidadão | `ana@exemplo.com`, `pedro@exemplo.com` |
| Analista | `carlos@exemplo.com` |
| Gestor | `beatriz@exemplo.com` |

## O que já está feito

| Requisito | Situação | Onde está |
|---|---|---|
| RF01 Recepção | ✅ Cadastro e login; protocolo `SEP-AAAA-NNNN`; anexos; acompanhamento; complementação pelo cidadão | `backend/rotas/solicitacoes.py`, `frontend/telas/cidadao/` |
| RF02 Formatos | 🟡 Lê TXT, PDF (com OCR), JSON, CSV, XLSX, imagem e áudio. O áudio usa o Whisper local ou o da API OpenAI (`TRANSCRICAO=auto`). **Falta DOCX** | `processamento/leitores.py` |
| RF03 Extração e validação | ✅ Extrai campos com a origem de cada um, por regras de cada serviço. Aponta ausências, classificação divergente, erros de leitura e duplicidade (30 dias) | `inteligencia_artificial/ferramentas/extracao.py`, `validacao.py`, `backend/regras_negocio.py` |
| RF04 Persistência | ✅ SQLite, com isolamento entre usuários e histórico | `backend/modelos.py` |
| RF05 RAG | 🟡 8 documentos no acervo, mais um catálogo; embeddings OpenAI; busca com fonte | `acervo/`, `inteligencia_artificial/rag/` |
| RF06 Chatbot | ✅ O agente escolhe entre buscar no acervo e consultar protocolo. Cita fontes, mascara CPF e e-mail, bloqueia manipulação. Usa o n8n se estiver no ar; senão, o backend | `backend/rotas/chat.py`, `inteligencia_artificial/agentes/` |
| RF07 Dashboard | 🟡 5 gráficos, 5 tabelas e filtros; painel público | `backend/indicadores.py`, `frontend/telas/gestor/dashboard.py` |
| RF08 Minuta do relatório | ✅ IA a partir dos indicadores, com conferência dos números; texto padrão quando não há chave | `inteligencia_artificial/ferramentas/relatorio.py` |
| RF09 Revisão do relatório | ✅ Editar, aprovar, reprovar ou corrigir; versões; histórico; publicados | `backend/relatorios.py`, `frontend/telas/gestor/relatorios.py` |
| RF10 Dicionário e entrega | ✅ A IA monta o dicionário e a minuta; o analista revisa; a resposta só é liberada depois da aprovação | `backend/processamento.py`, `frontend/telas/analista/analise_individual.py` |
| RF11 Agente | ✅ Agente coordenador com 12 ferramentas com contrato e permissões por tarefa; quadro PEAS | `inteligencia_artificial/agentes/coordenador.py`, `docs/agente_PEAS.md`, `docs/ferramentas.md` |
| RF12 Auditoria e falhas | 🟡 Log de etapas, ferramentas, modelo, prompt, tempos e erros; limites e novas tentativas; reprocessamento | `backend/auditoria.py` |

Pendências de RF05 e RF07:
- **RF05:** falta bloquear fontes não autorizadas e incluir os documentos oficiais originais (IN 03/2018, Decreto 691/2016 etc.).
- **RF07:** faltam mais indicadores específicos do domínio.

### Decisões tomadas

- **Complementação:** a IA só *sugere* pedir complementação; quem pede ao cidadão é sempre o analista.
- **Fronteira do agente:** transições de estado, permissões, cálculos e liberação de respostas ficam no código, não no modelo.
- **Usuário no chat:** o agente nunca escolhe qual usuário consultar. A aplicação define o `usuario_id`.
- **Relatório:** só números agregados vão para a IA. A aprovação é recusada se houver número fora dos indicadores sem justificativa.
- **Correção × reprovação:** na correção, mantém-se a mesma foto dos dados; na reprovação, os indicadores são recalculados.
- **Protocolos:** a numeração continua do maior número já emitido. Assim, não se repete depois de zerar os dados.
- **Portal MT:** não usar endpoints não documentados. Uma busca automática foi bloqueada; usar só páginas normais.

## Histórico da conversa (resumo)

1. Leitura da conversa com o ChatGPT e dos dois PDFs; documento de planejamento no Claude ("SEPLAG Inteligente — resumo do planejamento").
2. Ferramentas das aulas conferidas no Drive (Módulo 4: LangChain e OpenAI).
3. Estrutura inicial do projeto; levantamento das fontes oficiais dos 10 serviços (SEP01–SEP10).
4. Visual parecido com o site da SEPLAG, sem logo oficial e com o aviso de protótipo.
5. Cadastro e login reais no lugar da lista de nomes; botão "Dashboard" na barra lateral; painel público.
6. Erro do chatbot (n8n desligado) → acervo, RAG e chat com OpenAI, usando o backend quando o n8n não responde.
7. Áudio: transcrição pela API OpenAI quando o Whisper local não está instalado; pedido feito só com áudio.
8. Arquivos `.bat` para iniciar, gerar dados e zerar; correção da numeração de protocolos.
9. Conferência com o PDF do professor → RF03+RF10 (processamento automático) → RF11 (agente) → RF08+RF09 (relatório).

## Próximos passos (em ordem)

1. **RF12:** tela de auditoria para o gestor (logs por protocolo, falhas, tempos e custos por chamada) e retomada segura documentada.
2. **RF02:** leitura de DOCX. Antes, confirmar qual biblioteca foi vista em aula; `python-docx` é a candidata.
3. **RF05:**
   - campo `autorizado` e `vigência` no catálogo, com a busca ignorando documentos não autorizados;
   - baixar e indexar os documentos oficiais originais;
   - encaminhar para revisão quando não houver evidência.
4. **RF07:** indicadores do domínio. Exemplos: % de pedidos com pendência de matrícula; serviços mais procurados no recadastramento.
5. **Entregáveis do PDF:**
   - ficha do contexto e regras de negócio (base: `backend/regras_negocio.py`);
   - gabaritos de dados fictícios;
   - matriz de testes com evidências (prints);
   - arquitetura;
   - relatório técnico com limitações, custos e riscos;
   - exemplos de minutas, decisões e respostas.
6. **Analisar integração com APIs da SEPLAG/Governo de MT** (pedido do Adriano em 10/12): checar o que é público
   e documentado (dados abertos, transparência, Diário Oficial). Dados pessoais (holerite, Cédula C, margem)
   exigem login do servidor e não podem entrar no protótipo → usar API simulada com dados fictícios.
7. Opcionais:
   - workflows do n8n (WF01–WF08);
   - migração para PostgreSQL com Docker;
   - atualizar o `.zip` antigo em `D:\SEPLAG`.
