"""API da SEPLAG Inteligente. Rodar: uvicorn backend.main:app --reload"""
from fastapi import FastAPI

from backend.config import SERVICOS
from backend.criar_banco import criar
from backend.rotas import analise, auth, chat, gestao, relatorios, solicitacoes

criar()  # cria tabelas novas que ainda não existam (não apaga nada)

app = FastAPI(title="SEPLAG Inteligente", version="0.2.0")
app.include_router(auth.router)
app.include_router(solicitacoes.router)
app.include_router(analise.router)
app.include_router(chat.router)
app.include_router(gestao.router)
app.include_router(gestao.router_publico)
app.include_router(relatorios.router)


@app.get("/saude")
def saude():
    return {"status": "ok"}


@app.get("/servicos")
def servicos():
    return SERVICOS
