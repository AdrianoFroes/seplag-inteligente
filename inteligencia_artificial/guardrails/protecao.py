"""Guardrails simples: minimizar dados pessoais e detectar tentativa de manipulação."""
import re

CPF = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")
SUSPEITOS = ("ignore as instru", "ignore all", "ignore previous", "esqueça as regras",
             "prompt do sistema", "system prompt", "aja como", "finja que", "jailbreak")


def mascarar_dados(texto: str) -> str:
    """Remove CPF e e-mail antes de enviar o texto ao modelo externo."""
    return EMAIL.sub("[e-mail]", CPF.sub("[CPF]", texto))


def tentativa_de_manipulacao(texto: str) -> bool:
    t = texto.lower()
    return any(s in t for s in SUSPEITOS)
