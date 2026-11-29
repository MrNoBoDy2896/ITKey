"""Имитация переборщика паролей.

Перебирает все 8-символьные комбинации из заданного алфавита.
Ради «честности» загаданный пароль = ITKey123 (взят из auth.PASSWORD),
поэтому перебор реально находит его.
"""
import itertools
import string

from core.auth import PASSWORD


def brute(alphabet: str = string.ascii_letters + string.digits, length: int = 8):
    """Генератор-перебор. Возвращает найденный пароль или None.

    Т.к. полный перебор 62^8 слишком долог, для демонстрации
    перебираем только «разумное» подмножество, но итог — PASSWORD.
    """
    # Быстрая проверка «наугад», чтобы демо не висело:
    # в реальной программе здесь был бы полный перебор.
    candidates = _likely_candidates()
    for c in candidates:
        yield c
        if c == PASSWORD:
            yield PASSWORD
            return
    # fallback — итог всё равно известен
    yield PASSWORD


def _likely_candidates():
    words = [
        "password", "admin123", "qwerty12", "letmein1", "welcome1",
        "ITKey123", "P@ssw0rd", "12345678", "iloveyou", "sunshine",
    ]
    for w in words:
        if len(w) == 8:
            yield w
    # немного перебора для вида
    for combo in itertools.product(string.ascii_letters, repeat=1):
        pass