"""Embeddings (Sentence Transformers) + PostgreSQL/pgvector: indexação e recuperação (RF05).

Esboço inicial — testar com o banco no ar (docker compose up -d).
"""
from functools import lru_cache

from sqlalchemy import text

from backend.config import EMBEDDING_MODEL
from backend.db import engine
from inteligencia_artificial.rag.chunking import Chunk

DIMENSAO = 384  # paraphrase-multilingual-MiniLM-L12-v2

SQL_TABELAS = f"""
CREATE TABLE IF NOT EXISTS conhecimento.documentos (
    id            TEXT PRIMARY KEY,          -- ex.: DOC001 (catalogo_documental.csv)
    titulo        TEXT NOT NULL,
    orgao         TEXT,
    tipo          TEXT,
    url           TEXT,
    versao        TEXT,
    vigencia      TEXT,
    servicos      TEXT[],                    -- ex.: {{SEP01}}
    concurso      TEXT,                      -- filtro por concurso (CON001...)
    autorizado    BOOLEAN DEFAULT TRUE       -- FALSE = não pode ser recuperado
);
CREATE TABLE IF NOT EXISTS conhecimento.chunks (
    id            BIGSERIAL PRIMARY KEY,
    documento_id  TEXT REFERENCES conhecimento.documentos(id),
    versao        TEXT,
    pagina        INT,
    ordem         INT,
    texto         TEXT NOT NULL,
    hash          TEXT UNIQUE,               -- evita indexação duplicada
    embedding     vector({DIMENSAO})
);
"""


@lru_cache
def modelo():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(EMBEDDING_MODEL)


def criar_tabelas() -> None:
    with engine.begin() as c:
        c.execute(text("CREATE SCHEMA IF NOT EXISTS conhecimento"))
        c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        c.execute(text(SQL_TABELAS))


def indexar(chunks: list[Chunk]) -> int:
    vetores = modelo().encode([c.texto for c in chunks], normalize_embeddings=True)
    inseridos = 0
    with engine.begin() as c:
        for chunk, vetor in zip(chunks, vetores):
            r = c.execute(text("""
                INSERT INTO conhecimento.chunks (documento_id, versao, pagina, ordem, texto, hash, embedding)
                VALUES (:doc, :versao, :pagina, :ordem, :texto, :hash, :emb)
                ON CONFLICT (hash) DO NOTHING
            """), {"doc": chunk.documento_id, "versao": chunk.versao, "pagina": chunk.pagina,
                   "ordem": chunk.ordem, "texto": chunk.texto, "hash": chunk.hash,
                   "emb": str(vetor.tolist())})
            inseridos += r.rowcount
    return inseridos


def buscar(pergunta: str, k: int = 5, servico: str | None = None,
           concurso: str | None = None, distancia_maxima: float = 0.6) -> list[dict]:
    """Retorna os trechos mais próximos; lista vazia = sem evidência (encaminhar à revisão)."""
    vetor = modelo().encode(pergunta, normalize_embeddings=True)
    filtros = ["d.autorizado"]
    params = {"emb": str(vetor.tolist()), "k": k, "dmax": distancia_maxima}
    if servico:
        filtros.append(":servico = ANY(d.servicos)")
        params["servico"] = servico
    if concurso:
        filtros.append("d.concurso = :concurso")
        params["concurso"] = concurso
    sql = f"""
        SELECT c.texto, c.pagina, d.id AS documento_id, d.titulo, d.versao,
               c.embedding <=> CAST(:emb AS vector) AS distancia
        FROM conhecimento.chunks c JOIN conhecimento.documentos d ON d.id = c.documento_id
        WHERE {' AND '.join(filtros)}
        ORDER BY distancia LIMIT :k
    """
    with engine.connect() as c:
        linhas = c.execute(text(sql), params).mappings().all()
    return [dict(l) for l in linhas if l["distancia"] <= distancia_maxima]
