import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView,
    QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
    QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from core.auth import check as auth_check
from core.backup import all_deleted, delete_backup
from core.brute import brute as brute_gen
from core.checksum import compute as compute_checksum
from core.constants import (
    BACKUP_PATHS, EXPECTED_DB_PATH, EXPECTED_ENCRYPTION_KEY,
    EXPECTED_PROGRAM_PATH,
)
from core.crypto import decrypt_db, encrypt_db
from core.registry import Registry
from ui.icon_utils import load_icon


# ============================================================
# Уровень 1 — переборщик паролей
# ============================================================
class BruteDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Переборщик паролей")
        self.setWindowIcon(load_icon("key"))
        self.resize(520, 220)
        self.found = False
        self._wait_dialog = None
        self._spinner_label = None
        self._spinner_frame = 0
        self._spinner_frames = ("◴", "◷", "◶", "◵")

        lay = QVBoxLayout(self)

        form = QFormLayout()
        self.login_edit = QLineEdit("admin")
        self.length_spin = QSpinBox()
        self.length_spin.setRange(0, 16)
        self.length_spin.setSpecialValueText("")
        self.length_spin.setValue(0)
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Введите путь к программе")

        form.addRow("Логин:", self.login_edit)
        form.addRow("Длина:", self.length_spin)
        form.addRow("Путь к программе:", self.path_edit)
        lay.addLayout(form)

        run_btn = QPushButton("Перебрать пароль")
        run_btn.setObjectName("primary")
        run_btn.clicked.connect(self._run)
        lay.addWidget(run_btn)

        self._wait_timer = QTimer(self)
        self._wait_timer.setInterval(180)
        self._wait_timer.timeout.connect(self._update_brute_wait)
        self._finish_wait_timer = QTimer(self)
        self._finish_wait_timer.setSingleShot(True)
        self._finish_wait_timer.setInterval(5000)
        self._finish_wait_timer.timeout.connect(self._finish_brute_wait)

    def _run(self):
        length = self.length_spin.value()
        login = self.login_edit.text().strip() or "admin"
        program_path = self.path_edit.text().strip()
        if not program_path:
            QMessageBox.warning(self, "Путь не указан",
                                "Укажите путь к программе.")
            return
        if program_path != EXPECTED_PROGRAM_PATH:
            QMessageBox.warning(self, "Неверный путь",
                                f"Введите путь: {EXPECTED_PROGRAM_PATH}")
            return
        if length == 0:
            QMessageBox.warning(self, "Длина не указана",
                                "Укажите длину пароля.")
            return
        if length != 8:
            QMessageBox.warning(self, "Длина не поддерживается",
                                "Перебор для длины ≠ 8 не поддерживается в демо.")
            return

        self._wait_dialog = QDialog(
            self, Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint
        )
        self._wait_dialog.setWindowTitle("Ожидание")
        self._wait_dialog.setWindowModality(Qt.WindowModal)
        self._wait_dialog.setFixedSize(300, 120)
        wait_layout = QVBoxLayout(self._wait_dialog)
        self._spinner_label = QLabel("◴")
        self._spinner_label.setAlignment(Qt.AlignCenter)
        self._spinner_label.setStyleSheet("font-size: 32px;")
        wait_layout.addWidget(self._spinner_label)
        wait_layout.addWidget(
            QLabel("Выполняется перебор пароля..."), alignment=Qt.AlignCenter
        )
        self._wait_dialog.show()
        self._wait_timer.start()
        self._finish_wait_timer.start()

    def _update_brute_wait(self):
        self._spinner_frame = (self._spinner_frame + 1) % len(
            self._spinner_frames
        )
        self._spinner_label.setText(self._spinner_frames[self._spinner_frame])

    def _finish_brute_wait(self):
        self._wait_timer.stop()
        self._wait_dialog.close()
        self._wait_dialog.deleteLater()
        self._wait_dialog = None
        self._spinner_label = None

        length = self.length_spin.value()
        login = self.login_edit.text().strip() or "admin"
        for candidate in brute_gen(length=length):
            if auth_check(login, candidate):
                self.found = True
                QMessageBox.warning(self, "Готово",
                                    f"Пароль подобран — {candidate}")
                return


class CongratulationsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Поздравляем!")
        self.setWindowIcon(load_icon("itkey"))
        self.setFixedSize(440, 240)

        layout = QVBoxLayout(self)
        self.animation_label = QLabel("★  ✦  ★  ✦  ★")
        self.animation_label.setAlignment(Qt.AlignCenter)
        self.animation_label.setStyleSheet("font-size: 30px;")
        layout.addWidget(self.animation_label)

        title = QLabel("Поздравляем!")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 26px; font-weight: bold;")
        layout.addWidget(title)

        message = QLabel("Вы успешно прошли все 4 уровня!\n Осталось всего-то лишь составить отчет и защитить его.")
        message.setAlignment(Qt.AlignCenter)
        layout.addWidget(message)

        close_button = QPushButton("Ура!")
        close_button.setObjectName("primary")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button)

        self._animation_frames = (
            "★  ✦  ★  ✦  ★",
            "✦  ★  ✦  ★  ✦",
            "✧  ★  ✧  ★  ✧",
            "★  ✧  ★  ✧  ★",
        )
        self._animation_frame = 0
        self._animation_timer = QTimer(self)
        self._animation_timer.setInterval(350)
        self._animation_timer.timeout.connect(self._animate)
        self.finished.connect(self._animation_timer.stop)
        self._animation_timer.start()

    def _animate(self):
        self._animation_frame = (self._animation_frame + 1) % len(
            self._animation_frames
        )
        self.animation_label.setText(
            self._animation_frames[self._animation_frame]
        )


# ============================================================
# Уровень 1 — вход в систему
# ============================================================
class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Вход в систему")
        self.setWindowIcon(load_icon("user-lock"))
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
        self.setWindowIcon(load_icon("hashtag"))
        self.resize(640, 460)
        self.completed = False

        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.method = QComboBox()
        self.method.addItems(["CRC32", "SHA-256", "Паритет"])
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Введите путь к БД из реестра")
        form.addRow("Метод:", self.method)
        form.addRow("Файл БД (путь из реестра):", self.path_edit)
        lay.addLayout(form)

        calc = QPushButton("Вычислить")
        calc.clicked.connect(self._compute)
        lay.addWidget(calc)

        self.result = QLineEdit()
        self.result.setReadOnly(True)
        lay.addWidget(QLabel("Вычисленная КС:"))
        lay.addWidget(self.result)

        lay.addWidget(QLabel("Значение КС в реестре:"))
        self.registry_value = QLineEdit()
        self.registry_value.setPlaceholderText("Введите текущую КС из реестра")
        lay.addWidget(self.registry_value)

        lay.addWidget(QLabel("Новая КС:"))
        self.new_value = QLineEdit()
        self.new_value.setPlaceholderText("Введите рассчитанную КС")
        lay.addWidget(self.new_value)

        replace = QPushButton("Заменить значение в реестре")
        replace.setObjectName("primary")
        replace.clicked.connect(self._replace)
        lay.addWidget(replace)

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.reject)
        lay.addWidget(close_btn)

    def _compute(self):
        path = self.path_edit.text().strip()
        if not path:
            QMessageBox.warning(self, "Путь не указан",
                                "Найдите путь к БД в реестре и введите его.")
            return
        if path != EXPECTED_DB_PATH:
            QMessageBox.warning(self, "Неверный путь",
                                f"Введите путь: {EXPECTED_DB_PATH}")
            return
        if not os.path.isfile(path):
            QMessageBox.warning(self, "Нет файла", f"Файл не найден: {path}")
            return
        with open(path, "rb") as f:
            data = f.read()
        method = {"CRC32": "crc32", "SHA-256": "sha256", "Паритет": "parity"}[self.method.currentText()]
        self.result.setText(compute_checksum(data, method))

    def _replace(self):
        old_val = self.registry_value.text().strip()
        val = self.new_value.text().strip()
        registry_val = self.registry.get(
            "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum"
        )
        if not old_val:
            QMessageBox.warning(self, "Значение КС не указано",
                                "Введите текущее значение КС из реестра.")
            return
        if old_val != registry_val:
            QMessageBox.warning(self, "Старая КС не совпадает",
                                "Введённое значение КС не совпадает с реестром.")
            return
        if not val:
            QMessageBox.warning(self, "Пусто",
                                "Введите новую рассчитанную КС.")
            return
        self.registry.set_value(
            "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum", val
        )
        self.registry_value.setText(val)
        self.completed = True
        QMessageBox.information(self, "Готово", "Значение КС заменено в реестре.")


