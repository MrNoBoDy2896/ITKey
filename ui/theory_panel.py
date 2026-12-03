import json
import os
import sys

from PySide6.QtCore import Qt, Signal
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
        title = QLabel(
            f"<h2>{data.get('title') or data.get('document_title') or f'Уровень {level}'}</h2>"
        )
        title.setWordWrap(True)
        lay.addWidget(title)

        for sec in data.get("sections", []):
            h = QLabel(f"<b>{sec.get('h') or sec.get('title', '')}</b>")
            h.setWordWrap(True)
            lay.addWidget(h)

            content = sec.get("p")
            if content is None:
                content = sec.get("content", "")

            if isinstance(content, list):
                paragraphs = content
            else:
                paragraphs = [content]

            for paragraph in paragraphs:
                p = QLabel(str(paragraph))
                p.setWordWrap(True)
                p.setTextInteractionFlags(Qt.TextSelectableByMouse)
                lay.addWidget(p)

        conclusion = data.get("conclusion")
        if conclusion:
            heading = QLabel("<b>Заключение</b>")
            lay.addWidget(heading)
            paragraph = QLabel(conclusion)
            paragraph.setWordWrap(True)
            paragraph.setTextInteractionFlags(Qt.TextSelectableByMouse)
            lay.addWidget(paragraph)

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
        if hasattr(sys, "_MEIPASS"):
            base_path = sys._MEIPASS
        else:
            base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(base_path, "data", "theory", f"theory_level{level}.json")
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {"title": f"Уровень {level}", "sections": []}