"""Registro das ferramentas do agente (RF11).

Cada ferramenta tem: nome, descrição, contrato de ENTRADA e de SAÍDA (Pydantic), a função e as
tarefas em que pode ser usada. O agente só chama ferramentas permitidas para a tarefa atual.
Dados sensíveis do contexto (sessão do banco, usuário logado, solicitação) NÃO fazem parte da
entrada: são injetados pela aplicação. Assim, nem o modelo de linguagem consegue pedir dados de
outro usuário.
"""
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Callable, Optional

from pydantic import BaseModel, Field


# ======================= contratos =======================
class EntradaExtrair(BaseModel):
    textos: list[tuple[str, str]] = Field(description="Pares (origem, texto)")
    estruturados: list[tuple[str, dict]] = Field(default_factory=list, description="Pares (origem, dados)")
    categoria: str
    concurso: Optional[str] = None


class SaidaExtrair(BaseModel):
    campos: dict[str, dict]
    categoria_sugerida: Optional[str]
    pontuacao_classificacao: dict[str, int]


class EntradaDuplicidade(BaseModel):
    dias: int = 30


class SaidaDuplicidade(BaseModel):
    duplicados: list[str]


class EntradaValidar(BaseModel):
    categoria: str
    extracao: SaidaExtrair
    erros_leitura: list[str] = Field(default_factory=list)
    duplicados: list[str] = Field(default_factory=list)


class SaidaValidar(BaseModel):
    verificacoes: list[dict]
    pendencias: list[str]


class EntradaBuscar(BaseModel):
    consulta: str = Field(description="Pergunta ou assunto a procurar nos documentos oficiais")
    servico: Optional[str] = Field(None, description="Código do serviço SEP01..SEP10, se souber")
    k: int = Field(3, ge=1, le=6)


class TrechoSaida(BaseModel):
    documento_id: str
    titulo: str
    url: str
    texto: str
    relevancia: float


class SaidaBuscar(BaseModel):
    trechos: list[TrechoSaida]


class EntradaMinuta(BaseModel):
    servico: str
    pendencias: list[str]
    trechos: list[TrechoSaida]
    campos_presentes: list[str]


class SaidaMinuta(BaseModel):
    texto: str
    modelo: Optional[str]


class EntradaConsultarProtocolo(BaseModel):
    numero: Optional[str] = Field(None, description="Protocolo SEP-AAAA-NNNN; vazio = os mais recentes")


class SaidaConsultarProtocolo(BaseModel):
    protocolos: list[dict]


class EntradaIndicadores(BaseModel):
    inicio: Optional[date] = None
    fim: Optional[date] = None
    categorias: Optional[list[str]] = None
    situacoes: Optional[list[str]] = None


class SaidaIndicadores(BaseModel):
    kpis: dict
    tabelas: dict
    filtros: Optional[dict] = None
    notas: Optional[str] = None


class EntradaRedigirRelatorio(BaseModel):
    indicadores: dict = Field(description="kpis + tabelas calculados por código")
    filtros: dict
    versao_dados: str
    orientacao: Optional[str] = Field(None, description="Orientação do gestor para nova versão")


class SaidaRedigirRelatorio(BaseModel):
    texto: str
    modelo: Optional[str]


class EntradaConferirNumeros(BaseModel):
    texto: str
    indicadores: dict
    filtros: dict


class SaidaConferirNumeros(BaseModel):
    numeros_nao_encontrados: list[str]


class EntradaEncaminharRelatorio(BaseModel):
    texto: str
    indicadores: dict
    filtros: dict
    versao_dados: str
    verificacoes: list[dict] = Field(default_factory=list)
    modelo: Optional[str] = None


class EntradaEncaminhar(BaseModel):
    dicionario: dict


class SaidaSituacao(BaseModel):
    situacao: str


class EntradaExcecao(BaseModel):
    motivo: str


# ======================= implementações =======================
def _extrair(e: EntradaExtrair, ctx) -> SaidaExtrair:
    from inteligencia_artificial.ferramentas.extracao import extrair
    return SaidaExtrair(**extrair(e.textos, e.estruturados, e.categoria, e.concurso))


