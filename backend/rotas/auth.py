"""Cadastro de cidadão, login e logout."""
import re
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.auditoria import registrar
from backend.db import obter_sessao
from backend.modelos import Sessao, Usuario
from backend.permissoes import token_atual, usuario_atual
from backend.seguranca import (HORAS_SESSAO, cpf_valido, gerar_hash_senha, novo_token, senha_forte,
                               verificar_senha)

router = APIRouter(prefix="/auth", tags=["Autenticação"])

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Cadastro(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    cpf: str
    email: str
    senha: str
    confirmar_senha: str

    @model_validator(mode="after")
    def validar(self):
        self.email = self.email.strip().lower()
        self.cpf = re.sub(r"\D", "", self.cpf)
        if not EMAIL.match(self.email):
            raise ValueError("E-mail inválido.")
        if not cpf_valido(self.cpf):
            raise ValueError("CPF inválido.")
        if not senha_forte(self.senha):
            raise ValueError("A senha precisa ter ao menos 8 caracteres, com letras e números.")
        if self.senha != self.confirmar_senha:
            raise ValueError("As senhas não conferem.")
        return self


class Login(BaseModel):
    email: str
    senha: str


@router.post("/cadastro", status_code=201)
def cadastrar(dados: Cadastro, sessao: Session = Depends(obter_sessao)):
    """Somente cidadãos se cadastram. Analistas e gestores são criados pela administração."""
    existe = sessao.scalar(select(Usuario).where((Usuario.email == dados.email) | (Usuario.cpf == dados.cpf)))
    if existe:
        raise HTTPException(409, "Já existe cadastro com este e-mail ou CPF.")
    u = Usuario(nome=dados.nome.strip(), email=dados.email, cpf=dados.cpf, perfil="CIDADAO",
                senha_hash=gerar_hash_senha(dados.senha))
    sessao.add(u)
    sessao.flush()
    registrar(sessao, "usuario_cadastrado", ferramenta="auth")
    sessao.commit()
    return {"id": u.id, "nome": u.nome, "perfil": u.perfil}


@router.post("/login")
def entrar(dados: Login, sessao: Session = Depends(obter_sessao)):
    u = sessao.scalar(select(Usuario).where(Usuario.email == dados.email.strip().lower()))
    if not u or not u.ativo or not verificar_senha(dados.senha, u.senha_hash):
        registrar(sessao, "login_recusado", ferramenta="auth", sucesso=False)
        sessao.commit()
        raise HTTPException(401, "E-mail ou senha incorretos.")  # mensagem genérica de propósito
    token, token_hash = novo_token()
    sessao.add(Sessao(usuario_id=u.id, token_hash=token_hash,
                      expira_em=datetime.now() + timedelta(hours=HORAS_SESSAO)))
    registrar(sessao, "login", ferramenta="auth")
    sessao.commit()
    return {"token": token, "usuario": {"id": u.id, "nome": u.nome, "perfil": u.perfil}}


@router.post("/logout")
def sair(s: Sessao = Depends(token_atual), sessao: Session = Depends(obter_sessao)):
    s = sessao.merge(s)
    s.encerrada = True
    sessao.commit()
    return {"ok": True}


@router.get("/eu")
def eu(usuario: Usuario = Depends(usuario_atual)):
    return {"id": usuario.id, "nome": usuario.nome, "perfil": usuario.perfil, "email": usuario.email}
