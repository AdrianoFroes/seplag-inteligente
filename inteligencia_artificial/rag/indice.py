"""RF05 — índice do acervo para busca (RAG).

Versão simples para o MVP: os trechos e seus vetores ficam num arquivo JSON
(armazenamento/indice_rag.json). Depois será migrado para o pgvector.

- Com OPENAI_API_KEY: vetores da OpenAI (text-embedding-3-small) via LangChain.
- Sem chave: busca por palavras (funciona offline, útil em testes e na demo).
"""
import json
import math
import re
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

from inteligencia_artificial.rag.chunking import dividir_texto

RAIZ = Path(__file__).resolve().parents[2]
PASTA_ACERVO = RAIZ / "acervo" / "documentos"
ARQUIVO_INDICE = RAIZ / "armazenamento" / "indice_rag.json"


@dataclass
class Trecho:
    documento_id: str
    titulo: str
    url: str
    servicos: list[str]
    data_acesso: str
    ordem: int
    texto: str
    vetor: list[float] | None = None


# ---------- leitura do acervo ----------
def ler_documento(caminho: Path) -> tuple[dict, str]:
    """Separa o cabeçalho (metadados entre ---) do corpo do markdown."""
    conteudo = caminho.read_text(encoding="utf-8")
    meta, corpo = {}, conteudo
    if conteudo.startswith("---"):
        _, cabecalho, corpo = conteudo.split("---", 2)
        for linha in cabecalho.strip().splitlines():
            if ":" in linha:
                chave, valor = linha.split(":", 1)
                meta[chave.strip()] = valor.strip()
    return meta, corpo.strip()


def gerar_trechos(pasta: Path = PASTA_ACERVO) -> list[Trecho]:
    trechos = []
    for caminho in sorted(pasta.glob("*.md")):
        meta, corpo = ler_documento(caminho)
        servicos = [s.strip() for s in meta.get("servicos", "").split(",") if s.strip()]
        url = meta.get("url", "").split(";")[0].strip()
        for ordem, texto in enumerate(dividir_texto(corpo, tamanho=900, sobreposicao=120)):
            trechos.append(Trecho(meta.get("id", caminho.stem), meta.get("titulo", caminho.stem),
                                  url, servicos, meta.get("data_acesso", ""), ordem, texto))
    return trechos


# ---------- vetores ----------
def criar_embeddings():
    """Cliente de embeddings da OpenAI (import tardio: só exige a biblioteca se houver chave)."""
    from langchain_openai import OpenAIEmbeddings

    from backend.config import OPENAI_EMBEDDING_MODEL
    return OpenAIEmbeddings(model=OPENAI_EMBEDDING_MODEL)


def construir_indice(embeddings=None, pasta: Path = PASTA_ACERVO, destino: Path = ARQUIVO_INDICE) -> int:
    trechos = gerar_trechos(pasta)
    if embeddings is not None:
        vetores = embeddings.embed_documents([t.texto for t in trechos])
        for t, v in zip(trechos, vetores):
            t.vetor = list(v)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps([asdict(t) for t in trechos], ensure_ascii=False), encoding="utf-8")
    return len(trechos)


def carregar_indice(origem: Path = ARQUIVO_INDICE) -> list[Trecho]:
    if not origem.exists():
        return []
    return [Trecho(**d) for d in json.loads(origem.read_text(encoding="utf-8"))]


# ---------- busca ----------
IGNORAR = {"seplag", "quando", "sera", "qual", "quais", "como", "para", "sobre", "que",
           "proximo", "proxima", "mato", "grosso", "estado", "voce", "pode", "posso"}

def _normalizar(texto: str) -> list[str]:
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return [p for p in re.findall(r"[a-z0-9]+", texto) if len(p) > 2]


def _cosseno(a: list[float], b: list[float]) -> float:
    num = sum(x * y for x, y in zip(a, b))
    den = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return num / den if den else 0.0


def buscar(pergunta: str, trechos: list[Trecho], servico: str | None = None,
           embeddings=None, k: int = 4, minimo: float | None = None) -> list[tuple[Trecho, float]]:
    """Retorna os k trechos mais parecidos. Filtra pelo serviço quando informado."""
    candidatos = [t for t in trechos if not servico or servico in t.servicos] or trechos
    usar_vetor = embeddings is not None and all(t.vetor for t in candidatos)
    if usar_vetor:
        q = embeddings.embed_query(pergunta)
        pontuados = [(t, _cosseno(q, t.vetor)) for t in candidatos]
        minimo = 0.25 if minimo is None else minimo
    else:  # sem vetores: palavras em comum, pesando as raras (IDF) e o título
        termos = set(_normalizar(pergunta)) - IGNORAR
        docs = [(t, _normalizar(t.titulo), _normalizar(t.texto)) for t in candidatos]
        def tem(p, palavras):
            return any(w.startswith(p[:6]) for w in palavras)
        peso = {p: math.log(1 + len(docs) / (1 + sum(tem(p, ti + tx) for _, ti, tx in docs)))
                for p in termos}
        total = sum(peso.values()) or 1
        pontuados = []
        for t, ti, tx in docs:
            nota = sum(peso[p] * (1.5 if tem(p, ti) else 1.0) for p in termos if tem(p, ti + tx))
            pontuados.append((t, nota / total))
        minimo = 0.2 if minimo is None else minimo
    pontuados.sort(key=lambda x: x[1], reverse=True)
    return [(t, s) for t, s in pontuados[:k] if s >= minimo]
