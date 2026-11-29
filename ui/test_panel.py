import json
import os

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup, QLabel, QMessageBox, QPushButton, QRadioButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from core.progress import Progress


class TestPanel(QWidget):
    back_to_theory = Signal()
    passed = Signal()

    def __init__(self, level: int, progress: Progress, parent=None):
        super().__init__(parent)
        self.level = level
        self.progress = progress
        self.questions = self._load_questions(level)
        self.selected_answers: dict[int, int] = self._restore()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setSpacing(14)

        title = QLabel(f"<h2>Тест — уровень {level}</h2>")
        lay.addWidget(title)

        self.groups: list[QButtonGroup] = []
        for i, q in enumerate(self.questions):
            box = QLabel(f"<b>{i + 1}. {q['q']}</b>")
            box.setWordWrap(True)
            lay.addWidget(box)

            grp = QButtonGroup(self)
            grp.setExclusive(True)
            for j, opt in enumerate(q["options"]):
                rb = QRadioButton(opt)
                rb.setProperty("qidx", i)
                rb.setProperty("oidx", j)
                if self.selected_answers.get(i) == j:
                    rb.setChecked(True)
                grp.addButton(rb, j)
                lay.addWidget(rb)
            grp.buttonClicked.connect(self._on_answer)
            self.groups.append(grp)

        lay.addStretch()

        submit = QPushButton("Проверить")
        submit.setObjectName("primary")
        submit.clicked.connect(self._on_submit)
        lay.addWidget(submit)

        back = QPushButton("Назад к теории")
        back.clicked.connect(self._on_back)
        lay.addWidget(back)

        scroll.setWidget(inner)
        outer.addWidget(scroll)

    # ---- persistence ----
    def _state_key(self) -> str:
        return f"answers_level{self.level}"

    def _restore(self) -> dict[int, int]:
        raw = self.progress.state.get(self._state_key(), {})
        # JSON хранит ключи строками — приводим к int
        return {int(k): int(v) for k, v in raw.items()}

    def _save(self):
        # сохраняем на каждое изменение, чтобы «назад к теории» не терял выбор
        self.progress.state[self._state_key()] = {
            str(k): v for k, v in self.selected_answers.items()
        }
        self.progress.save()

    def _on_answer(self, btn: QRadioButton):
        qidx = btn.property("qidx")
        oidx = btn.property("oidx")
        self.selected_answers[qidx] = oidx
        self._save()

    def _on_back(self):
        self._save()
        self.back_to_theory.emit()

    def _on_submit(self):
        if len(self.selected_answers) < len(self.questions):
            QMessageBox.warning(self, "Не всё отвечено",
                                "Ответьте на все вопросы теста.")
            return
        correct = 0
        for i, q in enumerate(self.questions):
            if self.selected_answers.get(i) == q["answer"]:
                correct += 1
        total = len(self.questions)
        if correct == total:
            self.progress.state.pop(self._state_key(), None)
            self.progress.save()
            QMessageBox.information(self, "Тест пройден",
                                    f"Верно {correct}/{total}. Уровень открыт.")
            self.passed.emit()
        else:
            QMessageBox.warning(self, "Попробуйте снова",
                                f"Верно {correct}/{total}. Нужно {total}/{total}.")

    @staticmethod
    def _load_questions(level: int) -> list[dict]:
        path = os.path.join("data", "tests", f"test_level{level}.json")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f).get("questions", [])
        return []