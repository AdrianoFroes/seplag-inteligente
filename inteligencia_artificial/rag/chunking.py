"""Segmentação dos documentos do acervo em trechos (RF05).

Cada chunk guarda documento, página e versão para citar a fonte na resposta.
"""
import hashlib
from dataclasses import dataclass


@dataclass
class Chunk:
    documento_id: str
    versao: str
    pagina: int | None
    ordem: int
    texto: str

    @property
    def hash(self) -> str:
        """Usado para não indexar o mesmo trecho duas vezes."""
        base = f"{self.documento_id}|{self.versao}|{self.texto}"
        return hashlib.sha256(base.encode()).hexdigest()


def dividir_texto(texto: str, tamanho: int = 800, sobreposicao: int = 150) -> list[str]:
    """Divide por parágrafos, juntando até ~`tamanho` caracteres, com sobreposição."""
    if sobreposicao >= tamanho:
        raise ValueError("sobreposicao deve ser menor que tamanho")
    paragrafos = [p.strip() for p in texto.split("\n\n") if p.strip()]
    trechos, atual = [], ""
    for p in paragrafos:
        if len(p) > tamanho:  # parágrafo grande: corta em janelas
            if atual:
                trechos.append(atual)
                atual = ""
            passo = tamanho - sobreposicao
            trechos.extend(p[i:i + tamanho] for i in range(0, len(p), passo))
            continue
        if len(atual) + len(p) + 2 <= tamanho:
            atual = f"{atual}\n\n{p}" if atual else p
        else:
            trechos.append(atual)
            cauda = atual[-sobreposicao:] if sobreposicao else ""
            atual = f"{cauda}\n\n{p}" if cauda else p
    if atual:
        trechos.append(atual)
    return trechos


def gerar_chunks(documento_id: str, versao: str, paginas: list[str], **kwargs) -> list[Chunk]:
    """`paginas`: lista com o texto de cada página (índice 0 = página 1)."""
    chunks, ordem = [], 0
    for numero, texto in enumerate(paginas, start=1):
        for trecho in dividir_texto(texto, **kwargs):
            chunks.append(Chunk(documento_id, versao, numero, ordem, trecho))
            ordem += 1
    return chunks
