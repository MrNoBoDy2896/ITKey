"""Подготовка данных при запуске приложения."""
import json
import os
import sqlite3

from data.db.add_data_to_db import populate as populate_db
from core.crypto import encrypt_db
from core.settings import configure_backups, load_settings


def _ensure_db(path: str):
    if not os.path.exists(path):
        populate_db(path)


DB_DIR = os.path.join("data", "db")
BACKUP_DIR = os.path.join(DB_DIR, "backups")
DB_PATH = os.path.join(DB_DIR, "itkey.db")
REGISTRY_TEMPLATE_PATH = os.path.join("data", "registry.json")
REGISTRY_PATH = os.path.join("data", "tests", "registry.json")


def ensure_data():
    """Создаёт отсутствующие каталоги и файлы данных."""
    os.makedirs(DB_DIR, exist_ok=True)
    os.makedirs(BACKUP_DIR, exist_ok=True)
    os.makedirs(os.path.join("data", "theory"), exist_ok=True)
    os.makedirs(os.path.join("data", "tests"), exist_ok=True)

    _ensure_db(DB_PATH)
    configure_backups(load_settings(), DB_PATH)
    _ensure_registry()
    _ensure_encrypted_db(DB_PATH)


def prepare_student_session():
    """Recreate the clean training database and its configured artifacts."""
    for path in (DB_PATH, DB_PATH + ".enc"):
        if os.path.isfile(path):
            os.remove(path)
    populate_db(DB_PATH)
    configure_backups(load_settings(), DB_PATH)
    _ensure_encrypted_db(DB_PATH)


def _ensure_db(path: str):
    """Создаёт sqlite-БД с демонстрационным наполнением, если её нет."""
    if os.path.exists(path):
        return
    conn = sqlite3.connect(path)
    cur = conn.cursor()

    cur.executescript("""
    CREATE TABLE users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        login TEXT NOT NULL UNIQUE,
        role TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

    CREATE TABLE documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        owner TEXT NOT NULL,
        classification TEXT NOT NULL,
        content TEXT,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );

    CREATE TABLE audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts TEXT NOT NULL DEFAULT (datetime('now')),
        actor TEXT NOT NULL,
        action TEXT NOT NULL,
        details TEXT
    );

    CREATE TABLE backups_meta (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        path TEXT NOT NULL,
        method TEXT NOT NULL,
        size_kb INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now'))
    );
    """)

    cur.executemany(
        "INSERT INTO users (login, role) VALUES (?, ?)",
        [
            ("admin", "administrator"),
            ("i.ivanov", "analyst"),
            ("p.petrova", "operator"),
            ("s.sidorov", "auditor"),
        ],
    )

    cur.executemany(
        "INSERT INTO documents (title, owner, classification, content) VALUES (?, ?, ?, ?)",
        [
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
        ],
    )

    cur.executemany(
        "INSERT INTO audit_log (actor, action, details) VALUES (?, ?, ?)",
        [
            ("admin", "login", "Успешный вход в систему"),
            ("i.ivanov", "open_document", "Открыт документ #4"),
            ("p.petrova", "backup", "Создана резервная копия backup_1.db"),
            ("s.sidorov", "checksum_check", "Проверка КС БД: OK"),
        ],
    )

    cur.executemany(
        "INSERT INTO backups_meta (path, method, size_kb) VALUES (?, ?, ?)",
        [
            ("data/db/backups/backup_1.db", "full", 1024),
            ("data/db/backups/backup_2.db", "differential", 256),
        ],
    )

    conn.commit()
    conn.close()


def _ensure_registry():
    os.makedirs(os.path.dirname(REGISTRY_PATH), exist_ok=True)
    with open(REGISTRY_TEMPLATE_PATH, "r", encoding="utf-8") as source:
        registry_data = json.load(source)
    with open(REGISTRY_PATH, "w", encoding="utf-8") as destination:
        json.dump(registry_data, destination, ensure_ascii=False, indent=2)


def _ensure_encrypted_db(db_path: str):
    settings = load_settings()
    with open(REGISTRY_TEMPLATE_PATH, "r", encoding="utf-8") as registry_file:
        registry_data = json.load(registry_file)
    hardware_value = (
        registry_data["HKEY_LOCAL_MACHINE"]["HARDWARE"]["DEVICEMAP"].get(
            settings["hardware_identifier"]
        )
    )
    if not hardware_value:
        raise ValueError(
            "В шаблоне реестра отсутствует выбранный аппаратный идентификатор."
        )
    result = encrypt_db(
        str(hardware_value), db_path, settings["encryption_method"]
    )
    if result != "БД зашифрована":
        raise RuntimeError(f"Не удалось подготовить зашифрованную БД: {result}")