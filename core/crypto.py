"""Шифрование/расшифровка БД.

Ключ выводится из серийного номера винчестера (SHA-256 -> 32 байта).
Симметричное шифрование — Fernet (AES-128-CBC + HMAC).
"""
import base64
import hashlib
import os

from cryptography.fernet import Fernet

DB_PATH = os.path.join("data", "db", "itkey.db")


def _key_from_serial(serial: str) -> bytes:
    digest = hashlib.sha256(serial.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def encrypt_db(serial: str, db_path: str = DB_PATH) -> str:
    if not os.path.exists(db_path):
        return "БД не найдена"
    with open(db_path, "rb") as f:
        plain = f.read()
    token = Fernet(_key_from_serial(serial)).encrypt(plain)
    with open(db_path + ".enc", "wb") as f:
        f.write(token)
    return "БД зашифрована"


def decrypt_db(serial: str, db_path: str = DB_PATH) -> str:
    enc = db_path + ".enc"
    if not os.path.exists(enc):
        return "Зашифрованная БД не найдена"
    with open(enc, "rb") as f:
        token = f.read()
    try:
        plain = Fernet(_key_from_serial(serial)).decrypt(token)
    except Exception:
        return "Неверный серийный номер — расшифровка невозможна"
    with open(db_path, "wb") as f:
        f.write(plain)
    return "БД расшифрована. Пути к резервным копиям: data/db/backups/backup_1.db, data/db/backups/backup_2.db"