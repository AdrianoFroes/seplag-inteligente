"""Leitura dos 8 formatos exigidos no RF02 e extração inicial (RF03).

Cada leitor devolve um ResultadoLeitura. Um erro de leitura nunca derruba o serviço:
fica registrado em `erro` e o processamento segue (RF02).
Dependências pesadas (Whisper, Tesseract, PyMuPDF) são importadas só quando usadas.
"""
import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

FORMATOS_ACEITOS = {".txt", ".pdf", ".docx", ".json", ".csv", ".xlsx",
                    ".mp3", ".wav", ".m4a", ".ogg", ".png", ".jpg", ".jpeg"}


@dataclass
class ResultadoLeitura:
    arquivo: str
    formato: str
    texto: str = ""
    tabelas: list[dict] = field(default_factory=list)   # [{"origem": "...", "registros": [...]}]
    dados: dict | list | None = None
    origem: list[dict] = field(default_factory=list)    # rastreabilidade: página/linha (RF03)
    erro: str | None = None


def hash_arquivo(caminho: Path) -> str:
    return hashlib.sha256(caminho.read_bytes()).hexdigest()


def validar_arquivo(caminho: Path, tamanho_maximo_mb: int = 20) -> str | None:
    """Retorna mensagem de erro ou None se o arquivo for aceito."""
    if caminho.suffix.lower() not in FORMATOS_ACEITOS:
        return f"Formato não aceito: {caminho.suffix}"
    tamanho = caminho.stat().st_size
    if tamanho == 0:
        return "Arquivo vazio"
    if tamanho > tamanho_maximo_mb * 1024 * 1024:
        return f"Arquivo maior que {tamanho_maximo_mb} MB"
    return None


# ---------- leitores ----------
def ler_texto(caminho: Path) -> ResultadoLeitura:
    texto = caminho.read_text(encoding="utf-8", errors="replace")
    return ResultadoLeitura(caminho.name, "txt", texto=texto)


def ler_json(caminho: Path) -> ResultadoLeitura:
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return ResultadoLeitura(caminho.name, "json", dados=dados,
                            texto=json.dumps(dados, ensure_ascii=False, indent=2))


def _tabela(df: pd.DataFrame, origem: str) -> dict:
    df = df.dropna(how="all")
    df.columns = [str(c).strip().lower() for c in df.columns]
    registros = df.where(pd.notna(df), None).to_dict(orient="records")
    for i, r in enumerate(registros, start=2):  # linha 1 = cabeçalho
        r["_linha"] = i
    return {"origem": origem, "registros": registros,
            "duplicados": int(df.duplicated().sum())}


def ler_csv(caminho: Path) -> ResultadoLeitura:
    df = pd.read_csv(caminho, sep=None, engine="python", encoding="utf-8")
    return ResultadoLeitura(caminho.name, "csv", tabelas=[_tabela(df, caminho.name)])


def ler_xlsx(caminho: Path) -> ResultadoLeitura:
    planilhas = pd.read_excel(caminho, sheet_name=None, engine="openpyxl")
    tabelas = [_tabela(df, f"{caminho.name}:{nome}") for nome, df in planilhas.items()]
    return ResultadoLeitura(caminho.name, "xlsx", tabelas=tabelas)


def ler_pdf(caminho: Path) -> ResultadoLeitura:
    """PDF textual com PyMuPDF; se a página não tiver texto, aplica OCR (PDF digitalizado)."""
    import fitz  # PyMuPDF

    resultado = ResultadoLeitura(caminho.name, "pdf")
    partes = []
    with fitz.open(caminho) as doc:
        for numero, pagina in enumerate(doc, start=1):
            texto = pagina.get_text().strip()
            metodo = "texto"
            if not texto:
                texto = _ocr_pagina(pagina)
                metodo = "ocr"
            partes.append(texto)
            resultado.origem.append({"pagina": numero, "metodo": metodo, "caracteres": len(texto)})
    resultado.texto = "\n\n".join(partes)
    return resultado


def _ocr_pagina(pagina) -> str:
    import io

    import pytesseract
    from PIL import Image

    imagem = Image.open(io.BytesIO(pagina.get_pixmap(dpi=300).tobytes("png")))
    return pytesseract.image_to_string(imagem, lang="por")


