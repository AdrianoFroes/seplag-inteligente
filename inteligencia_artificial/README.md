# Inteligência artificial

| Pasta | Conteúdo | Situação |
|---|---|---|
| `rag/chunking.py` | Divisão do acervo em trechos com página e versão | Pronto |
| `rag/base_vetorial.py` | Sentence Transformers + pgvector: indexar e buscar com filtro por serviço/concurso | Esboço |
| `agentes/` | 4 agentes (atendimento, documental, análise, gerencial) com LangChain + quadro PEAS | A fazer |
| `ferramentas/` | Ferramentas do agente com contrato de entrada/saída (Pydantic) | A fazer |
| `prompts/` | Prompts versionados (a versão vai para a auditoria) | A fazer |
| `guardrails/` | Proteção contra prompt injection nos documentos | A fazer |

Regras que valem para todo o código daqui:
- A IA não calcula indicadores, não muda estados e não libera respostas (isso é do backend).
- Sem evidência suficiente no RAG → encaminhar para revisão humana, nunca inventar.
- O chatbot se apresenta como assistente virtual e não comunica decisões não aprovadas.
