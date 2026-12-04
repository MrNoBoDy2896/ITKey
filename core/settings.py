"""Persistent administrator settings for the training application."""
import json
import os
import shutil
import sqlite3
from core.constants import BACKUP_PATHS, DATABASE_PATH

SETTINGS_PATH = os.path.join("data", "app_settings.json")
ENCRYPTION_METHODS = {
    "Fernet (AES-128-CBC)": "fernet",
    "AES-256-GCM": "aes-256-gcm",
}
HARDWARE_IDENTIFIERS = (
    "HarddiskSerial",
    "MotherboardSerial",
    "CpuSerial",
    "RamModuleSerial",
    "VideoCardSerial",
    "NetworkAdapterMac",
)


def default_settings() -> dict:
    return {
        "backup_paths": list(BACKUP_PATHS),
        "encryption_method": "fernet",
        "hardware_identifier": "HarddiskSerial",
    }


def load_settings() -> dict:
    settings = default_settings()
    if os.path.isfile(SETTINGS_PATH):
        with open(SETTINGS_PATH, "r", encoding="utf-8") as settings_file:
            stored = json.load(settings_file)
        settings.update(stored)
    validate_settings(settings)
    return settings


def validate_settings(settings: dict):
    paths = settings.get("backup_paths")
    if not isinstance(paths, list) or not 1 <= len(paths) <= 10:
        raise ValueError("Количество резервных копий должно быть от 1 до 10.")
    if any(not isinstance(path, str) or not path.strip() for path in paths):
        raise ValueError("Укажите непустой адрес для каждой резервной копии.")
    normalized = [os.path.normcase(os.path.abspath(path)) for path in paths]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Адреса резервных копий должны быть уникальными.")
    if os.path.normcase(os.path.abspath(DATABASE_PATH)) in normalized:
        raise ValueError("Путь резервной копии не должен совпадать с основной БД.")
    if any(path.endswith(".enc") for path in paths):
        raise ValueError("Путь резервной копии не должен иметь расширение .enc.")
    if settings.get("encryption_method") not in ENCRYPTION_METHODS.values():
        raise ValueError("Выберите поддерживаемый метод шифрования.")
    if settings.get("hardware_identifier") not in HARDWARE_IDENTIFIERS:
        raise ValueError("Выберите поддерживаемый аппаратный идентификатор.")


def save_settings(settings: dict):
    validate_settings(settings)
    os.makedirs(os.path.dirname(SETTINGS_PATH), exist_ok=True)
    with open(SETTINGS_PATH, "w", encoding="utf-8") as settings_file:
        json.dump(settings, settings_file, ensure_ascii=False, indent=2)


def configure_backups(settings: dict, db_path: str = DATABASE_PATH):
    """Make configured backup files and synchronize their metadata rows."""
    validate_settings(settings)
    db_absolute = os.path.normcase(os.path.abspath(db_path))
    previous_paths = (
        load_settings()["backup_paths"]
        if db_absolute == os.path.normcase(os.path.abspath(DATABASE_PATH))
        else []
    )
    conn = sqlite3.connect(db_path)
    try:
        configured = {
            os.path.normcase(os.path.abspath(path))
            for path in settings["backup_paths"]
        }
        for old_path in previous_paths:
            old_absolute = os.path.normcase(os.path.abspath(old_path))
            if old_absolute not in configured and old_absolute != db_absolute:
                if os.path.isfile(old_path):
                    os.remove(old_path)

        conn.execute("DELETE FROM backups_meta")
        for index, backup_path in enumerate(settings["backup_paths"], 1):
            backup_absolute = os.path.abspath(backup_path)
            if os.path.normcase(backup_absolute) != db_absolute:
                parent = os.path.dirname(backup_absolute)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                shutil.copy2(db_path, backup_absolute)
            conn.execute(
                "INSERT INTO backups_meta (path, method, size_kb) VALUES (?, ?, ?)",
                (backup_path, "full" if index == 1 else "differential",
                 max(1, os.path.getsize(backup_absolute) // 1024)),
            )
        conn.commit()
    finally:
        conn.close()
