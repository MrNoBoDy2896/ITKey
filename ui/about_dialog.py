import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

APP_VERSION = "1.0.0"
APP_AUTHORS = (
    "Программа разработана студентами СПБГТИ (ТУ), "
    "кафедры САПРиУ группы 433 Александрычевой Алёной и Тарасовым Артёмом в 2026 г."
)


class AboutDialog(QDialog):
    """Ознакомительное окно «О программе ITKey».

    Содержит: версию, авторов, назначение, уровни, стек,
    инструкцию и копируемое поле «Путь к программе».
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("О программе ITKey")
        self.resize(860, 580)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setSpacing(10)

        # ---- заголовок ----
        title = QLabel("<h2>ITKey</h2>")
        title.setAlignment(Qt.AlignLeft)
        lay.addWidget(title)

        lay.addWidget(QLabel(f"<b>Версия:</b> {APP_VERSION}"))

        # ---- авторы ----
        authors = QLabel(APP_AUTHORS)
        authors.setWordWrap(True)
        authors.setObjectName("warning")  # подсветка, как у важных плашек
        lay.addWidget(authors)

        # ---- назначение ----
        lay.addWidget(QLabel(
            "<b>Назначение:</b> обучающий тренажёр по информационной "
            "безопасности. 4 уровня с теорией, тестом и практикой."
        ))

        # ---- уровни ----
        lay.addWidget(QLabel("<b>Уровни:</b>"))
        levels = QLabel(
            "1. Идентификация и аутентификация — парольная защита, биометрия, ЭЦП.<br>"
            "2. Контроль целостности БД и реестр — паритет, CRC, хеш, ветви реестра.<br>"
            "3. Резервное копирование БД — полное, инкрементальное, дифференциальное.<br>"
            "4. Криптография и защита от НСД — шифры, подсистемы защиты, «железо»."
        )
        levels.setWordWrap(True)
        lay.addWidget(levels)

        # ---- стек ----
        lay.addWidget(QLabel("<b>Стек:</b>"))
        lay.addWidget(QLabel("Python 3.10+, PySide6, sqlite3, cryptography (Fernet/AES)."))

        # ---- путь к программе (копируемое) ----
        lay.addWidget(QLabel("<b>Путь к программе:</b>"))
        self.path_edit = QLineEdit(self._program_path())
        self.path_edit.setReadOnly(True)
        self.path_edit.setCursorPosition(0)
        self.path_edit.setToolTip("Клик — скопировать путь в буфер обмена")
        self.path_edit.mousePressEvent = self._copy_path  # type: ignore[assignment]

        path_row = QHBoxLayout()
        path_row.addWidget(self.path_edit, 1)
        copy_btn = QPushButton("Копировать")
        copy_btn.setFixedWidth(110)
        copy_btn.clicked.connect(self._copy_path_button)
        path_row.addWidget(copy_btn)
        lay.addLayout(path_row)

        # ---- инструкция ----
        lay.addWidget(QLabel("<b>Как пользоваться:</b>"))
        howto = QLabel(
            "Выберите уровень слева → прочитайте теорию → пройдите тест "
            "(5 вопросов) → откроются инструменты в шапке → выполните практику. "
            "Уровни открываются последовательно."
        )
        howto.setWordWrap(True)
        lay.addWidget(howto)

        # ---- сброс ----
        lay.addWidget(QLabel("<b>Сброс прогресса:</b>"))
        lay.addWidget(QLabel("Удалите файл <code>data/progress.json</code> и перезапустите."))

        lay.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        # ---- закрыть ----
        btn = QPushButton("Закрыть")
        btn.clicked.connect(self.accept)
        outer.addWidget(btn)

    # ---------- путь и копирование ----------
    @staticmethod
    def _program_path() -> str:
        """Абсолютный путь к main.py (точке входа приложения)."""
        # AboutDialog лежит в ui/, main.py — на уровень выше
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base, "main.py")

    def _copy_path(self, _event):
        QApplication.clipboard().setText(self.path_edit.text())
        QMessageBox.information(self, "Скопировано", "Путь к программе скопирован")

    def _copy_path_button(self):
        self._copy_path(None)