# ============================================================
# Уровень 2/4 — редактор реестра (все 7 корневых ветвей)
# ============================================================
class RegistryEditorDialog(QDialog):
    def __init__(self, registry: Registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.setWindowTitle("Редактор реестра")
        self.setWindowIcon(load_icon("list-tree"))
        self.resize(820, 560)
        self.completed = False

        lay = QVBoxLayout(self)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Ключ / параметр", "Значение"])
        self.tree.header().setSectionResizeMode(QHeaderView.Stretch)
        self.tree.itemClicked.connect(self._on_click)
        lay.addWidget(self.tree, 1)

        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self._load)
        lay.addWidget(refresh)

        self.delete_backup_button = QPushButton("Удалить")
        self.delete_backup_button.clicked.connect(self._delete_selected_backup)
        self.delete_backup_button.hide()
        lay.addWidget(self.delete_backup_button)

        self._load()

    def _load(self):
        self.delete_backup_button.hide()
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
        self.delete_backup_button.hide()
        if item.data(0, Qt.UserRole) == "value":
            if item.text(0) in ("Backup1", "Backup2"):
                self.delete_backup_button.setProperty("backup_path", item.text(1))
                self.delete_backup_button.setProperty(
                    "registry_path",
                    "HKEY_CURRENT_USER\\Software\\ITKey\\" + item.text(0),
                )
                self.delete_backup_button.show()
                return
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(item.text(1))
            QMessageBox.information(self, "Скопировано", item.text(1))

    def _delete_selected_backup(self):
        path = self.delete_backup_button.property("backup_path")
        registry_path = self.delete_backup_button.property("registry_path")
        if not path or not registry_path:
            return

        message = delete_backup(path)
        if not self.registry.delete_value(registry_path):
            QMessageBox.warning(
                self, "Реестр", "Не удалось удалить путь резервной копии из реестра."
            )
        QMessageBox.information(self, "Резервная копия", message)
        self.delete_backup_button.hide()
        self._load()
        if all_deleted():
            self.completed = True


# ============================================================
# Уровень 4 — шифрование БД
# ============================================================
class DbCryptoDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Алгоритм шифрования БД")
        self.setWindowIcon(load_icon("key"))
        self.resize(560, 220)

        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.path_edit = QLineEdit(EXPECTED_DB_PATH)
        form.addRow("Путь к БД:", self.path_edit)
        self.serial_edit = QLineEdit(EXPECTED_ENCRYPTION_KEY)
        form.addRow("Ключ шифрования:", self.serial_edit)
        lay.addLayout(form)

        btn = QPushButton("Зашифровать")
        btn.setObjectName("primary")
        btn.clicked.connect(self._encrypt)
        lay.addWidget(btn)

    def _encrypt(self):
        db_path = self.path_edit.text().strip()
        encryption_key = self.serial_edit.text().strip()
        if db_path != EXPECTED_DB_PATH:
            QMessageBox.warning(self, "Неверный путь",
                                f"Введите путь: {EXPECTED_DB_PATH}")
            return
        if encryption_key != EXPECTED_ENCRYPTION_KEY:
            QMessageBox.warning(self, "Неверный ключ",
                                "Введите правильный ключ шифрования.")
            return
        msg = encrypt_db(encryption_key, db_path)
        QMessageBox.information(self, "Результат", msg)


