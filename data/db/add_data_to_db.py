"""Наполнение data/db/itkey.db демонстрационными данными.

Запуск:
    python data/db/add_data_to_db.py
или автоматически из core.bootstrap.ensure_data().
"""
import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), "itkey.db")


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    login TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    owner TEXT NOT NULL,
    classification TEXT NOT NULL,
    content TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL DEFAULT (datetime('now')),
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT
);

CREATE TABLE IF NOT EXISTS backups_meta (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT NOT NULL,
    method TEXT NOT NULL,
    size_kb INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""

USERS = [
    ("admin", "administrator"),
    ("i.ivanov", "analyst"),
    ("p.petrova", "operator"),
    ("s.sidorov", "auditor"),
]

DOCUMENTS = [
    ("Отчёт по аудиту ИБ за Q1", "s.sidorov", "confidential",
     "Выявлено 3 несоответствия требованиям ISO 27001."),
    ("Политика паролей", "admin", "internal",
     "Минимальная длина 8 символов, смена раз в 90 дней."),
    ("Схема резервного копирования", "p.petrova", "internal",
     "Полное — еженедельно, инкрементальное — ежедневно."),
    ("Реестр криптосредств", "i.ivanov", "secret",
     "Учёт СКЗИ, используемых в информационной системе."),
    ("Журнал инцидентов", "s.sidorov", "internal",
     "Зафиксировано 2 инцидента, оба закрыты."),
]

AUDIT = [
    ("admin", "login", "Успешный вход в систему"),
    ("i.ivanov", "open_document", "Открыт документ #4"),
    ("p.petrova", "backup", "Создана резервная копия backup_1.db"),
    ("s.sidorov", "checksum_check", "Проверка КС БД: OK"),
]

BACKUPS_META = [
    ("data/db/backups/backup_1.db", "full", 1024),
    ("data/db/backups/backup_2.db", "differential", 256),
]


def populate(db_path: str = DB_PATH) -> str:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.executescript(SCHEMA)

    # идемпотентно: чистим и заливаем заново, чтобы повторный запуск не дублировал
    cur.execute("DELETE FROM users")
    cur.execute("DELETE FROM documents")
    cur.execute("DELETE FROM audit_log")
    cur.execute("DELETE FROM backups_meta")

    cur.executemany("INSERT INTO users (login, role) VALUES (?, ?)", USERS)
    cur.executemany(
        "INSERT INTO documents (title, owner, classification, content) VALUES (?, ?, ?, ?)",
        DOCUMENTS,
    )
    cur.executemany(
        "INSERT INTO audit_log (actor, action, details) VALUES (?, ?, ?)", AUDIT
    )
    cur.executemany(
        "INSERT INTO backups_meta (path, method, size_kb) VALUES (?, ?, ?)",
        BACKUPS_META,
    )
    conn.commit()
    conn.close()
    return db_path


if __name__ == "__main__":
    p = populate()
    print(f"БД наполнена: {p}")