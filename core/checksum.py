"""Контрольные суммы: паритет, CRC, хеш."""
import hashlib
import zlib


def parity8(data: bytes) -> int:
    """Вертикальный/горизонтальный паритет на байт: 1 если чётное число единиц."""
    bits = 0
    for b in data:
        bits += bin(b).count("1")
    return bits % 2


def crc32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest().upper()


def compute(data: bytes, method: str = "crc32") -> str:
    method = method.lower()
    if method == "crc32":
        return f"{crc32(data):08X}"
    if method == "md5":
        return md5(data)
    if method == "sha256":
        return sha256(data)
    if method == "parity":
        return str(parity8(data))
    raise ValueError(f"Неизвестный метод: {method}")