"""Поиск и удаление резервных копий БД."""
import os
import sqlite3

from core.constants import DATABASE_PATH
from core.settings import load_settings


def list_backups() -> list[str]:
    return [
        path for path in load_settings()["backup_paths"]
        if os.path.isfile(path)
    ]


def delete_backup(path: str) -> str:
    if path not in load_settings()["backup_paths"]:
        return "Путь не является настроенной резервной копией"
    if os.path.exists(path):
        os.remove(path)
        return "Резервная копия удалена"
    return "Файл не найден"


def all_deleted() -> bool:
    return len(list_backups()) == 0


def delete_backup_reference(path: str, db_path: str = DATABASE_PATH) -> int:
    """Удалить ссылку на резервную копию из таблицы метаданных БД."""
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.execute("DELETE FROM backups_meta WHERE path = ?", (path,))
        conn.commit()
        if not conn.execute("SELECT 1 FROM backups_meta LIMIT 1").fetchone():
            conn.execute("VACUUM")
        return cursor.rowcount
    finally:
        conn.close()
