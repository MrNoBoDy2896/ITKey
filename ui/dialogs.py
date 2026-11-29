import os
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
    QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from core.auth import check as auth_check
from core.backup import all_deleted, delete_backup, list_backups
from core.brute import brute as brute_gen
from core.checksum import compute as compute_checksum
from core.crypto import decrypt_db, encrypt_db
from core.registry import Registry


# ============================================================
# Уровень 1 — переборщик паролей
# ============================================================
class BruteDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Переборщик паролей")
        self.resize(520, 220)
        self.found = False

        lay = QVBoxLayout(self)

        form = QFormLayout()
        self.login_edit = QLineEdit("admin")
        self.length_spin = QSpinBox()
        self.length_spin.setRange(0, 16)
        self.length_spin.setSpecialValueText("")
        self.length_spin.setValue(0)
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Путь к программе (обязательно)")
        browse = QPushButton("…")
        browse.setFixedWidth(30)
        browse.clicked.connect(self._browse)
        path_row = QHBoxLayout()
        path_row.addWidget(self.path_edit)
        path_row.addWidget(browse)

        form.addRow("Логин:", self.login_edit)
        form.addRow("Длина:", self.length_spin)
        form.addRow("Путь:", path_row)
        lay.addLayout(form)

        run_btn = QPushButton("Начать перебор")
        run_btn.setObjectName("primary")
        run_btn.clicked.connect(self._run)
        lay.addWidget(run_btn)

    def _browse(self):
        p, _ = QFileDialog.getOpenFileName(self, "Выберите программу")
        if p:
            self.path_edit.setText(p)

    def _run(self):
        length = self.length_spin.value()
        login = self.login_edit.text().strip() or "admin"
        program_path = self.path_edit.text().strip()
        if not program_path:
            QMessageBox.warning(self, "Путь не указан",
                                "Укажите путь к программе.")
            return
        if not os.path.isfile(program_path):
            QMessageBox.warning(self, "Файл не найден",
                                "Указанный путь к программе не существует.")
            return
        if length == 0:
            QMessageBox.warning(self, "Длина не указана",
                                "Укажите длину пароля.")
            return
        if length != 8:
            QMessageBox.warning(self, "Длина не поддерживается",
                                "Перебор для длины ≠ 8 не поддерживается в демо.")
            return
        for candidate in brute_gen(length=length):
            if auth_check(login, candidate):
                self.found = True
                time.sleep(5)  # пауза, чтобы пользователь успел увидеть найденный пароль
                QMessageBox.warning(self, "Готово",
                                    f"Пароль подобран — {candidate}")
                return


# ============================================================
# Уровень 1 — вход в систему
# ============================================================
class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Вход в систему")
        self.resize(360, 160)
        self.ok = False

        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.login_edit = QLineEdit("admin")
        self.pass_edit = QLineEdit()
        self.pass_edit.setEchoMode(QLineEdit.Password)
        form.addRow("Логин:", self.login_edit)
        form.addRow("Пароль:", self.pass_edit)
        lay.addLayout(form)

        btn = QPushButton("Войти")
        btn.setObjectName("primary")
        btn.clicked.connect(self._on_login)
        lay.addWidget(btn)

    def _on_login(self):
        if auth_check(self.login_edit.text(), self.pass_edit.text()):
            self.ok = True
            QMessageBox.information(self, "Успех", "Вход выполнен.")
            self.accept()
        else:
            QMessageBox.warning(self, "Ошибка", "Неверный логин или пароль.")


