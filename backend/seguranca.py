"""Senhas e sessões usando apenas a biblioteca padrão do Python.

- Senha: PBKDF2-HMAC-SHA256 com sal aleatório (nunca guardamos a senha em texto).
- Sessão: token aleatório entregue ao usuário; no banco fica só o hash do token.
"""
import hashlib
import hmac
import re
import secrets

ITERACOES = 390_000
HORAS_SESSAO = 8


def gerar_hash_senha(senha: str) -> str:
    sal = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), ITERACOES).hex()
    return f"pbkdf2_sha256${ITERACOES}${sal}${h}"


def verificar_senha(senha: str, armazenado: str | None) -> bool:
    if not armazenado:
        return False
    try:
        _, iteracoes, sal, h = armazenado.split("$")
    except ValueError:
        return False
    calc = hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), int(iteracoes)).hex()
    return hmac.compare_digest(calc, h)


def novo_token() -> tuple[str, str]:
    """Retorna (token para o usuário, hash para guardar no banco)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def cpf_valido(cpf: str) -> bool:
    """Confere formato e dígitos verificadores (use CPFs fictícios gerados para teste)."""
    numeros = re.sub(r"\D", "", cpf or "")
    if len(numeros) != 11 or numeros == numeros[0] * 11:
        return False
    for tamanho in (9, 10):
        soma = sum(int(numeros[i]) * (tamanho + 1 - i) for i in range(tamanho))
        digito = (soma * 10 % 11) % 10
        if digito != int(numeros[tamanho]):
            return False
    return True


def senha_forte(senha: str) -> bool:
    return (len(senha) >= 8 and re.search(r"[A-Za-z]", senha) is not None
            and re.search(r"\d", senha) is not None)
