"""RF03 + RF10: extração, validação, minuta e encaminhamento (sem rede)."""
import pytest
from fastapi.testclient import TestClient

from inteligencia_artificial.ferramentas.extracao import classificar, extrair
from inteligencia_artificial.ferramentas.validacao import validar


# ---------- ferramentas isoladas ----------
def test_extrai_campos_com_origem():
    r = extrair([("descrição", "Sou servidor, matrícula 123.456-7, quero o holerite de março de 2026.")])
    assert r["campos"]["matricula"] == {"valor": "1234567", "origem": "descrição"}
    assert r["campos"]["mes_referencia"]["valor"] == "03/2026"
    assert r["categoria_sugerida"] == "SEP04"


def test_dados_estruturados_tem_prioridade():
    r = extrair([("descrição", "matrícula 999999")], [("dados.json", {"Matrícula": "111222"})])
    assert r["campos"]["matricula"] == {"valor": "111222", "origem": "dados.json"}


def test_nao_inventa_dado_ausente():
    r = extrair([("descrição", "Quero tirar licença")])
    assert "matricula" not in r["campos"] and "tipo_licenca" not in r["campos"]


def test_ano_ambiguo_nao_e_escolhido():
    r = extrair([("descrição", "Cédula C de 2024 ou 2025?")])
    assert "ano_calendario" not in r["campos"]


def test_validacao_aponta_ausencias_e_classificacao_divergente():
    ext = extrair([("descrição", "Preciso do meu holerite, matrícula 445566")])
    verificacoes, pendencias = validar("SEP07", ext, ["foto.png: erro"], ["SEP-2026-0001"])
    assert "Informe o tipo de licença (prêmio, saúde, família, qualificação etc.)." in pendencias
    textos = " | ".join(v["descricao"] for v in verificacoes)
    assert "parece tratar de SEP04" in textos and "duplicidade" in textos and "Falha de leitura" in textos


def test_classificar_texto_sem_pistas():
    assert classificar("bom dia")[0] is None


# ---------- fluxo completo pela API ----------
class LLMFalso:
    model_name = "modelo-falso"

    def __init__(self, falhar=False):
        self.falhar, self.mensagens = falhar, None

    def invoke(self, mensagens):
        if self.falhar:
            raise TimeoutError("modelo fora do ar")
        self.mensagens = mensagens
        class R:  # noqa: N801
            content = "Minuta simulada [DOC007]"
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
    from inteligencia_artificial.rag.indice import gerar_trechos
    falso = LLMFalso()
    monkeypatch.setattr(recursos, "obter", lambda: {"trechos": gerar_trechos(), "emb": None, "llm": falso})
    return falso


def _login(c, email):
    return {"Authorization": "Bearer " + c.post("/auth/login", json={"email": email, "senha": "Seplag2026"}).json()["token"]}


def test_pedido_completo_vira_minuta_para_revisao(cliente, llm):
    ana, carlos = _login(cliente, "ana@exemplo.com"), _login(cliente, "carlos@exemplo.com")
    p = cliente.post("/solicitacoes", headers=ana, json={
        "categoria": "SEP07", "descricao": "Matrícula 778899, CPF 529.982.247-25. Quero agendar minha licença-prêmio."
    }).json()["protocolo"]
    assert cliente.post(f"/solicitacoes/{p}/enviar", headers=ana).json()["situacao"] == "aguardando_revisao"
    dic = cliente.get(f"/analise/{p}", headers=carlos).json()["dicionario"]
    assert dic["pendencias"] == [] and dic["resultado_proposto"] == "orientar_com_base_no_acervo"
    assert dic["minuta_resposta"] == "Minuta simulada [DOC007]"
    assert any(f["documento_id"] == "DOC007" for f in dic["fontes"])
    assert "529.982.247-25" not in str(llm.mensagens) and "778899" not in str(llm.mensagens)  # minimização
    # o cidadão ainda não vê nada
    assert cliente.get(f"/solicitacoes/{p}", headers=ana).json()["resposta_publica"] is None


def test_complementacao_e_reprocessamento(cliente, llm):
    ana, carlos = _login(cliente, "ana@exemplo.com"), _login(cliente, "carlos@exemplo.com")
    p = cliente.post("/solicitacoes", headers=ana, json={"categoria": "SEP04", "descricao": "Preciso do holerite"}).json()["protocolo"]
    cliente.post(f"/solicitacoes/{p}/enviar", headers=ana)
    dic = cliente.get(f"/analise/{p}", headers=carlos).json()["dicionario"]
    assert len(dic["pendencias"]) == 2 and dic["resultado_proposto"] == "solicitar_complementacao"

    r = cliente.post(f"/analise/{p}/decisao", headers=carlos, json={
        "decisao": "solicitar_complementacao", "justificativa": "Falta matrícula e mês."})
    assert r.json()["situacao"] == "aguardando_complementacao"
    pend = cliente.get(f"/solicitacoes/{p}/pendencias", headers=ana).json()
    assert pend["mensagem"] == "Falta matrícula e mês." and len(pend["pendencias"]) == 2

    cliente.post(f"/solicitacoes/{p}/complementacao", headers=ana, json={"texto": "Matrícula 123456, mês 05/2026"})
    assert cliente.post(f"/solicitacoes/{p}/enviar", headers=ana).json()["situacao"] == "aguardando_revisao"
    dic = cliente.get(f"/analise/{p}", headers=carlos).json()["dicionario"]
    assert dic["pendencias"] == [] and dic["versao"] == 2
    assert dic["dados_extraidos"]["mes_referencia"]["valor"] == "05/2026"


def test_falha_do_modelo_vira_erro_e_permite_nova_tentativa(cliente, llm):
    ana, carlos = _login(cliente, "ana@exemplo.com"), _login(cliente, "carlos@exemplo.com")
    p = cliente.post("/solicitacoes", headers=ana, json={
        "categoria": "SEP09", "descricao": "Matrícula 554433, como faço o recadastramento?"}).json()["protocolo"]
    llm.falhar = True
    assert cliente.post(f"/solicitacoes/{p}/enviar", headers=ana).json()["situacao"] == "erro_processamento"
    assert p in [i["protocolo"] for i in cliente.get("/analise/fila", headers=carlos).json()]
    llm.falhar = False
    assert cliente.post(f"/analise/{p}/reprocessar", headers=carlos).json()["situacao"] == "aguardando_revisao"


def test_cidadao_nao_complementa_fora_de_hora(cliente, llm):
    ana = _login(cliente, "ana@exemplo.com")
    p = cliente.post("/solicitacoes", headers=ana, json={"categoria": "SEP01", "descricao": "Dúvida sobre edital"}).json()["protocolo"]
    assert cliente.post(f"/solicitacoes/{p}/complementacao", headers=ana, json={"texto": "oi oi"}).status_code == 409
