import json

import pandas as pd

from inteligencia_artificial.rag.chunking import dividir_texto, gerar_chunks
from processamento.leitores import ler_arquivo


def test_json(tmp_path):
    f = tmp_path / "cadastro.json"
    f.write_text(json.dumps({"nome": "Ana Ribeiro", "formacao": "Sistemas de Informação"}), encoding="utf-8")
    r = ler_arquivo(f)
    assert r.erro is None and r.dados["nome"] == "Ana Ribeiro"


def test_csv_com_linha_de_origem_e_duplicados(tmp_path):
    f = tmp_path / "registros.csv"
    f.write_text("protocolo,situacao\nP1,ok\nP1,ok\nP2,pendente\n", encoding="utf-8")
    tabela = ler_arquivo(f).tabelas[0]
    assert tabela["registros"][0]["_linha"] == 2
    assert tabela["duplicados"] == 1


def test_xlsx(tmp_path):
    f = tmp_path / "documentos.xlsx"
    pd.DataFrame({"Documento": ["RG", "CPF"], "Entregue": ["sim", "não"]}).to_excel(f, index=False)
    r = ler_arquivo(f)
    assert r.erro is None and len(r.tabelas[0]["registros"]) == 2


def test_formato_nao_aceito_nao_derruba(tmp_path):
    f = tmp_path / "virus.exe"
    f.write_bytes(b"x")
    assert "não aceito" in ler_arquivo(f).erro


def test_json_corrompido_vira_erro(tmp_path):
    f = tmp_path / "ruim.json"
    f.write_text("{nao é json", encoding="utf-8")
    assert ler_arquivo(f).erro.startswith("JSONDecodeError")


def test_chunking_respeita_tamanho_e_guarda_pagina():
    texto = "\n\n".join(f"Parágrafo {i} " + "x" * 200 for i in range(10))
    trechos = dividir_texto(texto, tamanho=500, sobreposicao=50)
    assert all(len(t) <= 500 for t in trechos)
    chunks = gerar_chunks("DOC001", "1", ["pagina um", "pagina dois"])
    assert [c.pagina for c in chunks] == [1, 2]
    assert chunks[0].hash != chunks[1].hash


def test_audio_pela_api_com_cliente_falso(tmp_path):
    from processamento.leitores import _transcrever_api

    class Transcricoes:
        def create(self, **kw):
            assert kw["language"] == "pt"
            class Saida:  # noqa: N801
                text = " Quero saber do meu pedido de licença-prêmio. "
                segments = [{"start": 0.0, "end": 3.24}]
            return Saida()

    class Cliente:
        class audio:  # noqa: N801
            transcriptions = Transcricoes()

    audio = tmp_path / "pedido.mp3"
    audio.write_bytes(b"ID3fake")
    texto, origem = _transcrever_api(audio, cliente=Cliente())
    assert texto == "Quero saber do meu pedido de licença-prêmio."
    assert origem == [{"inicio_s": 0.0, "fim_s": 3.2}]


def test_modo_transcricao(monkeypatch):
    import processamento.leitores as l
    monkeypatch.setenv("TRANSCRICAO", "auto")
    monkeypatch.setattr(l, "_whisper_local_instalado", lambda: False)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-teste")
    assert l.modo_transcricao() == "api"
    monkeypatch.delenv("OPENAI_API_KEY")
    import pytest
    with pytest.raises(RuntimeError):
        l.modo_transcricao()
