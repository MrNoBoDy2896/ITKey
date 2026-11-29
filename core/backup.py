"""Поиск и удаление резервных копий БД."""
import os

BACKUP_DIR = os.path.join("data", "db", "backups")


def list_backups() -> list[str]:
    if not os.path.isdir(BACKUP_DIR):
        return []
    return sorted(
        os.path.join(BACKUP_DIR, f)
        for f in os.listdir(BACKUP_DIR)
        if f.endswith(".db")
    )


def delete_backup(path: str) -> str:
    if os.path.exists(path):
        os.remove(path)
        return "Резервная копия удалена"
    return "Файл не найден"


def all_deleted() -> bool:
    return len(list_backups()) == 0