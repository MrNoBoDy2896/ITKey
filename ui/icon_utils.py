from pathlib import Path

from PySide6.QtGui import QIcon


ICON_DIR = Path(__file__).resolve().parent / "icons"


def load_icon(name: str) -> QIcon:
    path = ICON_DIR / f"{name}.ico"
    if not path.is_file():
        raise FileNotFoundError(f"Icon file not found: {path}")
    icon = QIcon(str(path))
    if icon.isNull():
        raise ValueError(f"Could not load icon file: {path}")
    return icon
