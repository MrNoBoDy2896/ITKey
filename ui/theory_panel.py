import json
import os

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from core.progress import Progress


class TheoryPanel(QWidget):
    """Теория уровня + переход к тесту / практике.

    Состояние (пройден ли тест, закрыт ли уровень) читается из Progress,
    панель создаётся заново при каждом входе на уровень.
    """

    test_requested = Signal()
    practice_requested = Signal()
    back_requested = Signal()

    def __init__(self, level: int, progress: Progress, parent=None):
        super().__init__(parent)
        self.level = level
        self.progress = progress

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(8)

        # ---- верхняя строка: назад + заголовок ----
        top = QHBoxLayout()
        back = QPushButton("← Назад")
        back.setFixedWidth(90)
        back.clicked.connect(self.back_requested.emit)
        top.addWidget(back)
        top.addStretch()
        outer.addLayout(top)

        # ---- скролл с теорией ----
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setSpacing(10)

        data = self._load_theory(level)
        title = QLabel(f"<h2>{data.get('title', f'Уровень {level}')}</h2>")
        title.setWordWrap(True)
        lay.addWidget(title)

        for sec in data.get("sections", []):
            h = QLabel(f"<b>{sec.get('h', '')}</b>")
            h.setWordWrap(True)
            p = QLabel(sec.get("p", ""))
            p.setWordWrap(True)
            lay.addWidget(h)
            lay.addWidget(p)

        lay.addStretch()

        # ---- статус уровня ----
        if self.progress.level_done(level):
            status = QLabel("✔ Уровень пройден")
            status.setObjectName("ok")
            lay.addWidget(status)
        elif self.progress.test_passed(level):
            status = QLabel("Тест пройден — доступна практика")
            status.setObjectName("warning")
            lay.addWidget(status)

        # ---- кнопки действий ----
        actions = QHBoxLayout()

        test_btn = QPushButton("Перейти к тесту")
        test_btn.setObjectName("primary")
        test_btn.clicked.connect(self.test_requested.emit)
        actions.addWidget(test_btn)

        if (
            self.progress.test_passed(level)
            or self.progress.level_done(level)
            or level == 4
        ):
            practice_btn = QPushButton("Перейти к практике")
            practice_btn.setObjectName("primary")
            practice_btn.clicked.connect(self.practice_requested.emit)
            actions.addWidget(practice_btn)

        actions.addStretch()
        lay.addLayout(actions)

        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

    @staticmethod
    def _load_theory(level: int) -> dict:
        path = os.path.join("data", "theory", f"theory_level{level}.json")
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"title": f"Уровень {level}", "sections": []}