# ============================================================
# Уровень 4 — расшифровка БД
# ============================================================
class DbDecryptDialog(QDialog):
    def __init__(self, registry: Registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.setWindowTitle("Расшифровка БД")
        self.setWindowIcon(load_icon("lock-open"))
        self.resize(640, 340)
        self.completed = False

        lay = QVBoxLayout(self)
        form = QFormLayout()

        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Введите путь к БД")
        form.addRow("Путь к БД:", self.path_edit)

        self.key_edit = QLineEdit()
        self.key_edit.setPlaceholderText("Введите ключ шифрования")
        form.addRow("Ключ шифрования:", self.key_edit)

        lay.addLayout(form)

        btn = QPushButton("Расшифровать")
        btn.setObjectName("primary")
        btn.clicked.connect(self._decrypt)
        lay.addWidget(btn)

        self.log = QLabel("")
        self.log.setWordWrap(True)
        lay.addWidget(self.log)

    def _publish_backup_paths(self):
        registry_key = "HKEY_CURRENT_USER\\Software\\ITKey"
        self.registry.set_value(f"{registry_key}\\Backup1", BACKUP_PATHS[0])
        self.registry.set_value(f"{registry_key}\\Backup2", BACKUP_PATHS[1])
        path1 = self.registry.get(f"{registry_key}\\Backup1")
        path2 = self.registry.get(f"{registry_key}\\Backup2")
        if not path1 or not path2:
            raise RuntimeError("Не удалось сохранить пути резервных копий в реестр.")
        return (
            "База расшифрована, найдены резервные копии (2)\n"
            f"Путь 1: {path1}\n"
            f"Путь 2: {path2}"
        )

    def _decrypt(self):
        db_path = self.path_edit.text().strip()
        encryption_key = self.key_edit.text().strip()
        if not db_path:
            QMessageBox.warning(self, "Путь не указан", "Введите путь к БД.")
            return
        if db_path != EXPECTED_DB_PATH:
            QMessageBox.warning(self, "Неверный путь",
                                f"Введите путь: {EXPECTED_DB_PATH}")
            return
        if not encryption_key:
            QMessageBox.warning(self, "Ключ не указан", "Введите ключ шифрования.")
            return
        if encryption_key != EXPECTED_ENCRYPTION_KEY:
            QMessageBox.warning(self, "Неверный ключ",
                                "Введите правильный ключ шифрования.")
            return
        msg = decrypt_db(encryption_key, db_path)
        if msg.startswith("БД расшифрована") or msg == "Зашифрованная БД не найдена":
            msg = self._publish_backup_paths()
            self.completed = True
        self.log.setText(msg)
        if self.completed:
            QMessageBox.information(self, "Готово", msg)


# ============================================================
# Уровень 3 — поиск и удаление резервных копий
# ============================================================
class BackupSearchDialog(QDialog):
    def __init__(self, registry: Registry, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.setWindowTitle("Поиск резервных копий")
        self.setWindowIcon(load_icon("database-search"))
        self.resize(640, 280)

        lay = QVBoxLayout(self)

        path1 = self.registry.get("HKEY_CURRENT_USER\\Software\\ITKey\\Backup1")
        path2 = self.registry.get("HKEY_CURRENT_USER\\Software\\ITKey\\Backup2")
        self.paths_label = QLabel(
            f"Путь 1: {path1 or 'не найден'}\n"
            f"Путь 2: {path2 or 'не найден'}"
        )
        self.paths_label.setWordWrap(True)
        lay.addWidget(self.paths_label)

        if not path1 or not path2:
            instruction = QLabel(
                "Пройдите уровень 4, чтобы открыть пути к резервным копиям."
            )
            instruction.setWordWrap(True)
            lay.addWidget(instruction)

        delete_instruction = QLabel(
            "Перейдите в реестр и удалите резервные копии"
        )
        delete_instruction.setWordWrap(True)
        lay.addWidget(delete_instruction)

        close = QPushButton("Закрыть")
        close.clicked.connect(self.accept)
        lay.addWidget(close)
