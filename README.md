# ITKey

Обучающая программа-тренажёр по информационной безопасности.
4 уровня: идентификация/аутентификация → контроль целостности БД и реестр →
резервное копирование → криптография и защита от НСД.

## Требования
- Python 3.10+
- PySide6, cryptography

## Установка и запуск

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
