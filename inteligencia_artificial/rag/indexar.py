"""Gera o índice do acervo. Rode:  py -m inteligencia_artificial.rag.indexar"""
from backend.config import OPENAI_API_KEY
from inteligencia_artificial.rag.indice import ARQUIVO_INDICE, construir_indice, criar_embeddings

if __name__ == "__main__":
    emb = criar_embeddings() if OPENAI_API_KEY else None
    total = construir_indice(emb)
    modo = "com vetores da OpenAI" if emb else "sem chave da OpenAI (busca por palavras)"
    print(f"{total} trechos indexados {modo} em {ARQUIVO_INDICE}")
