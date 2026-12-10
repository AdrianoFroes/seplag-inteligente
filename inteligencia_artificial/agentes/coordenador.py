"""RF11 — Agente coordenador da SEPLAG Inteligente.

Quadro PEAS (detalhado em docs/agente_PEAS.md)
- P (desempenho): % de pedidos encaminhados à revisão sem erro; % de respostas com fonte;
  pendências corretas; tempo de processamento; zero resposta liberada sem aprovação humana.
- E (ambiente): solicitações e anexos, acervo documental (RAG), banco operacional, analistas
  e gestores, cidadãos no chat.
- A (atuadores): as ferramentas do registro (extrair, validar, buscar, redigir, consultar,
  calcular, encaminhar, registrar exceção) e as mensagens do chat.
- S (sensores): eventos da aplicação (pedido enviado, complementação, mensagem no chat,
  pedido de indicadores), resultados das ferramentas e o estado da solicitação.

O que é do AGENTE: identificar a tarefa, escolher ferramentas permitidas, interpretar resultados,
acompanhar o estado e encaminhar exceções. O que é da APLICAÇÃO (nunca do modelo): cálculos,
permissões, transições de estado e liberação de respostas.
"""
import json
import logging
import time

from backend.auditoria import registrar
from inteligencia_artificial.ferramentas.registro import FERRAMENTAS

log = logging.getLogger("seplag")

EVENTO_PARA_TAREFA = {
    "solicitacao_enviada": "processar_solicitacao",
    "complementacao_enviada": "processar_solicitacao",
    "reprocessamento_solicitado": "processar_solicitacao",
    "mensagem_chat": "atender_chat",
    "indicadores_solicitados": "calcular_indicadores",
    "relatorio_solicitado": "gerar_relatorio",
    "relatorio_reprocessamento": "gerar_relatorio",
}

# Limites (RF12)
MAX_CHAMADAS = 12          # ferramentas por execução
TEMPO_MAXIMO_S = 120       # duração máxima de uma execução
NOVAS_TENTATIVAS = 1       # para erros transitórios (rede, tempo esgotado)
MAX_RODADAS_CHAT = 3       # idas e vindas modelo <-> ferramentas no chat


class LimiteExcedido(Exception):
    pass


class FerramentaNaoPermitida(Exception):
    pass


class SemDadosParaRelatorio(Exception):
    pass


