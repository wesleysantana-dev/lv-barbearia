"""Autenticação administrativa via token HMAC-SHA256."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

VALIDADE_S = 12 * 3600
_CHAVE_PROVISORIA = secrets.token_hex(32)  # fallback caso SECRET_KEY não esteja definida.


def _chave() -> bytes:
    return (os.getenv("SECRET_KEY") or _CHAVE_PROVISORIA).encode()


def _assinar(corpo: bytes) -> str:
    return base64.urlsafe_b64encode(hmac.new(_chave(), corpo, hashlib.sha256).digest()).decode().rstrip("=")


def senha_confere(tentativa: str) -> bool:
    esperada = os.getenv("ADMIN_PASSWORD", "")
    return bool(esperada) and hmac.compare_digest(tentativa.encode(), esperada.encode())


def criar_token() -> str:
    corpo = base64.urlsafe_b64encode(json.dumps({"exp": int(time.time()) + VALIDADE_S}).encode())
    return corpo.decode() + "." + _assinar(corpo)


def token_valido(token: str) -> bool:
    try:
        corpo, assinatura = token.split(".", 1)
        if not hmac.compare_digest(_assinar(corpo.encode()), assinatura):
            return False
        return json.loads(base64.urlsafe_b64decode(corpo.encode()))["exp"] > time.time()
    except Exception:
        return False