def ler_imagem(caminho: Path) -> ResultadoLeitura:
    import pytesseract
    from PIL import Image

    texto = pytesseract.image_to_string(Image.open(caminho), lang="por")
    return ResultadoLeitura(caminho.name, "imagem", texto=texto, origem=[{"metodo": "ocr"}])


_modelo_whisper = None


def _whisper_local_instalado() -> bool:
    import importlib.util
    return importlib.util.find_spec("whisper") is not None


def _transcrever_local(caminho: Path) -> tuple[str, list[dict]]:
    """Whisper rodando no computador (precisa de openai-whisper + ffmpeg)."""
    import whisper

    global _modelo_whisper
    if _modelo_whisper is None:
        _modelo_whisper = whisper.load_model(os.getenv("WHISPER_MODELO_LOCAL", "base"))
    saida = _modelo_whisper.transcribe(str(caminho), language="pt")
    return saida["text"].strip(), [{"inicio_s": round(s["start"], 1), "fim_s": round(s["end"], 1)}
                                   for s in saida["segments"]]


def _transcrever_api(caminho: Path, cliente=None) -> tuple[str, list[dict]]:
    """Whisper da OpenAI (usa a mesma OPENAI_API_KEY do chatbot; limite de 25 MB por arquivo)."""
    if cliente is None:
        from openai import OpenAI
        cliente = OpenAI()
    with open(caminho, "rb") as arquivo:
        saida = cliente.audio.transcriptions.create(
            model=os.getenv("WHISPER_MODELO_API", "whisper-1"), file=arquivo,
            language="pt", response_format="verbose_json")
    segmentos = getattr(saida, "segments", None) or []
    origem = [{"inicio_s": round(_campo(s, "start"), 1), "fim_s": round(_campo(s, "end"), 1)}
              for s in segmentos] or [{"metodo": "whisper-api"}]
    return saida.text.strip(), origem


def _campo(obj, nome):
    return obj[nome] if isinstance(obj, dict) else getattr(obj, nome)


def modo_transcricao() -> str:
    """TRANSCRICAO no .env: local | api | auto (padrão: local se instalado, senão API)."""
    modo = os.getenv("TRANSCRICAO", "auto").lower()
    if modo in ("local", "api"):
        return modo
    if _whisper_local_instalado():
        return "local"
    if os.getenv("OPENAI_API_KEY"):
        return "api"
    raise RuntimeError("Nenhum transcritor disponível: instale openai-whisper ou informe OPENAI_API_KEY no .env")


def ler_audio(caminho: Path) -> ResultadoLeitura:
    modo = modo_transcricao()
    texto, origem = _transcrever_local(caminho) if modo == "local" else _transcrever_api(caminho)
    return ResultadoLeitura(caminho.name, "audio", texto=texto,
                            dados={"transcricao": "whisper-" + modo}, origem=origem)


def ler_docx(caminho: Path) -> ResultadoLeitura:
    # TODO: biblioteca de DOCX ainda não confirmada nos materiais do curso.
    raise NotImplementedError("Leitura de DOCX pendente: definir biblioteca vista em aula.")


LEITORES = {
    ".txt": ler_texto, ".json": ler_json, ".csv": ler_csv, ".xlsx": ler_xlsx,
    ".pdf": ler_pdf, ".docx": ler_docx,
    ".mp3": ler_audio, ".wav": ler_audio, ".m4a": ler_audio, ".ogg": ler_audio,
    ".png": ler_imagem, ".jpg": ler_imagem, ".jpeg": ler_imagem,
}


def ler_arquivo(caminho: str | Path, tamanho_maximo_mb: int = 20) -> ResultadoLeitura:
    """Ponto de entrada único: valida, escolhe o leitor e captura erros."""
    caminho = Path(caminho)
    formato = caminho.suffix.lower().lstrip(".")
    erro = validar_arquivo(caminho, tamanho_maximo_mb)
    if erro:
        return ResultadoLeitura(caminho.name, formato, erro=erro)
    try:
        return LEITORES[caminho.suffix.lower()](caminho)
    except Exception as e:  # noqa: BLE001 — erro de leitura não interrompe o serviço
        return ResultadoLeitura(caminho.name, formato, erro=f"{type(e).__name__}: {e}")
