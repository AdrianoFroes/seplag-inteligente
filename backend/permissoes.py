"""Identificação do usuário pelo token de sessão e controle de acesso por perfil.

O frontend envia `Authorization: Bearer <token>` recebido no login.
As permissões são sempre verificadas aqui no backend, não só no frontend.
"""
from datetime import datetime

from fastapi import Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db import obter_sessao
from backend.modelos import Sessao, Usuario
from backend.seguranca import hash_token


def token_atual(authorization: str = Header(None), sessao: Session = Depends(obter_sessao)) -> Sessao:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Faça login para continuar.")
    token = authorization.split(" ", 1)[1].strip()
    s = sessao.scalar(select(Sessao).where(Sessao.token_hash == hash_token(token)))
    if not s or s.encerrada or s.expira_em < datetime.now():
        raise HTTPException(401, "Sessão expirada. Faça login novamente.")
    return s


def usuario_atual(s: Sessao = Depends(token_atual), sessao: Session = Depends(obter_sessao)) -> Usuario:
    usuario = sessao.get(Usuario, s.usuario_id)
    if not usuario or not usuario.ativo:
        raise HTTPException(401, "Usuário inativo.")
    return usuario


def exigir_perfil(*perfis: str):
    def verificar(usuario: Usuario = Depends(usuario_atual)) -> Usuario:
        if usuario.perfil not in perfis:
            raise HTTPException(403, "Acesso não permitido para este perfil")
        return usuario
    return verificar