# ============================================================
# Уровень 2 — алгоритм вычисления КС
# ============================================================
class ChecksumDialog(QDialog):
    def __init__(self, registry: Registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.setWindowTitle("Алгоритм вычисления КС")
        self.resize(640, 460)
        self.done = False

        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.method = QComboBox()
        self.method.addItems(["CRC32", "SHA-256", "Паритет"])
        self.path_edit = QLineEdit("data/db/itkey.db")
        browse = QPushButton("…")
        browse.setFixedWidth(30)
        browse.clicked.connect(self._browse)
        path_row = QHBoxLayout()
        path_row.addWidget(self.path_edit)
        path_row.addWidget(browse)
        form.addRow("Метод:", self.method)
        form.addRow("Файл БД:", path_row)
        lay.addLayout(form)

        calc = QPushButton("Вычислить")
        calc.clicked.connect(self._compute)
        lay.addWidget(calc)

        self.result = QLineEdit()
        self.result.setReadOnly(True)
        lay.addWidget(QLabel("Вычисленная КС:"))
        lay.addWidget(self.result)

        lay.addWidget(QLabel("Значение КС в реестре (клик → копировать → заменить):"))
        self.reg_value = QLineEdit(
            self.registry.get("HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum") or ""
        )
        self.reg_value.setReadOnly(True)
        self.reg_value.mousePressEvent = self._copy_reg  # type: ignore[assignment]
        lay.addWidget(self.reg_value)

        self.new_value = QLineEdit()
        self.new_value.setPlaceholderText("Введите новую КС (CRC32)")
        lay.addWidget(self.new_value)

        replace = QPushButton("Заменить значение в реестре")
        replace.setObjectName("primary")
        replace.clicked.connect(self._replace)
        lay.addWidget(replace)

    def _browse(self):
        p, _ = QFileDialog.getOpenFileName(self, "Выберите файл БД")
        if p:
            self.path_edit.setText(p)

    def _compute(self):
        path = self.path_edit.text().strip()
        if not os.path.exists(path):
            QMessageBox.warning(self, "Нет файла", f"Файл не найден: {path}")
            return
        with open(path, "rb") as f:
            data = f.read()
        method = {"CRC32": "crc32", "SHA-256": "sha256", "Паритет": "parity"}[self.method.currentText()]
        self.result.setText(compute_checksum(data, method))

    def _copy_reg(self, _event):
        QMessageBox.information(self, "Контрольная сумма скопирована",
                                self.reg_value.text())

    def _replace(self):
        val = self.new_value.text().strip()
        if not val:
            QMessageBox.warning(self, "Пусто", "Введите новую КС.")
            return
        self.registry.set_value(
            "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum", val
        )
        self.reg_value.setText(val)
        self.done = True
        QMessageBox.information(self, "Готово", "Значение КС заменено в реестре.")


# ============================================================
# Уровень 2/4 — редактор реестра (все 7 корневых ветвей)
# ============================================================
class RegistryEditorDialog(QDialog):
    def __init__(self, registry: Registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.setWindowTitle("Редактор реестра")
        self.resize(820, 560)

        lay = QVBoxLayout(self)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Ключ / параметр", "Значение"])
        self.tree.itemClicked.connect(self._on_click)
        lay.addWidget(self.tree, 1)

        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self._load)
        lay.addWidget(refresh)

        self._load()

    def _load(self):
        self.tree.clear()
        self._build(self.tree.invisibleRootItem(), self.registry.data)

    def _build(self, parent_item, node: dict):
        for key, value in node.items():
            if isinstance(value, dict):
                item = QTreeWidgetItem([key, ""])
                parent_item.addChild(item)
                self._build(item, value)
            else:
                item = QTreeWidgetItem([key, str(value)])
                item.setData(0, Qt.UserRole, "value")
                parent_item.addChild(item)

    def _on_click(self, item: QTreeWidgetItem, _col: int):
        # клик по значению → копирование в буфер с warning-окном
        if item.data(0, Qt.UserRole) == "value":
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(item.text(1))
            QMessageBox.information(self, "Скопировано", item.text(1))


# ============================================================
# Уровень 4 — шифрование БД
# ============================================================
class DbCryptoDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Алгоритм шифрования БД")
        self.resize(560, 220)

        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.path_edit = QLineEdit("data/db/itkey.db")
        browse = QPushButton("…")
        browse.setFixedWidth(30)
        browse.clicked.connect(self._browse)
        row = QHBoxLayout()
        row.addWidget(self.path_edit)
        row.addWidget(browse)
        form.addRow("Путь к БД:", row)
        self.serial_edit = QLineEdit("WD-WCC4N1234567")
        form.addRow("Серийник винчестера:", self.serial_edit)
        lay.addLayout(form)

        btn = QPushButton("Зашифровать")
        btn.setObjectName("primary")
        btn.clicked.connect(self._encrypt)
        lay.addWidget(btn)

    def _browse(self):
        p, _ = QFileDialog.getOpenFileName(self, "Выберите БД")
        if p:
            self.path_edit.setText(p)

    def _encrypt(self):
        msg = encrypt_db(self.serial_edit.text().strip(), self.path_edit.text().strip())
        QMessageBox.information(self, "Результат", msg)


# ============================================================
# Уровень 4 — расшифровка БД
# ============================================================
class DbDecryptDialog(QDialog):
    def __init__(self, registry: Registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.setWindowTitle("Расшифровка БД")
        self.resize(640, 280)
        self.done = False

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.path_edit = QLineEdit(
            self.registry.get("HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Path") or "data/db/itkey.db"
        )
        self.path_edit.setReadOnly(True)
        self.path_edit.mousePressEvent = self._copy_path  # type: ignore[assignment]
        form.addRow("Путь к БД (клик → копировать):", self.path_edit)

        self.serial_edit = QLineEdit(
            self.registry.get("HKEY_LOCAL_MACHINE\\HARDWARE\\DEVICEMAP\\HarddiskSerial") or ""
        )
        self.serial_edit.setReadOnly(True)
        self.serial_edit.mousePressEvent = self._copy_serial  # type: ignore[assignment]
        form.addRow("Серийник винчестера (клик → копировать):", self.serial_edit)

        lay.addLayout(form)

        btn = QPushButton("Расшифровать")
        btn.setObjectName("primary")
        btn.clicked.connect(self._decrypt)
        lay.addWidget(btn)

        self.log = QLabel("")
        self.log.setWordWrap(True)
        lay.addWidget(self.log)

    def _copy_path(self, _e):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.path_edit.text())
        QMessageBox.information(self, "Скопировано", "Путь к БД скопирован")

    def _copy_serial(self, _e):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.serial_edit.text())
        QMessageBox.information(self, "Скопировано", "Серийный номер скопирован")

    def _decrypt(self):
        msg = decrypt_db(self.serial_edit.text().strip(), self.path_edit.text().strip())
        self.log.setText(msg)
        if msg.startswith("БД расшифрована"):
            self.done = True
            QMessageBox.information(self, "Готово", msg)


