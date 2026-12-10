"""Cria as tabelas e as contas iniciais. Rodar: python -m backend.criar_banco

Contas de demonstração (dados fictícios) — troque as senhas antes de qualquer apresentação pública:
    ana@exemplo.com      Cidadão   Seplag2026
    pedro@exemplo.com    Cidadão   Seplag2026
    carlos@exemplo.com   Analista  Seplag2026
    beatriz@exemplo.com  Gestor    Seplag2026
Analistas e gestores só são criados por aqui (não há autocadastro para esses perfis).
"""
from sqlalchemy import select, text

from backend import modelos  # noqa: F401 — registra as tabelas
from backend.db import EH_POSTGRES, Base, SessionLocal, engine
from backend.modelos import Usuario
from backend.seguranca import gerar_hash_senha

SENHA_DEMO = "Seplag2026"
CONTAS_INICIAIS = [
    ("Ana Ribeiro", "ana@exemplo.com", "52998224725", "CIDADAO"),
    ("Pedro Almeida", "pedro@exemplo.com", "11144477735", "CIDADAO"),
    ("Carlos Mendes", "carlos@exemplo.com", None, "ANALISTA"),
    ("Beatriz Lima", "beatriz@exemplo.com", None, "GESTOR"),
]


def criar():
    if EH_POSTGRES:
        with engine.begin() as conexao:
            for nome in ("operacional", "auditoria", "conhecimento"):
                conexao.execute(text(f"CREATE SCHEMA IF NOT EXISTS {nome}"))
            conexao.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(engine)

    with SessionLocal() as sessao:
        if not sessao.scalar(select(Usuario).limit(1)):
            hash_demo = gerar_hash_senha(SENHA_DEMO)
            sessao.add_all(Usuario(nome=n, email=e, cpf=c, perfil=p, senha_hash=hash_demo)
                           for n, e, c, p in CONTAS_INICIAIS)
            sessao.commit()
    print("Banco pronto.")


if __name__ == "__main__":
    criar()
