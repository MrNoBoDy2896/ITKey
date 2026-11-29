from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
    QVBoxLayout,
)

from core.auth import check as auth_check
from ui.icon_utils import load_icon


class LoginDialog(QDialog):
    """Вход в систему.

    Логин предзаполнен 'admin' (редактируемый), пароль — пустое поле.
    При успехе self.ok = True.
    """

    def __init__(self, parent=None, first_entry: bool = False):
        super().__init__(parent)
        self.setWindowTitle("Вход в систему")
        self.setWindowIcon(load_icon("user-lock"))
        self.resize(400, 220)
        self.ok = False
        self.first_entry = first_entry

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("<h3>Вход в систему</h3>"))

        if first_entry:
            hint = QLabel(
                "Для доступа к уровню 1 требуется аутентификация.<br>"
                "Пароль можно подобрать в инструменте «Переборщик паролей»."
            )
            hint.setWordWrap(True)
            hint.setObjectName("warning")
            lay.addWidget(hint)

        form = QFormLayout()
        self.login_edit = QLineEdit("admin")
        self.login_edit.setPlaceholderText("логин")
        self.pass_edit = QLineEdit()
        self.pass_edit.setEchoMode(QLineEdit.Password)
        self.pass_edit.setPlaceholderText("пароль")
        form.addRow("Логин:", self.login_edit)
        form.addRow("Пароль:", self.pass_edit)
        lay.addLayout(form)

        btn = QPushButton("Войти")
        btn.setObjectName("primary")
        btn.setDefault(True)
        btn.clicked.connect(self._on_login)
        lay.addWidget(btn)

        # Enter в поле пароля = «Войти»
        self.pass_edit.returnPressed.connect(self._on_login)

    def _on_login(self):
        if auth_check(self.login_edit.text(), self.pass_edit.text()):
            self.ok = True
            self.accept()
        else:
            QMessageBox.warning(self, "Ошибка", "Неверный логин или пароль.")
            self.pass_edit.selectAll()
            self.pass_edit.setFocus()