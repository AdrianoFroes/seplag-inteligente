"""RF08/RF09 — relatório gerencial: gerar minuta, fila do gestor, revisão e publicação (perfil GESTOR)."""
from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend import relatorios as regras
from backend.db import obter_sessao
from backend.modelos import RelatorioGerencial, Usuario
from backend.permissoes import exigir_perfil

router = APIRouter(prefix="/relatorios", tags=["Relatório gerencial"])
gestor = exigir_perfil("GESTOR")


class PedidoRelatorio(BaseModel):
    inicio: Optional[date] = None
    fim: Optional[date] = None
    categorias: Optional[list[str]] = None
    situacoes: Optional[list[str]] = None


class DecisaoRelatorio(BaseModel):
    decisao: Literal["aprovar", "reprovar", "solicitar_correcao"]
    justificativa: Optional[str] = None
    texto_editado: Optional[str] = None


class PedidoReprocessar(BaseModel):
    orientacao: Optional[str] = None


def _buscar(sessao, codigo) -> RelatorioGerencial:
    rel = sessao.scalar(select(RelatorioGerencial).where(RelatorioGerencial.codigo == codigo.upper()))
    if not rel:
        raise HTTPException(404, "Relatório não encontrado")
    return rel


def _agente(sessao, evento, ctx):
    from inteligencia_artificial import recursos
    from inteligencia_artificial.agentes.coordenador import Agente, SemDadosParaRelatorio
    try:
        return Agente(sessao, recursos.obter(), ctx.get("relatorio").codigo if ctx.get("relatorio") else None) \
            .executar(evento, ctx)
    except SemDadosParaRelatorio as erro:
        sessao.rollback()
        raise HTTPException(422, str(erro))
    except regras.TransicaoRelatorioInvalida as erro:
        sessao.rollback()
        raise HTTPException(409, str(erro))


@router.post("")
def gerar(pedido: PedidoRelatorio, usuario: Usuario = Depends(gestor), sessao: Session = Depends(obter_sessao)):
    """Gera sob demanda a minuta a partir dos indicadores calculados (RF08)."""
    rel = _agente(sessao, {"tipo": "relatorio_solicitado", **pedido.model_dump()}, {"usuario_id": usuario.id})
    return regras.detalhe(rel)


@router.get("")
def listar(situacao: Optional[str] = None, usuario: Usuario = Depends(gestor),
           sessao: Session = Depends(obter_sessao)):
    consulta = select(RelatorioGerencial).order_by(RelatorioGerencial.criado_em.desc())
    if situacao:
        consulta = consulta.where(RelatorioGerencial.situacao == situacao)
    return [regras.resumo(r) for r in sessao.scalars(consulta)]


@router.get("/{codigo}")
def ver(codigo: str, usuario: Usuario = Depends(gestor), sessao: Session = Depends(obter_sessao)):
    return regras.detalhe(_buscar(sessao, codigo))


@router.post("/{codigo}/decisao")
def decidir(codigo: str, dados: DecisaoRelatorio, usuario: Usuario = Depends(gestor),
            sessao: Session = Depends(obter_sessao)):
    rel = _buscar(sessao, codigo)
    try:
        regras.decidir(sessao, rel, dados.decisao, usuario.id, dados.justificativa, dados.texto_editado)
    except regras.TransicaoRelatorioInvalida as erro:
        raise HTTPException(409, str(erro))
    except ValueError as erro:
        raise HTTPException(422, str(erro))
    sessao.commit()
    return regras.detalhe(rel)


@router.post("/{codigo}/reprocessar")
def reprocessar(codigo: str, dados: PedidoReprocessar, usuario: Usuario = Depends(gestor),
                sessao: Session = Depends(obter_sessao)):
    """Reprovado: recalcula os indicadores. Em correção: mesmos dados + orientação do gestor."""
    rel = _buscar(sessao, codigo)
    if rel.situacao not in (regras.REPROVADO, regras.EM_CORRECAO):
        raise HTTPException(409, "Só relatórios reprovados ou em correção podem ser reprocessados.")
    orientacao = dados.orientacao or (rel.historico[-1].justificativa if rel.historico else None)
    evento = {"tipo": "relatorio_reprocessamento", "orientacao": orientacao,
              "manter_dados": rel.situacao == regras.EM_CORRECAO, **(rel.filtros or {})}
    rel = _agente(sessao, evento, {"usuario_id": usuario.id, "relatorio": rel})
    return regras.detalhe(rel)
