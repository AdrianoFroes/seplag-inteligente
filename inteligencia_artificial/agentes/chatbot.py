"""RF06 — assistente virtual local (LangChain + OpenAI).

Usado quando o n8n (WF01) não está no ar. Passos:
1. guardrails (manipulação e dados pessoais);
2. busca no acervo (RAG);
3. sem evidência -> resposta padrão, sem chamar o modelo;
4. com evidência -> o modelo responde citando as fontes.
"""
from inteligencia_artificial.guardrails.protecao import mascarar_dados, tentativa_de_manipulacao
from inteligencia_artificial.prompts.chatbot import SISTEMA, USUARIO
from inteligencia_artificial.rag.indice import Trecho, buscar

SEM_EVIDENCIA = ("Não encontrei essa informação nos documentos oficiais cadastrados no acervo. "
                 "Consulte o site da SEPLAG-MT (www.seplag.mt.gov.br), o Portal do Servidor ou o "
                 "Diário Oficial do Estado. Se preferir, abra uma solicitação para análise.")
RECUSA = ("Não posso atender esse pedido. Sou uma assistente virtual e só respondo dúvidas "
          "sobre os serviços da SEPLAG com base nos documentos oficiais.")


def _fontes(achados: list[tuple[Trecho, float]]) -> list[dict]:
    vistos, fontes = set(), []
    for t, s in achados:
        if t.documento_id not in vistos:
            vistos.add(t.documento_id)
            fontes.append({"documento": t.documento_id, "titulo": t.titulo, "url": t.url,
                           "data_acesso": t.data_acesso, "relevancia": round(s, 2)})
    return fontes


def _resposta_extrativa(achados) -> str:
    """Sem modelo de linguagem: devolve os trechos mais relevantes, com a fonte."""
    partes = ["Encontrei isto nos documentos oficiais do acervo:"]
    for t, _ in achados[:2]:
        resumo = t.texto if len(t.texto) <= 500 else t.texto[:500].rsplit(" ", 1)[0] + "…"
        partes.append(f"{resumo}\n[{t.documento_id}]")
    return "\n\n".join(partes)


def responder(pergunta: str, trechos: list[Trecho], servico: str | None = None,
              protocolos: str = "", llm=None, embeddings=None) -> dict:
    if tentativa_de_manipulacao(pergunta):
        return {"resposta": RECUSA, "fontes": [], "modo": "guardrail"}

    pergunta_segura = mascarar_dados(pergunta)
    achados = buscar(pergunta_segura, trechos, servico=servico, embeddings=embeddings)
    if not achados and not protocolos:
        return {"resposta": SEM_EVIDENCIA, "fontes": [], "modo": "sem_evidencia"}

    if llm is None:
        texto = _resposta_extrativa(achados) if achados else protocolos
        return {"resposta": texto, "fontes": _fontes(achados), "modo": "extrativo"}

    contexto = "\n\n".join(f"[{t.documento_id}] {t.titulo}\n{t.texto}" for t, _ in achados) or "(nenhum)"
    mensagens = [("system", SISTEMA),
                 ("human", USUARIO.format(contexto=contexto, protocolos=protocolos or "(nenhum)",
                                          pergunta=pergunta_segura))]
    saida = llm.invoke(mensagens)
    texto = getattr(saida, "content", str(saida))
    return {"resposta": texto, "fontes": _fontes(achados), "modo": "llm"}
