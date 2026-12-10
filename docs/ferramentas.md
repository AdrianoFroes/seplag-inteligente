# Ferramentas do agente — contratos (RF11)

Gerado a partir de `inteligencia_artificial/ferramentas/registro.py`. Cada ferramenta valida a entrada e a saída com Pydantic.
O contexto (sessão do banco, usuário logado, solicitação, relatório) é injetado pela aplicação e **não** faz parte da entrada.

| Ferramenta | O que faz | Tarefas permitidas | Entrada | Saída |
|---|---|---|---|---|
| `extrair_dados` | Extrai e normaliza campos do texto e dos anexos, com a origem de cada um. | processar_solicitacao | `textos` (array, obrigatório) — Pares (origem, texto); `estruturados` (array) — Pares (origem, dados); `categoria` (string, obrigatório); `concurso` (string/null) | `campos` (object, obrigatório); `categoria_sugerida` (string/null, obrigatório); `pontuacao_classificacao` (object, obrigatório) |
| `verificar_duplicidade` | Lista pedidos em aberto do mesmo cidadão e serviço. | processar_solicitacao | `dias` (integer) | `duplicados` (array, obrigatório) |
| `validar_regras` | Aplica as regras de negócio: obrigatórios, classificação, leitura e duplicidade. | processar_solicitacao | `categoria` (string, obrigatório); `extracao` (objeto, obrigatório); `erros_leitura` (array); `duplicados` (array) | `verificacoes` (array, obrigatório); `pendencias` (array, obrigatório) |
| `buscar_acervo` | Procura trechos nos documentos oficiais da SEPLAG-MT (RAG). | atender_chat, processar_solicitacao | `consulta` (string, obrigatório) — Pergunta ou assunto a procurar nos documentos oficiais; `servico` (string/null) — Código do serviço SEP01..SEP10, se souber; `k` (integer) | `trechos` (array, obrigatório) |
| `redigir_minuta` | Redige a minuta de resposta com base nos trechos (não decide). | processar_solicitacao | `servico` (string, obrigatório); `pendencias` (array, obrigatório); `trechos` (array, obrigatório); `campos_presentes` (array, obrigatório) | `texto` (string, obrigatório); `modelo` (string/null, obrigatório) |
| `consultar_protocolo` | Consulta a situação dos protocolos do próprio cidadão logado. | atender_chat | `numero` (string/null) — Protocolo SEP-AAAA-NNNN; vazio = os mais recentes | `protocolos` (array, obrigatório) |
| `calcular_indicadores` | Calcula os indicadores do dashboard por código (SQL + Pandas). | calcular_indicadores, gerar_relatorio | `inicio` (string/null); `fim` (string/null); `categorias` (array/null); `situacoes` (array/null) | `kpis` (object, obrigatório); `tabelas` (object, obrigatório); `filtros` (object/null); `notas` (string/null) |
| `redigir_relatorio` | Redige a minuta do relatório gerencial só com os indicadores calculados. | gerar_relatorio | `indicadores` (object, obrigatório) — kpis + tabelas calculados por código; `filtros` (object, obrigatório); `versao_dados` (string, obrigatório); `orientacao` (string/null) — Orientação do gestor para nova versão | `texto` (string, obrigatório); `modelo` (string/null, obrigatório) |
| `conferir_numeros` | Lista números citados no texto que não existem nos indicadores. | gerar_relatorio | `texto` (string, obrigatório); `indicadores` (object, obrigatório); `filtros` (object, obrigatório) | `numeros_nao_encontrados` (array, obrigatório) |
| `encaminhar_relatorio` | Grava a versão da minuta e coloca na fila de revisão do gestor. | gerar_relatorio | `texto` (string, obrigatório); `indicadores` (object, obrigatório); `filtros` (object, obrigatório); `versao_dados` (string, obrigatório); `verificacoes` (array); `modelo` (string/null) | `situacao` (string, obrigatório) |
| `encaminhar_revisao` | Grava o dicionário validado e encaminha ao analista. | processar_solicitacao | `dicionario` (object, obrigatório) | `situacao` (string, obrigatório) |
| `registrar_excecao` | Marca erro de processamento e devolve o caso ao responsável humano. | processar_solicitacao | `motivo` (string, obrigatório) | `situacao` (string, obrigatório) |

Testes independentes: `testes/test_agente.py`, `testes/test_processamento_solicitacao.py`, `testes/test_relatorios.py`, `testes/test_chatbot.py`.
