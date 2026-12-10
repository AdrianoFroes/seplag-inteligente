"""Índice do acervo, embeddings e modelo de linguagem, carregados uma vez e compartilhados
pelo chatbot (RF06) e pelo processamento das solicitações (RF03/RF10)."""
import logging
import threading

from backend import config

log = logging.getLogger("seplag")
_trava = threading.Lock()
_cache: dict = {}


def criar_llm():
    """Limites (RF12): 30 s por chamada e no máximo 2 novas tentativas."""
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=config.OPENAI_MODEL, temperature=0, timeout=30, max_retries=2)


def obter() -> dict:
    with _trava:
        if not _cache:
            from inteligencia_artificial.rag.indice import carregar_indice, construir_indice, criar_embeddings
            emb = llm = None
            if config.OPENAI_API_KEY:
                try:
                    emb, llm = criar_embeddings(), criar_llm()
                except Exception as erro:  # noqa: BLE001 — biblioteca ausente etc.
                    log.warning("OpenAI/LangChain indisponível, usando modo sem modelo: %s", erro)
            trechos = carregar_indice()
            if not trechos or (emb is not None and not all(t.vetor for t in trechos)):
                try:
                    construir_indice(emb)
                except Exception as erro:  # noqa: BLE001
                    log.warning("Falha ao gerar vetores, indexando sem eles: %s", erro)
                    emb = None
                    construir_indice(None)
                trechos = carregar_indice()
            _cache.update(trechos=trechos, emb=emb, llm=llm)
        return _cache


def recarregar():
    _cache.clear()
