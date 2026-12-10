"""Conexão com o banco via SQLAlchemy.

Se o .env apontar para PostgreSQL mas o driver (psycopg2) não estiver instalado,
usa SQLite local e avisa — assim o projeto roda mesmo sem Docker.
"""
import importlib.util
import logging

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.config import DATABASE_URL

SQLITE_LOCAL = "sqlite:///./seplag_dev.db"

url = DATABASE_URL
if url.startswith("postgresql") and importlib.util.find_spec("psycopg2") is None:
    logging.warning("psycopg2 não instalado: usando SQLite local (%s). "
                    "Para usar PostgreSQL: pip install psycopg2-binary e docker compose up -d", SQLITE_LOCAL)
    print("[AVISO] PostgreSQL indisponível (psycopg2 não instalado) — usando SQLite local: seplag_dev.db")
    url = SQLITE_LOCAL

EH_POSTGRES = url.startswith("postgresql")
URL_EM_USO = url

engine = create_engine(url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def schema(nome: str) -> str | None:
    """No PostgreSQL usa schemas separados; no SQLite ignora."""
    return nome if EH_POSTGRES else None


def obter_sessao():
    sessao = SessionLocal()
    try:
        yield sessao
    finally:
        sessao.close()
