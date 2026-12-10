"""RF08/RF09 — regras do relatório gerencial (versões, estados e decisões do gestor).

Estados: aguardando_revisao -> aprovado (publicado) | reprovado | em_correcao
         reprovado   -> aguardando_revisao  (novo processamento: recalcula os indicadores)
         em_correcao -> aguardando_revisao  (mesmos dados + orientação do gestor)
A aprovação do relatório NÃO aprova nenhuma solicitação individual (são fluxos separados).
"""
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.auditoria import registrar
from backend.modelos import HistoricoRelatorio, RelatorioGerencial

AGUARDANDO, APROVADO, REPROVADO, EM_CORRECAO = "aguardando_revisao", "aprovado", "reprovado", "em_correcao"
TRANSICOES = {AGUARDANDO: {APROVADO, REPROVADO, EM_CORRECAO}, REPROVADO: {AGUARDANDO},
              EM_CORRECAO: {AGUARDANDO}, APROVADO: set()}
DECISAO_PARA_SITUACAO = {"aprovar": APROVADO, "reprovar": REPROVADO, "solicitar_correcao": EM_CORRECAO}


class TransicaoRelatorioInvalida(Exception):
    pass


def _mudar(sessao, rel, nova, evento, responsavel_id, justificativa=None, texto=None, anterior="?"):
    anterior = rel.situacao if anterior == "?" else anterior
    if anterior is not None and nova not in TRANSICOES[anterior]:
        raise TransicaoRelatorioInvalida(f"Transição não permitida: {rel.situacao} -> {nova}")
    sessao.add(HistoricoRelatorio(relatorio=rel, evento=evento, situacao_anterior=anterior,
                                  situacao_nova=nova, responsavel_id=responsavel_id,
                                  justificativa=justificativa, versao=rel.versao, texto=texto))
    rel.situacao = nova
    registrar(sessao, f"relatorio:{evento}", rel.codigo)


def gerar_codigo(sessao: Session) -> str:
    prefixo = f"REL-{datetime.now().year}-"
    ultimo = sessao.scalar(select(func.max(RelatorioGerencial.codigo))
                           .where(RelatorioGerencial.codigo.like(prefixo + "%")))
    return f"{prefixo}{(int(ultimo.rsplit('-', 1)[1]) if ultimo else 0) + 1:04d}"


def salvar_versao(sessao, rel, usuario_id, texto, indicadores, filtros, versao_dados, verificacoes,
                  modelo, evento="gerado", orientacao=None) -> RelatorioGerencial:
    if rel is None:
        rel = RelatorioGerencial(codigo=gerar_codigo(sessao), criado_por=usuario_id, versao=1, situacao=AGUARDANDO,
                                 filtros=filtros, indicadores=indicadores, versao_dados=versao_dados,
                                 texto=texto, verificacoes=verificacoes, modelo=modelo)
        sessao.add(rel)
        sessao.flush()
        _mudar(sessao, rel, AGUARDANDO, "gerado", usuario_id, texto=texto, anterior=None)
        return rel
    if AGUARDANDO not in TRANSICOES[rel.situacao]:
        raise TransicaoRelatorioInvalida(f"Relatório {rel.situacao} não pode ser reprocessado")
    rel.versao += 1
    rel.filtros, rel.indicadores, rel.versao_dados = filtros, indicadores, versao_dados
    rel.texto, rel.verificacoes, rel.modelo = texto, verificacoes, modelo
    _mudar(sessao, rel, AGUARDANDO, evento, usuario_id, justificativa=orientacao, texto=texto)
    return rel


def decidir(sessao, rel: RelatorioGerencial, decisao: str, gestor_id: int, justificativa: str | None,
            texto_editado: str | None) -> RelatorioGerencial:
    from inteligencia_artificial.ferramentas.relatorio import conferir_numeros

    if rel.situacao != AGUARDANDO:
        raise TransicaoRelatorioInvalida("Só é possível decidir relatórios aguardando revisão.")
    if decisao != "aprovar" and not (justificativa or "").strip():
        raise ValueError("Justificativa obrigatória para reprovar ou solicitar correção.")
    if texto_editado and texto_editado.strip() != rel.texto.strip():
        rel.texto = texto_editado.strip()
        rel.versao += 1  # edição do gestor = nova versão
    if decisao == "aprovar":
        inventados = conferir_numeros(rel.texto, rel.indicadores, rel.filtros)
        if inventados and not (justificativa or "").strip():
            raise ValueError("O texto cita números que não estão nos indicadores: "
                             f"{', '.join(inventados)}. Corrija ou justifique para aprovar.")
    _mudar(sessao, rel, DECISAO_PARA_SITUACAO[decisao], decisao, gestor_id, justificativa, rel.texto)
    return rel


def resumo(rel: RelatorioGerencial) -> dict:
    return {"codigo": rel.codigo, "situacao": rel.situacao, "versao": rel.versao, "filtros": rel.filtros,
            "versao_dados": rel.versao_dados, "modelo": rel.modelo, "criado_em": rel.criado_em,
            "atualizado_em": rel.atualizado_em}


def detalhe(rel: RelatorioGerencial) -> dict:
    return {**resumo(rel), "texto": rel.texto, "indicadores": rel.indicadores,
            "verificacoes": rel.verificacoes or [],
            "historico": [{"evento": h.evento, "de": h.situacao_anterior, "para": h.situacao_nova,
                           "responsavel_id": h.responsavel_id, "justificativa": h.justificativa,
                           "versao": h.versao, "data": h.data, "texto": h.texto} for h in rel.historico]}
