"""RF08 + RF09 — minuta do relatório gerencial e revisão do gestor (modelo simulado, sem rede)."""
import pytest
from fastapi.testclient import TestClient


class LLMRelatorio:
    model_name = "modelo-falso"

    def __init__(self):
        self.texto, self.recebido = "## Resumo\nForam {total} solicitações; houve alta de 37%.", None

    def invoke(self, mensagens):
        self.recebido = mensagens
        total = self.total
        class R:  # noqa: N801
            content = self.texto.format(total=total)
        return R()


@pytest.fixture(scope="module")
def cliente():
    from backend.criar_banco import criar
    from backend.db import Base, engine
    from backend.main import app
    Base.metadata.drop_all(engine)
    criar()
    yield TestClient(app)
    Base.metadata.drop_all(engine)


@pytest.fixture
def llm(monkeypatch):
    from inteligencia_artificial import recursos
    estado = {"llm": None}
    monkeypatch.setattr(recursos, "obter", lambda: {"trechos": [], "emb": None, "llm": estado["llm"]})
    return estado


def _h(c, email):
    return {"Authorization": "Bearer " + c.post("/auth/login", json={"email": email, "senha": "Seplag2026"}).json()["token"]}


def test_sem_dados_nao_gera(cliente, llm):
    r = cliente.post("/relatorios", headers=_h(cliente, "beatriz@exemplo.com"), json={})
    assert r.status_code == 422


def test_so_gestor(cliente, llm):
    assert cliente.post("/relatorios", headers=_h(cliente, "carlos@exemplo.com"), json={}).status_code == 403


def test_minuta_padrao_sem_modelo(cliente, llm):
    from banco.gerar_dados import gerar
    gerar(qtd_usuarios=20, qtd_solicitacoes=40)
    r = cliente.post("/relatorios", headers=_h(cliente, "beatriz@exemplo.com"),
                     json={"inicio": "2026-07-01", "fim": "2026-12-31"}).json()
    assert r["codigo"].startswith("REL-") and r["situacao"] == "aguardando_revisao" and r["versao"] == 1
    assert "## Resumo" in r["texto"] and "40 solicitações" in r["texto"]
    assert r["verificacoes"][0]["resultado"] == "ok"  # nenhum número inventado
    assert r["filtros"]["inicio"] == "2026-07-01" and r["versao_dados"]
    assert r["historico"][0]["evento"] == "gerado"


def test_numero_inventado_bloqueia_aprovacao_ate_corrigir(cliente, llm):
    falso = LLMRelatorio()
    falso.total = 40
    llm["llm"] = falso
    gestora = _h(cliente, "beatriz@exemplo.com")
    r = cliente.post("/relatorios", headers=gestora, json={"inicio": "2026-07-01", "fim": "2026-12-31"}).json()
    assert "37" in r["verificacoes"][0]["descricao"] and r["modelo"].startswith("modelo-falso")
    enviado = str(falso.recebido)
    assert "@exemplo.com" not in enviado and "Ana" not in enviado  # só números agregados

    c = r["codigo"]
    assert cliente.post(f"/relatorios/{c}/decisao", headers=gestora, json={"decisao": "aprovar"}).status_code == 422
    r = cliente.post(f"/relatorios/{c}/decisao", headers=gestora, json={
        "decisao": "aprovar", "texto_editado": "## Resumo\nForam 40 solicitações."}).json()
    assert r["situacao"] == "aprovado" and r["versao"] == 2
    ultimo = r["historico"][-1]
    assert ultimo["evento"] == "aprovar" and ultimo["responsavel_id"] and ultimo["versao"] == 2
    # aprovado não muda mais
    assert cliente.post(f"/relatorios/{c}/decisao", headers=gestora,
                        json={"decisao": "reprovar", "justificativa": "x"}).status_code == 409


def test_reprovar_impede_publicacao_e_permite_novo_processamento(cliente, llm):
    gestora = _h(cliente, "beatriz@exemplo.com")
    c = cliente.post("/relatorios", headers=gestora, json={}).json()["codigo"]
    assert cliente.post(f"/relatorios/{c}/decisao", headers=gestora, json={"decisao": "reprovar"}).status_code == 422
    r = cliente.post(f"/relatorios/{c}/decisao", headers=gestora,
                     json={"decisao": "reprovar", "justificativa": "Período errado"}).json()
    assert r["situacao"] == "reprovado"
    assert c not in [x["codigo"] for x in cliente.get("/relatorios?situacao=aprovado", headers=gestora).json()]
    r = cliente.post(f"/relatorios/{c}/reprocessar", headers=gestora, json={}).json()
    assert r["situacao"] == "aguardando_revisao" and r["versao"] == 2
    assert [h["evento"] for h in r["historico"]] == ["gerado", "reprovar", "reprocessado"]


def test_correcao_mantem_dados_e_usa_orientacao(cliente, llm):
    falso = LLMRelatorio()
    falso.total, falso.texto = 40, "## Resumo\nTexto com {total}."
    llm["llm"] = falso
    gestora = _h(cliente, "beatriz@exemplo.com")
    r = cliente.post("/relatorios", headers=gestora, json={}).json()
    c, dados = r["codigo"], r["versao_dados"]
    cliente.post(f"/relatorios/{c}/decisao", headers=gestora,
                 json={"decisao": "solicitar_correcao", "justificativa": "Detalhe as pendências"})
    r = cliente.post(f"/relatorios/{c}/reprocessar", headers=gestora, json={}).json()
    assert r["versao_dados"] == dados and "Detalhe as pendências" in str(falso.recebido)


def test_aprovar_relatorio_nao_aprova_solicitacoes(cliente, llm):
    from sqlalchemy import func, select

    from backend.db import SessionLocal
    from backend.modelos import Solicitacao
    with SessionLocal() as s:
        antes = dict(s.execute(select(Solicitacao.situacao, func.count()).group_by(Solicitacao.situacao)).all())
    gestora = _h(cliente, "beatriz@exemplo.com")
    c = cliente.post("/relatorios", headers=gestora, json={}).json()["codigo"]
    cliente.post(f"/relatorios/{c}/decisao", headers=gestora, json={"decisao": "aprovar"})
    with SessionLocal() as s:
        depois = dict(s.execute(select(Solicitacao.situacao, func.count()).group_by(Solicitacao.situacao)).all())
    assert antes == depois
