"""RF07 — indicadores para o dashboard (perfil GESTOR)."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend import indicadores
from backend.db import obter_sessao
from backend.modelos import Usuario
from backend.permissoes import exigir_perfil

router = APIRouter(prefix="/gestao", tags=["Gestão"])


@router.get("/indicadores")
def obter_indicadores(inicio: date | None = None, fim: date | None = None,
                      categoria: list[str] | None = Query(None),
                      situacao: list[str] | None = Query(None),
                      usuario: Usuario = Depends(exigir_perfil("GESTOR")),
                      sessao: Session = Depends(obter_sessao)):
    return indicadores.calcular(sessao, inicio, fim, categoria, situacao)


# ---- painel público (transparência): só números agregados, sem dados pessoais ----
router_publico = APIRouter(prefix="/publico", tags=["Transparência"])


@router_publico.get("/indicadores")
def indicadores_publicos(sessao: Session = Depends(obter_sessao)):
    r = indicadores.calcular(sessao)
    k = r["kpis"]
    return {
        "kpis": {c: k[c] for c in ("total", "respondidas", "taxa_resposta_pct", "tempo_medio_dias")},
        "tabelas": {c: r["tabelas"][c] for c in ("por_servico", "por_situacao", "evolucao_mensal")},
    }