def _duplicidade(e: EntradaDuplicidade, ctx) -> SaidaDuplicidade:
    from sqlalchemy import select

    from backend.modelos import Solicitacao
    from backend.processamento import ABERTOS
    sol, sessao = ctx["solicitacao"], ctx["sessao"]
    consulta = select(Solicitacao.protocolo).where(
        Solicitacao.solicitante_id == sol.solicitante_id, Solicitacao.categoria == sol.categoria,
        Solicitacao.id != sol.id, Solicitacao.situacao.in_(ABERTOS),
        Solicitacao.criado_em >= datetime.now() - timedelta(days=e.dias))
    return SaidaDuplicidade(duplicados=list(sessao.scalars(consulta)))


def _validar(e: EntradaValidar, ctx) -> SaidaValidar:
    from inteligencia_artificial.ferramentas.validacao import validar
    v, p = validar(e.categoria, e.extracao.model_dump(), e.erros_leitura, e.duplicados)
    return SaidaValidar(verificacoes=v, pendencias=p)


def _buscar(e: EntradaBuscar, ctx) -> SaidaBuscar:
    from inteligencia_artificial.guardrails.protecao import mascarar_dados
    from inteligencia_artificial.rag.indice import buscar
    rec = ctx["recursos"]
    achados = buscar(mascarar_dados(e.consulta)[:1500], rec["trechos"], servico=e.servico,
                     embeddings=rec.get("emb"), k=e.k)
    return SaidaBuscar(trechos=[TrechoSaida(documento_id=t.documento_id, titulo=t.titulo, url=t.url,
                                            texto=t.texto, relevancia=round(s, 3)) for t, s in achados])


def _minuta(e: EntradaMinuta, ctx) -> SaidaMinuta:
    from inteligencia_artificial.ferramentas.minuta import redigir
    from inteligencia_artificial.rag.indice import Trecho
    achados = [(Trecho(t.documento_id, t.titulo, t.url, [], "", 0, t.texto), t.relevancia) for t in e.trechos]
    texto, modelo = redigir(e.servico, e.pendencias, achados, e.campos_presentes, llm=ctx["recursos"].get("llm"))
    return SaidaMinuta(texto=texto, modelo=modelo)


def _consultar_protocolo(e: EntradaConsultarProtocolo, ctx) -> SaidaConsultarProtocolo:
    from sqlalchemy import select

    from backend.modelos import Solicitacao
    consulta = select(Solicitacao).where(Solicitacao.solicitante_id == ctx["usuario_id"])  # isolamento
    if e.numero:
        consulta = consulta.where(Solicitacao.protocolo == e.numero.strip().upper())
    itens = []
    for s in ctx["sessao"].scalars(consulta.order_by(Solicitacao.criado_em.desc()).limit(5)):
        itens.append({"protocolo": s.protocolo, "servico": s.categoria, "situacao": s.situacao,
                      "registrado_em": s.criado_em.strftime("%d/%m/%Y"),
                      "resposta_aprovada": s.resposta_publica})  # só o que já foi aprovado
    return SaidaConsultarProtocolo(protocolos=itens)


def _indicadores(e: EntradaIndicadores, ctx) -> SaidaIndicadores:
    from backend.indicadores import calcular
    r = calcular(ctx["sessao"], e.inicio, e.fim, e.categorias, e.situacoes)
    return SaidaIndicadores(kpis=r["kpis"], tabelas=r["tabelas"], filtros=r.get("filtros"), notas=r.get("notas"))


def _redigir_relatorio(e: EntradaRedigirRelatorio, ctx) -> SaidaRedigirRelatorio:
    from inteligencia_artificial.ferramentas.relatorio import redigir
    texto, modelo = redigir(e.indicadores, e.filtros, e.versao_dados, e.orientacao, llm=ctx["recursos"].get("llm"))
    return SaidaRedigirRelatorio(texto=texto, modelo=modelo)


def _conferir_numeros(e: EntradaConferirNumeros, ctx) -> SaidaConferirNumeros:
    from inteligencia_artificial.ferramentas.relatorio import conferir_numeros
    return SaidaConferirNumeros(numeros_nao_encontrados=conferir_numeros(e.texto, e.indicadores, e.filtros))


def _encaminhar_relatorio(e: EntradaEncaminharRelatorio, ctx) -> SaidaSituacao:
    """A APLICAÇÃO grava a nova versão e coloca na fila do gestor."""
    from backend.relatorios import salvar_versao
    rel = salvar_versao(ctx["sessao"], ctx.get("relatorio"), ctx["usuario_id"], e.texto, e.indicadores,
                        e.filtros, e.versao_dados, e.verificacoes, e.modelo, ctx.get("evento", "gerado"),
                        ctx.get("orientacao"))
    ctx["relatorio"] = rel
    return SaidaSituacao(situacao=rel.situacao)


