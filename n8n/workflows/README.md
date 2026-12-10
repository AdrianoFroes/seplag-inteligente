# Workflows n8n

Exporte cada workflow do n8n (menu ⋯ → Download) e salve aqui com o nome abaixo.
O FastAPI continua sendo a autoridade sobre permissões, dados e estados; o n8n só orquestra
chamando as APIs do backend.

| Arquivo | Workflow | Função |
|---|---|---|
| `wf01_chatbot.json` | WF01 Chatbot | Webhook → validação → AI Agent (memória por usuário/sessão, ferramentas: RAG, concursos, protocolo do próprio usuário, abrir solicitação, encaminhar a humano) → resposta |
| `wf02_processamento.json` | WF02 Processamento | Validação de arquivos, extração, OCR, transcrição e persistência |
| `wf03_indexacao_rag.json` | WF03 Base RAG | Catalogação, indexação, atualização e exclusão de documentos |
| `wf04_analise_individual.json` | WF04 Análise individual | Evidências, regras de negócio, dicionário de resposta e minuta → `POST /analise/{protocolo}/dicionario` |
| `wf05_revisao.json` | WF05 Revisão | Encaminhamentos após a decisão do analista |
| `wf06_relatorios.json` | WF06 Relatórios | Indicadores calculados → minuta gerencial |
| `wf07_notificacoes.json` | WF07 Notificações | Respostas disponíveis e pendências |
| `wf08_falhas.json` | WF08 Falhas | Error Trigger, novas tentativas e exceções para humano |

Contrato do webhook do chatbot (enviado pelo `backend/rotas/chat.py`):

```json
{"usuario_id": 1, "sessao_id": "1:abc", "mensagem": "...", "servico": "SEP01", "concurso": "CON001"}
```
