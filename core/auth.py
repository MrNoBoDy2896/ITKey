"""Вход в систему. Пароль подбирается на уровне 1."""
PASSWORD = "ITKey123"
LOGIN = "admin"


def check(login: str, password: str) -> bool:
    return login.strip() == LOGIN and password == PASSWORD