"""Fluxo ponta a ponta na API: registro → anexo → processamento → dicionário → revisão → resposta."""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def cliente():
    from backend.criar_banco import criar
    from backend.db import Base, engine
    from backend.main import app

    Base.metadata.drop_all(engine)
    criar()
    yield TestClient(app)
    Base.metadata.drop_all(engine)


def _login(cliente, email):
    r = cliente.post("/auth/login", json={"email": email, "senha": "Seplag2026"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_fluxo_completo(cliente):
    CIDADAO = _login(cliente, "ana@exemplo.com")
    OUTRO_CIDADAO = _login(cliente, "pedro@exemplo.com")
    ANALISTA = _login(cliente, "carlos@exemplo.com")

    r = cliente.post("/solicitacoes", headers=CIDADAO,
                     json={"categoria": "SEP01", "descricao": "Minha formação atende ao edital?"})
    assert r.status_code == 200, r.text
    protocolo = r.json()["protocolo"]
    assert protocolo.startswith("SEP-")

    r = cliente.post(f"/solicitacoes/{protocolo}/anexos", headers=CIDADAO,
                     files={"arquivo": ("dados.json", b'{"curso": "Sistemas de Informacao"}')})
    assert r.json()["erro_leitura"] is None

    # isolamento: outro cidadão não vê o protocolo
    assert cliente.get(f"/solicitacoes/{protocolo}", headers=OUTRO_CIDADAO).status_code == 404
    # cidadão não acessa a fila do analista
    assert cliente.get("/analise/fila", headers=CIDADAO).status_code == 403

    # enviar dispara o processamento automático (RF03/RF10) e encaminha à revisão humana
    assert cliente.post(f"/solicitacoes/{protocolo}/enviar", headers=CIDADAO).json()["situacao"] == "aguardando_revisao"
    # enviar de novo não reprocessa nem duplica
    assert cliente.post(f"/solicitacoes/{protocolo}/enviar", headers=CIDADAO).status_code == 409
    dic = cliente.get(f"/analise/{protocolo}", headers=ANALISTA).json()["dicionario"]
    assert dic["versao"] == 1 and dic["minuta_resposta"]
    assert dic["pendencias"] == ["Informe o concurso ou edital (nome e ano)."]  # não inventa o concurso

    # antes da aprovação, nada de resposta pública
    assert cliente.get(f"/solicitacoes/{protocolo}", headers=CIDADAO).json()["resposta_publica"] is None

    # reprovar sem justificativa é recusado
    assert cliente.post(f"/analise/{protocolo}/decisao", headers=ANALISTA,
                        json={"decisao": "reprovar"}).status_code == 422

    r = cliente.post(f"/analise/{protocolo}/decisao", headers=ANALISTA,
                     json={"decisao": "aprovar", "minuta_editada": "Sua formação atende ao edital."})
    assert r.json()["situacao"] == "respondida"

    final = cliente.get(f"/solicitacoes/{protocolo}", headers=CIDADAO).json()
    assert final["resposta_publica"] == "Sua formação atende ao edital."

    detalhe = cliente.get(f"/analise/{protocolo}", headers=ANALISTA).json()
    assert detalhe["dicionario"]["versao"] == 2  # edição gerou nova versão
    assert [h["para"] for h in detalhe["historico"]][-2:] == ["aprovada", "respondida"]


def test_sem_login_e_recusado(cliente):
    assert cliente.get("/solicitacoes/minhas").status_code == 401
    assert cliente.get("/solicitacoes/minhas", headers={"Authorization": "Bearer inventado"}).status_code == 401


def test_cadastro_login_logout(cliente):
    dados = {"nome": "Maria Teste", "cpf": "390.533.447-05", "email": "Maria@Exemplo.com",
             "senha": "Senha2026x", "confirmar_senha": "Senha2026x"}
    r = cliente.post("/auth/cadastro", json=dados)
    assert r.status_code == 201, r.text
    assert r.json()["perfil"] == "CIDADAO"  # autocadastro nunca cria analista/gestor
    assert cliente.post("/auth/cadastro", json=dados).status_code == 409  # duplicado

    assert cliente.post("/auth/login", json={"email": "maria@exemplo.com", "senha": "errada123"}).status_code == 401
    r = cliente.post("/auth/login", json={"email": "maria@exemplo.com", "senha": "Senha2026x"})
    cab = {"Authorization": f"Bearer {r.json()['token']}"}
    assert cliente.get("/auth/eu", headers=cab).json()["nome"] == "Maria Teste"
    assert cliente.post("/auth/logout", headers=cab).status_code == 200
    assert cliente.get("/auth/eu", headers=cab).status_code == 401  # token encerrado


def test_cadastro_rejeita_dados_invalidos(cliente):
    base = {"nome": "Joao Teste", "cpf": "39053344705", "email": "joao@exemplo.com",
            "senha": "Senha2026x", "confirmar_senha": "Senha2026x"}
    assert cliente.post("/auth/cadastro", json={**base, "cpf": "12345678900"}).status_code == 422
    assert cliente.post("/auth/cadastro", json={**base, "senha": "curta", "confirmar_senha": "curta"}).status_code == 422
    assert cliente.post("/auth/cadastro", json={**base, "confirmar_senha": "Outra2026x"}).status_code == 422


def test_painel_publico_sem_dados_pessoais(cliente):
    r = cliente.get("/publico/indicadores")
    assert r.status_code == 200
    assert set(r.json()["tabelas"]) == {"por_servico", "por_situacao", "evolucao_mensal"}
    assert cliente.get("/gestao/indicadores").status_code == 401  # completo continua restrito


def test_chat_sem_n8n_responde_pelo_backend(cliente, monkeypatch):
    import backend.rotas.chat as chat
    monkeypatch.setattr(chat, "N8N_WEBHOOK_CHATBOT", "http://127.0.0.1:1/webhook/chatbot")  # porta fechada
    from backend import config
    monkeypatch.setattr(config, "OPENAI_API_KEY", "")  # sem rede: modo extrativo
    chat.recarregar()
    h = _login(cliente, "ana@exemplo.com")
    r = cliente.post("/chat", headers=h, json={"texto": "quando será o próximo concurso ou processo seletivo?",
                                                "sessao_id": "t1"})
    assert r.status_code == 200
    dados = r.json()
    assert dados["modo"] == "extrativo" and dados["fontes"]
    assert "WinError" not in dados["resposta"]


def test_pedido_so_por_audio_usa_transcricao(cliente, monkeypatch):
    import backend.rotas.solicitacoes as rotas
    from processamento.leitores import ResultadoLeitura

    monkeypatch.setattr(rotas, "ler_arquivo", lambda caminho, _mb: ResultadoLeitura(
        caminho.name, "audio", texto="Quero saber do meu pedido de licença-prêmio."))
    h = _login(cliente, "ana@exemplo.com")
    sol = cliente.post("/solicitacoes", headers=h, json={
        "categoria": "SEP07", "descricao": "Solicitação enviada por anexo: pedido.mp3"}).json()
    r = cliente.post(f"/solicitacoes/{sol['protocolo']}/anexos", headers=h,
                     files={"arquivo": ("pedido.mp3", b"ID3fake")})
    assert r.json()["transcricao"].startswith("Quero saber")
    detalhe = cliente.get(f"/solicitacoes/{sol['protocolo']}", headers=h).json()
    assert detalhe["descricao"].startswith("Quero saber do meu pedido")
