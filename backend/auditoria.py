"""Registro de auditoria (RF12): banco + arquivo de log."""
import logging
import time
from contextlib import contextmanager

from backend.modelos import LogAuditoria

logging.basicConfig(
    filename="seplag.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("seplag")


def registrar(sessao, etapa: str, protocolo: str | None = None, **extras) -> None:
    sessao.add(LogAuditoria(etapa=etapa, protocolo=protocolo, **extras))
    log.info("protocolo=%s etapa=%s %s", protocolo, etapa, extras)


@contextmanager
def medir(sessao, etapa: str, protocolo: str | None = None, ferramenta: str | None = None):
    """Uso: with medir(sessao, 'ocr', protocolo, 'tesseract'): ...  — registra tempo e erro."""
    inicio = time.perf_counter()
    try:
        yield
        registrar(sessao, etapa, protocolo, ferramenta=ferramenta,
                  duracao_ms=int((time.perf_counter() - inicio) * 1000))
    except Exception as erro:
        registrar(sessao, etapa, protocolo, ferramenta=ferramenta, sucesso=False, erro=str(erro),
                  duracao_ms=int((time.perf_counter() - inicio) * 1000))
        raise
