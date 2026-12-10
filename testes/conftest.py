import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

# Testes usam SQLite temporário, sem depender do Docker
os.environ["DATABASE_URL"] = "sqlite:///./teste_seplag.db"
os.environ["PASTA_ARMAZENAMENTO"] = "armazenamento/teste"
