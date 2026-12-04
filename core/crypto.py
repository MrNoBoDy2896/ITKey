"""Шифрование и расшифровка БД выбранным алгоритмом."""
import base64
import hashlib
import os

from cryptography.exceptions import InvalidTag
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from core.constants import DATABASE_PATH
from core.settings import load_settings


DB_PATH = DATABASE_PATH


def encrypt_db(serial: str, db_path: str = DB_PATH, method: str | None = None) -> str:
    if not os.path.exists(db_path):
        return "БД не найдена"
    with open(db_path, "rb") as f:
        plain = f.read()
    method = method or load_settings()["encryption_method"]
    key = hashlib.sha256(serial.encode("utf-8")).digest()
    if method == "fernet":
        token = Fernet(base64.urlsafe_b64encode(key)).encrypt(plain)
    elif method == "aes-256-gcm":
        nonce = os.urandom(12)
        token = nonce + AESGCM(key).encrypt(nonce, plain, None)
    else:
        raise ValueError(f"Неизвестный метод шифрования: {method}")
    with open(db_path + ".enc", "wb") as f:
        f.write(token)
    return "БД зашифрована"


def decrypt_db(
    serial: str, db_path: str = DB_PATH, method: str | None = None
) -> str:
    enc = db_path + ".enc"
    if not os.path.exists(enc):
        return "Зашифрованная БД не найдена"
    with open(enc, "rb") as f:
        token = f.read()
    method = method or load_settings()["encryption_method"]
    key = hashlib.sha256(serial.encode("utf-8")).digest()
    try:
        if method == "fernet":
            plain = Fernet(base64.urlsafe_b64encode(key)).decrypt(token)
        elif method == "aes-256-gcm":
            if len(token) < 13:
                raise InvalidTag
            plain = AESGCM(key).decrypt(token[:12], token[12:], None)
        else:
            raise ValueError(f"Неизвестный метод шифрования: {method}")
    except (InvalidToken, InvalidTag):
        return "Неверный ключ шифрования — расшифровка невозможна"
    with open(db_path, "wb") as f:
        f.write(plain)
    return "БД расшифрована."