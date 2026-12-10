"""Configurações lidas do arquivo .env (nunca coloque segredos no código)."""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./seplag_dev.db")
N8N_WEBHOOK_CHATBOT = os.getenv("N8N_WEBHOOK_CHATBOT", "")
PASTA_ARMAZENAMENTO = RAIZ / os.getenv("PASTA_ARMAZENAMENTO", "armazenamento/documentos_originais")
TAMANHO_MAXIMO_MB = int(os.getenv("TAMANHO_MAXIMO_MB", "20"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

SERVICOS = {
    "SEP01": "Concursos públicos",
    "SEP02": "Posse em cargo público",
    "SEP03": "Remuneração",
    "SEP04": "Holerite",
    "SEP05": "Rendimentos",
    "SEP06": "Progressão funcional",
    "SEP07": "Licenças",
    "SEP08": "Consignação",
    "SEP09": "Atualização cadastral",
    "SEP10": "Andamento de requerimentos",
}

PERFIS = ("CIDADAO", "ANALISTA", "GESTOR")
