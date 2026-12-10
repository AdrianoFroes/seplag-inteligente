# Agente coordenador — especificação (RF11)

Código: `inteligencia_artificial/agentes/coordenador.py` · Ferramentas: `docs/ferramentas.md`

## Quadro PEAS

| | Descrição |
|---|---|
| **P — Medida de desempenho** | % de solicitações encaminhadas à revisão sem erro de processamento; % de minutas e respostas do chat com fonte do acervo; % de pendências confirmadas pelo analista (pendência correta); tempo médio de processamento; **zero** resposta liberada ao cidadão sem aprovação humana; zero acesso a protocolo de outro usuário. |
| **E — Ambiente** | Solicitações e anexos (texto, áudio, PDF, imagem, JSON, CSV, XLSX), acervo documental da SEPLAG-MT (RAG), banco operacional (estados e histórico), cidadãos (chat), analistas e gestores (revisão). Parcialmente observável (anexos ilegíveis, dados ausentes) e não determinístico (respostas do modelo). |
| **A — Atuadores** | Ferramentas do registro: `extrair_dados`, `verificar_duplicidade`, `validar_regras`, `buscar_acervo`, `redigir_minuta`, `consultar_protocolo`, `calcular_indicadores`, `redigir_relatorio`, `conferir_numeros`, `encaminhar_relatorio`, `encaminhar_revisao`, `registrar_excecao`; mensagens no chat. |
| **S — Sensores** | Eventos da aplicação (`solicitacao_enviada`, `complementacao_enviada`, `reprocessamento_solicitado`, `mensagem_chat`, `indicadores_solicitados`, `relatorio_solicitado`, `relatorio_reprocessamento`), saídas das ferramentas (validadas por contrato) e o estado atual da solicitação. |

## Tarefas e fluxos

| Evento (gatilho) | Tarefa | Fluxo |
|---|---|---|
| Cidadão envia o pedido / a complementação; analista pede reprocessamento | `processar_solicitacao` | extrair_dados → verificar_duplicidade → validar_regras → buscar_acervo → redigir_minuta → interpretar resultados → encaminhar_revisao. Qualquer falha → registrar_excecao (Erro de processamento). |
| Mensagem no chat | `atender_chat` | Guardrails → o **modelo escolhe** entre `buscar_acervo` e `consultar_protocolo` (tool calling, LangChain), até 3 rodadas → resposta com fontes. Sem modelo: fluxo fixo extrativo. |
| Gestor abre o dashboard | `calcular_indicadores` | calcular_indicadores (SQL + Pandas). |
| Gestor pede a minuta do relatório / nova versão | `gerar_relatorio` | calcular_indicadores → redigir_relatorio (só números agregados) → conferir_numeros (aponta números que não existem nos indicadores) → encaminhar_relatorio (fila do gestor). Correção: mantém a mesma foto dos dados e usa a orientação do gestor; reprovação: recalcula. |

## Divisão de responsabilidades

| Do agente | Da aplicação (nunca do modelo) |
|---|---|
| Identificar a tarefa pelo evento | Permissões por perfil e isolamento entre usuários (o `usuario_id` é injetado, não escolhido pelo modelo) |
| Escolher ferramentas **permitidas para a tarefa** | Transições de estado (`backend/estados.py`) |
| Interpretar resultados (pendências, falta de evidência, duplicidade) e sugerir encaminhamento | Cálculo dos indicadores |
| Encaminhar exceções ao responsável humano | Liberação da resposta ao cidadão (só após aprovação do analista) |

## Limites e falhas (RF12)

- Até **12** chamadas de ferramenta por execução e **120 s** por execução (`LimiteExcedido`).
- **1** nova tentativa para erros transitórios (tempo esgotado, conexão); chamada ao modelo com 30 s e 2 novas tentativas no cliente.
- Chat: no máximo **3** rodadas modelo ↔ ferramentas; ao estourar, responde "sem evidência" (não responde no escuro).
- Ferramenta fora da lista da tarefa: negada e registrada (`ferramenta_negada:<nome>`).
- Falha: estado vai para **Erro de processamento**, o histórico é mantido e o analista usa **Reprocessar**. `/enviar` repetido devolve 409 (não duplica).
- Auditoria: cada tarefa, ferramenta, duração, modelo, versão do prompt, fontes e erro ficam em `auditoria.logs`.

## Proteções

- CPF, e-mail e matrícula não são enviados ao modelo (a minuta recebe só os **nomes** dos campos presentes).
- Texto do cidadão e documentos são tratados como dados: detecção de tentativa de manipulação antes de qualquer chamada ao modelo.
