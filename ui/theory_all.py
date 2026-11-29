import json
import os

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)


class TheoryAllPanel(QWidget):
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)

        data = self._load()
        lay.addWidget(QLabel(f"<h2>{data.get('title', 'Общая теория')}</h2>"))
        for sec in data.get("sections", []):
            h = QLabel(f"<b>{sec.get('h', '')}</b>")
            p = QLabel(sec.get("p", ""))
            p.setWordWrap(True)
            lay.addWidget(h)
            lay.addWidget(p)
        lay.addStretch()

        back = QPushButton("Назад")
        back.clicked.connect(self.back_requested.emit)
        lay.addWidget(back)

        scroll.setWidget(inner)
        outer.addWidget(scroll)

    @staticmethod
    def _load() -> dict:
        path = os.path.join("data", "theory", "theory_all.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"title": "Общая теория", "sections": []}