"""Indicadores calculados sobre os dados fictícios: totais precisam fechar entre si."""
import pytest

from backend.estados import TRANSICOES, Estado


@pytest.fixture(scope="module")
def resultado():
    from backend.db import Base, SessionLocal, engine
    from backend import indicadores
    from banco.gerar_dados import gerar

    Base.metadata.drop_all(engine)
    gerar(qtd_usuarios=40, qtd_solicitacoes=200, limpar=True)
    with SessionLocal() as s:
        completo = indicadores.calcular(s)
        so_sep01 = indicadores.calcular(s, categorias=["SEP01"])
        historico = s.execute(__import__("sqlalchemy").text(
            "select estado_anterior, estado_novo from historico_estados")).all()
    yield completo, so_sep01, historico
    Base.metadata.drop_all(engine)


def test_totais_fecham(resultado):
    r, _, _ = resultado
    t = r["tabelas"]
    assert r["kpis"]["total"] == 200
    assert sum(x["solicitacoes"] for x in t["por_servico"]) == 200
    assert sum(x["solicitacoes"] for x in t["por_situacao"]) == 200
    assert sum(x["registradas"] for x in t["evolucao_mensal"]) == 200
    assert round(sum(x["percentual"] for x in t["por_situacao"])) == 100


def test_cinco_tabelas(resultado):
    assert len(resultado[0]["tabelas"]) == 5


def test_respondidas_coincidem(resultado):
    r, _, _ = resultado
    assert sum(x["respondidas"] for x in r["tabelas"]["tempo_por_servico"]) == r["kpis"]["respondidas"]
    aprov = sum(x["Aprovações"] for x in r["tabelas"]["decisoes_por_servico"])
    assert aprov == r["kpis"]["respondidas"]  # toda resposta passou por aprovação humana


def test_filtro_por_categoria(resultado):
    _, sep01, _ = resultado
    assert [x["servico"] for x in sep01["tabelas"]["por_servico"]] == ["Concursos públicos"]


def test_dados_ficticios_so_usam_transicoes_validas(resultado):
    for anterior, novo in resultado[2]:
        assert Estado(novo) in TRANSICOES[Estado(anterior)]