# ============================================================
# Уровень 3 — поиск и удаление резервных копий
# ============================================================
class BackupSearchDialog(QDialog):
    def __init__(self, registry: Registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.setWindowTitle("Поиск резервных копий")
        self.resize(720, 460)
        self.done = False

        lay = QVBoxLayout(self)

        self.paths_label = QLabel(
            "Пути к резервным копиям (клик → копировать):\n" +
            (self.registry.get("HKEY_CURRENT_USER\\Software\\ITKey\\BackupPaths") or "—")
        )
        self.paths_label.setWordWrap(True)
        self.paths_label.mousePressEvent = self._copy_paths  # type: ignore[assignment]
        lay.addWidget(self.paths_label)

        self.list = QListWidget()
        lay.addWidget(self.list, 1)

        refresh = QPushButton("Поиск резервных копий")
        refresh.setObjectName("primary")
        refresh.clicked.connect(self._refresh)
        lay.addWidget(refresh)

        delete = QPushButton("Удалить выбранную копию")
        delete.clicked.connect(self._delete_selected)
        lay.addWidget(delete)

        self._refresh()

    def _copy_paths(self, _e):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(
            self.registry.get("HKEY_CURRENT_USER\\Software\\ITKey\\BackupPaths") or ""
        )
        QMessageBox.information(self, "Скопировано", "Путь к резервной копии скопирован")

    def _refresh(self):
        self.list.clear()
        backups = list_backups()
        for b in backups:
            self.list.addItem(QListWidgetItem(b))
        if not backups:
            self.list.addItem(QListWidgetItem("Резервные копии удалены"))
            self.done = True
            self.accept()

    def _delete_selected(self):
        item = self.list.currentItem()
        if not item:
            QMessageBox.warning(self, "Выбор", "Выберите файл для удаления.")
            return
        msg = delete_backup(item.text())
        QMessageBox.information(self, "Готово", msg)
        self._refresh()