class Agente:
    def __init__(self, sessao, recursos: dict, protocolo: str | None = None):
        self.sessao, self.recursos, self.protocolo = sessao, recursos, protocolo
        self.chamadas, self.inicio, self.passos = 0, time.perf_counter(), []
        self.tarefa: str | None = None

    # ---------- percepção ----------
    @staticmethod
    def identificar_tarefa(evento: dict) -> str:
        tarefa = EVENTO_PARA_TAREFA.get(evento.get("tipo"))
        if not tarefa:
            raise ValueError(f"Evento desconhecido: {evento.get('tipo')}")
        return tarefa

    # ---------- atuação ----------
    def usar(self, nome: str, contexto: dict, **entrada):
        """Chama uma ferramenta respeitando permissão, contrato, limites e auditoria."""
        ferramenta = FERRAMENTAS.get(nome)
        if not ferramenta or self.tarefa not in ferramenta.tarefas:
            registrar(self.sessao, f"ferramenta_negada:{nome}", self.protocolo, ferramenta=nome, sucesso=False)
            raise FerramentaNaoPermitida(f"'{nome}' não é permitida na tarefa {self.tarefa}")
        if self.chamadas >= MAX_CHAMADAS:
            raise LimiteExcedido(f"Mais de {MAX_CHAMADAS} chamadas de ferramenta")
        if time.perf_counter() - self.inicio > TEMPO_MAXIMO_S:
            raise LimiteExcedido(f"Execução passou de {TEMPO_MAXIMO_S} s")

        dados = ferramenta.entrada(**entrada)  # contrato de entrada
        for tentativa in range(NOVAS_TENTATIVAS + 1):
            self.chamadas += 1
            inicio = time.perf_counter()
            try:
                contexto.update(sessao=self.sessao, recursos=self.recursos)  # o mesmo contexto da execução
                saida = ferramenta.funcao(dados, contexto)
                saida = ferramenta.saida.model_validate(saida)  # contrato de saída
                ms = int((time.perf_counter() - inicio) * 1000)
                registrar(self.sessao, f"agente:{nome}", self.protocolo, ferramenta=nome, duracao_ms=ms,
                          modelo=getattr(saida, "modelo", None))
                self.passos.append({"ferramenta": nome, "ok": True, "ms": ms, "tentativa": tentativa + 1})
                return saida
            except ferramenta.transitoria as erro:
                self._falha(nome, erro, inicio, tentativa)
                if tentativa >= NOVAS_TENTATIVAS:
                    raise
            except Exception as erro:
                self._falha(nome, erro, inicio, tentativa)
                raise

    def _falha(self, nome, erro, inicio, tentativa):
        ms = int((time.perf_counter() - inicio) * 1000)
        registrar(self.sessao, f"agente:{nome}", self.protocolo, ferramenta=nome, duracao_ms=ms,
                  sucesso=False, erro=f"{type(erro).__name__}: {erro}"[:500])
        self.passos.append({"ferramenta": nome, "ok": False, "ms": ms, "tentativa": tentativa + 1})

    # ---------- execução ----------
    def executar(self, evento: dict, contexto: dict):
        self.tarefa = self.identificar_tarefa(evento)
        registrar(self.sessao, f"agente:tarefa:{self.tarefa}", self.protocolo, ferramenta="agente")
        fluxo = {"processar_solicitacao": self._processar_solicitacao,
                 "atender_chat": self._atender_chat,
                 "calcular_indicadores": self._calcular_indicadores,
                 "gerar_relatorio": self._gerar_relatorio}[self.tarefa]
        return fluxo(evento, contexto)

    # ---------- fluxo 1: solicitação (RF03 + RF05 + RF10) ----------
    def _processar_solicitacao(self, evento, ctx):
        from backend.config import SERVICOS
        from backend.processamento import reunir_registros
        sol = ctx["solicitacao"]
        try:
            textos, estruturados, erros = reunir_registros(sol)
            ext = self.usar("extrair_dados", ctx, textos=textos, estruturados=estruturados,
                            categoria=sol.categoria, concurso=sol.concurso)
            dup = self.usar("verificar_duplicidade", ctx)
            val = self.usar("validar_regras", ctx, categoria=sol.categoria, extracao=ext,
                            erros_leitura=erros, duplicados=dup.duplicados)
            servico = SERVICOS[sol.categoria]
            rag = self.usar("buscar_acervo", ctx, consulta=f"{servico}. {sol.descricao}",
                            servico=sol.categoria, k=3)
            minuta = self.usar("redigir_minuta", ctx, servico=servico, pendencias=val.pendencias,
                               trechos=rag.trechos, campos_presentes=list(ext.campos))

            # interpretação dos resultados -> encaminhamento sugerido (quem decide é o analista)
            verificacoes = list(val.verificacoes)
            if val.pendencias:
                resultado = "solicitar_complementacao"
            elif not rag.trechos:
                resultado = "sem_evidencia_no_acervo_revisar"
                verificacoes.append({"descricao": "Nenhum documento do acervo fundamenta a resposta",
                                     "resultado": "falha"})
            else:
                resultado = "orientar_com_base_no_acervo"

            dicionario = {
                "protocolo": sol.protocolo, "categoria": sol.categoria,
                "dados_extraidos": {**ext.campos, "_classificacao": {
                    "sugerida": ext.categoria_sugerida, "pontuacao": ext.pontuacao_classificacao}},
                "verificacoes": verificacoes,
                "fontes": [{"documento_id": t.documento_id, "titulo": t.titulo, "url": t.url,
                            "trecho": t.texto[:300]} for t in rag.trechos],
                "pendencias": val.pendencias, "resultado_proposto": resultado,
                "minuta_resposta": minuta.texto,
                "versao": (sol.dicionario or {}).get("versao", 0) + 1,
            }
            registrar(self.sessao, "dicionario_gerado", sol.protocolo, ferramenta="agente",
                      modelo=minuta.modelo, versao_prompt="minuta-v1" if minuta.modelo else None,
                      fontes=[t.documento_id for t in rag.trechos])
            self.usar("encaminhar_revisao", ctx, dicionario=dicionario)
        except Exception as erro:  # noqa: BLE001 — exceção vai para o humano, estado preservado
            log.warning("Agente: falha no protocolo %s: %s", sol.protocolo, erro)
            motivo = f"{type(erro).__name__}: {erro}"
            try:
                self.usar("registrar_excecao", ctx, motivo=motivo)
            except Exception:  # noqa: BLE001 — último recurso: grava o erro direto
                from backend.estados import Estado
                from backend.servicos import mudar_estado
                if sol.situacao == Estado.EM_PROCESSAMENTO.value:
                    mudar_estado(self.sessao, sol, Estado.ERRO_PROCESSAMENTO, justificativa=motivo[:300])
        registrar(self.sessao, "agente:fim", sol.protocolo, ferramenta="agente",
                  sucesso=sol.situacao != "erro_processamento",
                  duracao_ms=int((time.perf_counter() - self.inicio) * 1000))
        self.sessao.commit()
        return sol

    # ---------- fluxo 2: chat (RF06) ----------
    def _atender_chat(self, evento, ctx):
        from inteligencia_artificial.agentes.chatbot import RECUSA, SEM_EVIDENCIA, responder
        from inteligencia_artificial.guardrails.protecao import mascarar_dados, tentativa_de_manipulacao
        from inteligencia_artificial.prompts.chatbot import SISTEMA_AGENTE
        pergunta, servico = evento["texto"], evento.get("servico")

        if tentativa_de_manipulacao(pergunta):
            return {"resposta": RECUSA, "fontes": [], "modo": "guardrail"}
        llm = self.recursos.get("llm")
        if llm is None or not hasattr(llm, "bind_tools"):  # sem modelo: fluxo fixo e extrativo
            return responder(pergunta, self.recursos["trechos"], servico=servico,
                             protocolos=ctx.get("protocolos_texto", ""), llm=None,
                             embeddings=self.recursos.get("emb"))

        from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
        from langchain_core.tools import StructuredTool

        fontes: dict[str, dict] = {}

        def buscar_acervo(consulta: str, servico: str | None = None, k: int = 3) -> str:
            r = self.usar("buscar_acervo", ctx, consulta=consulta, servico=servico or evento.get("servico"), k=k)
            for t in r.trechos:
                fontes.setdefault(t.documento_id, {"documento": t.documento_id, "titulo": t.titulo,
                                                   "url": t.url, "data_acesso": "",
                                                   "relevancia": t.relevancia})
            if not r.trechos:
                return "NENHUM TRECHO ENCONTRADO"
            return "\n\n".join(f"[{t.documento_id}] {t.titulo}\n{t.texto}" for t in r.trechos)

        def consultar_protocolo(numero: str | None = None) -> str:
            r = self.usar("consultar_protocolo", ctx, numero=numero)
            return json.dumps(r.protocolos, ensure_ascii=False) if r.protocolos else "NENHUM PROTOCOLO DESTE USUÁRIO"

        regs = {n: FERRAMENTAS[n] for n in ("buscar_acervo", "consultar_protocolo")}
        ferramentas = [
            StructuredTool.from_function(buscar_acervo, name="buscar_acervo",
                                         description=regs["buscar_acervo"].descricao,
                                         args_schema=regs["buscar_acervo"].entrada),
            StructuredTool.from_function(consultar_protocolo, name="consultar_protocolo",
                                         description=regs["consultar_protocolo"].descricao,
                                         args_schema=regs["consultar_protocolo"].entrada),
        ]
        executores = {"buscar_acervo": buscar_acervo, "consultar_protocolo": consultar_protocolo}
        modelo = llm.bind_tools(ferramentas)
        mensagens = [SystemMessage(SISTEMA_AGENTE), HumanMessage(mascarar_dados(pergunta))]

        for _ in range(MAX_RODADAS_CHAT):
            resposta = modelo.invoke(mensagens)
            chamadas = getattr(resposta, "tool_calls", None) or []
            if not chamadas:
                texto = (resposta.content or "").strip()
                if not fontes and not texto:
                    texto = SEM_EVIDENCIA
                return {"resposta": texto, "fontes": list(fontes.values()), "modo": "agente"}
            mensagens.append(resposta)
            for chamada in chamadas:
                nome = chamada["name"]
                if nome not in executores:  # o modelo pediu algo fora da lista
                    conteudo = f"Ferramenta '{nome}' não permitida."
                else:
                    try:
                        conteudo = executores[nome](**chamada.get("args", {}))
                    except Exception as erro:  # noqa: BLE001
                        conteudo = f"Falha na ferramenta: {type(erro).__name__}"
                mensagens.append(ToolMessage(content=conteudo, tool_call_id=chamada["id"]))
        # limite atingido: não responde no escuro
        return {"resposta": SEM_EVIDENCIA, "fontes": list(fontes.values()), "modo": "agente_limite"}

    # ---------- fluxo 3: indicadores (RF07, base do RF08) ----------
    def _calcular_indicadores(self, evento, ctx):
        filtros = {k: evento.get(k) for k in ("inicio", "fim", "categorias", "situacoes")}
        return self.usar("calcular_indicadores", ctx, **filtros)

    # ---------- fluxo 4: minuta do relatório gerencial (RF08 -> fila do RF09) ----------
    def _gerar_relatorio(self, evento, ctx):
        """Indicadores por código -> texto (modelo) -> conferência dos números -> fila do gestor.
        Reprovado: novo processamento recalcula os indicadores. Correção: mantém os mesmos dados
        e usa a orientação do gestor."""
        import hashlib
        from datetime import datetime

        rel = ctx.get("relatorio")
        manter_dados = rel is not None and evento.get("manter_dados")
        if manter_dados:
            ind, filtros, versao_dados = rel.indicadores, rel.filtros, rel.versao_dados
        else:
            filtros = {k: evento.get(k) for k in ("inicio", "fim", "categorias", "situacoes")}
            calc = self.usar("calcular_indicadores", ctx, **filtros)
            ind = {"kpis": calc.kpis, "tabelas": calc.tabelas, "notas": calc.notas}
            filtros = {k: (str(v) if v is not None and k in ("inicio", "fim") else v) for k, v in filtros.items()}
            assinatura = json.dumps({"kpis": ind["kpis"], "tabelas": ind["tabelas"]}, sort_keys=True, default=str)
            versao_dados = f"{hashlib.sha256(assinatura.encode()).hexdigest()[:10]}@{datetime.now():%Y-%m-%d %H:%M}"
        if not ind["kpis"].get("total"):
            raise SemDadosParaRelatorio("Não há solicitações no período/filtros escolhidos.")

        minuta = self.usar("redigir_relatorio", ctx, indicadores=ind, filtros=filtros,
                           versao_dados=versao_dados, orientacao=evento.get("orientacao"))
        conf = self.usar("conferir_numeros", ctx, texto=minuta.texto, indicadores=ind, filtros=filtros)
        verificacoes = [{"descricao": "Todos os números do texto existem nos indicadores", "resultado": "ok"}] \
            if not conf.numeros_nao_encontrados else \
            [{"descricao": "Números que NÃO estão nos indicadores (conferir ou remover): "
                           + ", ".join(conf.numeros_nao_encontrados), "resultado": "falha"}]
        verificacoes.append({"descricao": "Relação de causa e efeito não é afirmada pelos dados; "
                                          "confira se o texto não atribui causas", "resultado": "nao_verificado"})
        ctx["evento"] = "reprocessado" if rel is not None else "gerado"
        ctx["orientacao"] = evento.get("orientacao")
        self.usar("encaminhar_relatorio", ctx, texto=minuta.texto, indicadores=ind, filtros=filtros,
                  versao_dados=versao_dados, verificacoes=verificacoes, modelo=minuta.modelo)
        self.sessao.commit()
        return ctx["relatorio"]
