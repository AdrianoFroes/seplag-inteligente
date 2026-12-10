"""Comunicação do Streamlit com o backend FastAPI (envia o token de sessão)."""
import os

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
API_URL = os.getenv("API_URL", "http://localhost:8000")


class SessaoExpirada(Exception):
    pass


def _cabecalho() -> dict:
    token = st.session_state.get("token")
    return {"Authorization": f"Bearer {token}"} if token else {}


def _tratar(r: requests.Response):
    if r.status_code == 401 and st.session_state.get("token"):
        st.session_state.clear()
        raise SessaoExpirada("Sua sessão expirou. Entre novamente.")
    if not r.ok:
        try:
            detalhe = r.json().get("detail")
        except ValueError:
            detalhe = r.text
        if isinstance(detalhe, list):  # erros de validação do FastAPI/Pydantic
            detalhe = "; ".join(str(d.get("msg", d)).replace("Value error, ", "") for d in detalhe)
        raise RuntimeError(detalhe)
    return r.json()


def get(caminho: str):
    return _tratar(requests.get(f"{API_URL}{caminho}", headers=_cabecalho(), timeout=30))


def post(caminho: str, json: dict | None = None, files: dict | None = None):
    return _tratar(requests.post(f"{API_URL}{caminho}", headers=_cabecalho(), json=json,
                                 files=files, timeout=120))