def _encaminhar(e: EntradaEncaminhar, ctx) -> SaidaSituacao:
    """A APLICAÇÃO valida o dicionário e muda o estado; o agente só pede o encaminhamento."""
    from backend.estados import Estado
    from backend.schemas import DicionarioResposta
    from backend.servicos import mudar_estado
    sol = ctx["solicitacao"]
    dic = DicionarioResposta(**e.dicionario)
    dic.situacao = Estado.AGUARDANDO_REVISAO
    sol.dicionario = dic.model_dump(mode="json")
    mudar_estado(ctx["sessao"], sol, Estado.AGUARDANDO_REVISAO)
    return SaidaSituacao(situacao=sol.situacao)


def _excecao(e: EntradaExcecao, ctx) -> SaidaSituacao:
    from backend.estados import Estado
    from backend.servicos import mudar_estado
    sol = ctx["solicitacao"]
    if sol.situacao == Estado.EM_PROCESSAMENTO.value:
        mudar_estado(ctx["sessao"], sol, Estado.ERRO_PROCESSAMENTO, justificativa=e.motivo[:300])
    return SaidaSituacao(situacao=sol.situacao)


# ======================= registro =======================
@dataclass
class Ferramenta:
    nome: str
    descricao: str
    entrada: type[BaseModel]
    saida: type[BaseModel]
    funcao: Callable
    tarefas: set[str] = field(default_factory=set)
    transitoria: tuple = (TimeoutError, ConnectionError)  # erros que valem nova tentativa


FERRAMENTAS = {f.nome: f for f in [
    Ferramenta("extrair_dados", "Extrai e normaliza campos do texto e dos anexos, com a origem de cada um.",
               EntradaExtrair, SaidaExtrair, _extrair, {"processar_solicitacao"}),
    Ferramenta("verificar_duplicidade", "Lista pedidos em aberto do mesmo cidadão e serviço.",
               EntradaDuplicidade, SaidaDuplicidade, _duplicidade, {"processar_solicitacao"}),
    Ferramenta("validar_regras", "Aplica as regras de negócio: obrigatórios, classificação, leitura e duplicidade.",
               EntradaValidar, SaidaValidar, _validar, {"processar_solicitacao"}),
    Ferramenta("buscar_acervo", "Procura trechos nos documentos oficiais da SEPLAG-MT (RAG).",
               EntradaBuscar, SaidaBuscar, _buscar, {"processar_solicitacao", "atender_chat"}),
    Ferramenta("redigir_minuta", "Redige a minuta de resposta com base nos trechos (não decide).",
               EntradaMinuta, SaidaMinuta, _minuta, {"processar_solicitacao"}),
    Ferramenta("consultar_protocolo", "Consulta a situação dos protocolos do próprio cidadão logado.",
               EntradaConsultarProtocolo, SaidaConsultarProtocolo, _consultar_protocolo, {"atender_chat"}),
    Ferramenta("calcular_indicadores", "Calcula os indicadores do dashboard por código (SQL + Pandas).",
               EntradaIndicadores, SaidaIndicadores, _indicadores, {"calcular_indicadores", "gerar_relatorio"}),
    Ferramenta("redigir_relatorio", "Redige a minuta do relatório gerencial só com os indicadores calculados.",
               EntradaRedigirRelatorio, SaidaRedigirRelatorio, _redigir_relatorio, {"gerar_relatorio"}),
    Ferramenta("conferir_numeros", "Lista números citados no texto que não existem nos indicadores.",
               EntradaConferirNumeros, SaidaConferirNumeros, _conferir_numeros, {"gerar_relatorio"}),
    Ferramenta("encaminhar_relatorio", "Grava a versão da minuta e coloca na fila de revisão do gestor.",
               EntradaEncaminharRelatorio, SaidaSituacao, _encaminhar_relatorio, {"gerar_relatorio"}),
    Ferramenta("encaminhar_revisao", "Grava o dicionário validado e encaminha ao analista.",
               EntradaEncaminhar, SaidaSituacao, _encaminhar, {"processar_solicitacao"}),
    Ferramenta("registrar_excecao", "Marca erro de processamento e devolve o caso ao responsável humano.",
               EntradaExcecao, SaidaSituacao, _excecao, {"processar_solicitacao"}),
]}
