"""Login and administrator-only application settings."""
import os
import sqlite3

from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QLabel, QLineEdit, QMessageBox,
    QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout,
)

from core.registry import Registry
from core.settings import (
    ENCRYPTION_METHODS, HARDWARE_IDENTIFIERS, configure_backups,
    load_settings, save_settings,
)


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Вход в ITKey")
        self.setModal(True)
        self.role = None

        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.login_edit = QLineEdit()
        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.Password)
        form.addRow("Логин:", self.login_edit)
        form.addRow("Пароль:", self.password_edit)
        layout.addLayout(form)

        login_button = QPushButton("Войти")
        login_button.setObjectName("primary")
        login_button.clicked.connect(self._authenticate)
        layout.addWidget(login_button)
        self.password_edit.returnPressed.connect(self._authenticate)

    def _authenticate(self):
        credentials = {
            ("stud", "stud"): "student",
            ("admin", "ITKey_admin"): "admin",
        }
        self.role = credentials.get(
            (self.login_edit.text(), self.password_edit.text())
        )
        if self.role:
            self.accept()
            return
        QMessageBox.warning(self, "Ошибка входа", "Неверный логин или пароль.")
        self.password_edit.clear()


class AdminSettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Настройки администратора")
        self.resize(660, 560)
        self.saved = False
        self.settings = load_settings()
        self.registry = Registry()

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.backup_count = QSpinBox()
        self.backup_count.setRange(1, 10)
        self.backup_count.setValue(len(self.settings["backup_paths"]))
        form.addRow("Количество резервных копий:", self.backup_count)

        self.backup_paths = QPlainTextEdit()
        self.backup_paths.setPlaceholderText("Один адрес резервирования на строку")
        self.backup_paths.setPlainText("\n".join(self.settings["backup_paths"]))
        form.addRow("Адреса резервирования:", self.backup_paths)

        self.encryption_method = QComboBox()
        self.method_by_label = {
            label: method for label, method in ENCRYPTION_METHODS.items()
        }
        for label in self.method_by_label:
            self.encryption_method.addItem(label)
        current_method = self.settings["encryption_method"]
        method_label = next(
            label for label, method in self.method_by_label.items()
            if method == current_method
        )
        self.encryption_method.setCurrentText(method_label)
        form.addRow("Метод шифрования БД:", self.encryption_method)

        self.hardware_identifier = QComboBox()
        self.hardware_identifier.addItems(HARDWARE_IDENTIFIERS)
        self.hardware_identifier.setCurrentText(
            self.settings["hardware_identifier"]
        )
        form.addRow("Аппаратный ключ:", self.hardware_identifier)
        self.hardware_value = QLabel()
        form.addRow("Серийный номер:", self.hardware_value)
        layout.addLayout(form)

        self.backup_count.valueChanged.connect(self._resize_path_list)
        self.hardware_identifier.currentTextChanged.connect(
            self._show_hardware_value
        )
        self._show_hardware_value(self.hardware_identifier.currentText())

        save_button = QPushButton("Сохранить настройки")
        save_button.setObjectName("primary")
        save_button.clicked.connect(self._save)
        layout.addWidget(save_button)

        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(self.reject)
        layout.addWidget(close_button)

    def _resize_path_list(self, count: int):
        paths = [
            path.strip()
            for path in self.backup_paths.toPlainText().splitlines()
            if path.strip()
        ]
        defaults = self.settings["backup_paths"]
        while len(paths) < count:
            index = len(paths)
            if index < len(defaults):
                paths.append(defaults[index])
            else:
                paths.append(os.path.join(
                    "data", "db", "backups", f"backup_{index + 1}.db"
                ))
        self.backup_paths.setPlainText("\n".join(paths[:count]))

    def _show_hardware_value(self, identifier: str):
        value = self.registry.get(
            "HKEY_LOCAL_MACHINE\\HARDWARE\\DEVICEMAP\\" + identifier
        )
        self.hardware_value.setText(str(value or "В реестре не найдено"))

    def _save(self):
        paths = [
            path.strip()
            for path in self.backup_paths.toPlainText().splitlines()
            if path.strip()
        ]
        if len(paths) != self.backup_count.value():
            QMessageBox.warning(
                self, "Количество адресов",
                "Число адресов должно совпадать с количеством резервных копий.",
            )
            return

        settings = {
            "backup_paths": paths,
            "encryption_method": self.method_by_label[
                self.encryption_method.currentText()
            ],
            "hardware_identifier": self.hardware_identifier.currentText(),
        }
        try:
            configure_backups(settings)
            save_settings(settings)
        except (OSError, sqlite3.Error, ValueError, RuntimeError) as error:
            QMessageBox.critical(
                self, "Не удалось сохранить настройки", str(error)
            )
            return

        self.settings = settings
        self.saved = True
        QMessageBox.information(
            self, "Настройки сохранены",
            "Параметры резервирования и шифрования сохранены. "
            "Для применения в учебном режиме перезапустите приложение.",
        )
