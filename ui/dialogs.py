import json
import os
import sqlite3

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
    QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout,
)

from core.auth import check as auth_check
from core.backup import all_deleted, delete_backup, delete_backup_reference
from core.brute import brute as brute_gen
from core.checksum import compute as compute_checksum
from core.constants import (
    DATABASE_CHECKSUM_METHOD, DATABASE_PATH, EXPECTED_PROGRAM_PATH,
)
from core.crypto import decrypt_db
from core.registry import Registry
from core.settings import ENCRYPTION_METHODS, load_settings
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
        self._attempt_length = 0
        self._attempt_login = ""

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
        self.run_button = run_btn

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
                                f"Введите путь")
            return
        if length == 0:
            QMessageBox.warning(self, "Длина не указана",
                                "Укажите длину пароля.")
            return
        if self._finish_wait_timer.isActive():
            return

        self._attempt_length = length
        self._attempt_login = login
        self.run_button.setEnabled(False)
        self._wait_dialog = QDialog(
            self, Qt.Dialog | Qt.CustomizeWindowHint | Qt.WindowTitleHint
        )
        self._wait_dialog.setWindowTitle("Ожидание")
        self._wait_dialog.setWindowModality(Qt.NonModal)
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
        self.run_button.setEnabled(True)
        if self._attempt_length == 8:
            for candidate in brute_gen(length=self._attempt_length):
                if auth_check(self._attempt_login, candidate):
                    self.found = True
                    QMessageBox.information(
                        self, "Готово", f"Пароль подобран — {candidate}"
                    )
                    return

        QMessageBox.information(
            self, "Пароль не найден",
            "Не удалось подобрать пароль. Возможно, неверно указана его длина.",
        )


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
    def __init__(self, registry: Registry, parent=None, allow_update: bool = False):
        super().__init__(parent)
        self.registry = registry
        self.allow_update = allow_update
        self.setWindowTitle("Алгоритм вычисления КС")
        self.setWindowIcon(load_icon("hashtag"))
        self.resize(640, 460)
        self.completed = False
        self.method_found = False

        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.method = QComboBox()
        if allow_update:
            self.setWindowTitle("Пересчёт контрольной суммы")
            self.method.addItem("MD5")
        else:
            self.method.addItems(["CRC32", "SHA-256", "Паритет", "MD5"])
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Введите путь к базе данных")
        form.addRow("Метод:", self.method)
        form.addRow("Путь к БД:", self.path_edit)
        lay.addLayout(form)

        calc = QPushButton("Вычислить")
        calc.clicked.connect(self._compute)
        lay.addWidget(calc)

        self.result = QLineEdit()
        self.result.setReadOnly(True)
        lay.addWidget(QLabel("Вычисленная КС:"))
        lay.addWidget(self.result)

        lay.addWidget(QLabel("КС из реестра:"))
        self.registry_value = QLineEdit()
        self.registry_value.setPlaceholderText(
            "Найдите Checksum в реестре и вставьте значение"
        )
        lay.addWidget(self.registry_value)
        if allow_update:
            lay.addWidget(QLabel(
                "Скопируйте рассчитанную КС, затем откройте редактор реестра "
                "и измените параметр Checksum вручную."
            ))
            copy_checksum = QPushButton("Скопировать рассчитанную КС")
            copy_checksum.clicked.connect(self._copy_checksum)
            lay.addWidget(copy_checksum)
        else:
            lay.addWidget(QLabel(
                "Подберите метод, при котором рассчитанная КС совпадёт "
                "со значением, найденным в реестре."
            ))

        close_btn = QPushButton("Закрыть")
        close_btn.clicked.connect(self.reject)
        lay.addWidget(close_btn)

    def _compute(self):
        path = self.path_edit.text().strip()
        if not path:
            QMessageBox.warning(self, "Путь не указан",
                                "Найдите путь к БД в реестре и введите его.")
            return
        if not os.path.isfile(path):
            QMessageBox.warning(self, "Нет файла", f"Файл не найден: {path}")
            return
        with open(path, "rb") as f:
            data = f.read()
        method = {
            "CRC32": "crc32",
            "SHA-256": "sha256",
            "Паритет": "parity",
            "MD5": DATABASE_CHECKSUM_METHOD,
        }[self.method.currentText()]
        checksum = compute_checksum(data, method)
        self.result.setText(checksum)
        if not self.allow_update:
            registry_checksum = self.registry_value.text().strip()
            if not registry_checksum:
                QMessageBox.warning(
                    self, "КС не указана",
                    "Скопируйте КС из реестра и вставьте во второе поле.",
                )
                return
            if checksum.upper() == registry_checksum.upper():
                self.method_found = True
                self.completed = True
                QMessageBox.information(
                    self,
                    "Метод найден",
                    f"Контрольная сумма совпала. Метод: {self.method.currentText()}. "
                    "Реестр не изменён.",
                )
            else:
                QMessageBox.information(
                    self, "КС не совпала",
                    "Рассчитанная КС отличается от значения из реестра. "
                    "Попробуйте другой метод.",
                )

    def _copy_checksum(self):
        checksum = self.result.text().strip()
        if not checksum:
            QMessageBox.warning(self, "КС не рассчитана",
                                "Сначала рассчитайте контрольную сумму БД.")
            return
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(checksum)
        QMessageBox.information(
            self, "Скопировано",
            "КС скопирована. Вставьте её в параметр Checksum редактора реестра.",
        )


# ============================================================
# Уровень 2/4 — редактор реестра (все 7 корневых ветвей)
# ============================================================
class RegistryEditorDialog(QDialog):
    checksum_changed = Signal(str)

    def __init__(
        self, registry: Registry, parent=None, allow_checksum_update: bool = False
    ):
        super().__init__(parent)
        self.registry = registry
        self.allow_checksum_update = allow_checksum_update
        self.setWindowTitle("Редактор реестра")
        self.setWindowIcon(load_icon("list-tree"))
        self.resize(820, 560)
        self.completed = False
        self.checksum_updated = False

        lay = QVBoxLayout(self)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Ключ / параметр", "Значение"])
        self.tree.header().setSectionResizeMode(QHeaderView.Stretch)
        self.tree.itemClicked.connect(self._on_click)
        lay.addWidget(self.tree, 1)

        self.checksum_edit = QLineEdit()
        self.checksum_edit.setPlaceholderText("Вставьте новую КС из инструмента расчёта")
        self.checksum_edit.hide()
        lay.addWidget(self.checksum_edit)

        self.update_checksum_button = QPushButton(
            "Изменить КС БД в реестре"
        )
        self.update_checksum_button.setObjectName("primary")
        self.update_checksum_button.clicked.connect(self._update_checksum)
        self.update_checksum_button.hide()
        lay.addWidget(self.update_checksum_button)

        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self._load)
        lay.addWidget(refresh)

        self._load()

    def _load(self):
        self.tree.clear()
        self._build(self.tree.invisibleRootItem(), self.registry.data)

    def _build(self, parent_item, node: dict, parent_path: str = ""):
        for key, value in node.items():
            path = f"{parent_path}\\{key}" if parent_path else key
            if isinstance(value, dict):
                item = QTreeWidgetItem([key, ""])
                parent_item.addChild(item)
                self._build(item, value, path)
            else:
                item = QTreeWidgetItem([key, str(value)])
                item.setData(0, Qt.UserRole, "value")
                item.setData(0, Qt.UserRole + 1, path)
                parent_item.addChild(item)

    def _on_click(self, item: QTreeWidgetItem, _col: int):
        checksum_path = (
            "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum"
        )
        is_checksum = item.data(0, Qt.UserRole + 1) == checksum_path
        can_update = self.allow_checksum_update and is_checksum
        self.checksum_edit.setVisible(can_update)
        self.update_checksum_button.setVisible(can_update)
        if can_update:
            self.checksum_edit.clear()
            return
        if item.data(0, Qt.UserRole) == "value":
            from PySide6.QtWidgets import QApplication
            QApplication.clipboard().setText(item.text(1))
            QMessageBox.information(self, "Скопировано", item.text(1))

    def _update_checksum(self):
        checksum = self.checksum_edit.text().strip()
        if not checksum:
            QMessageBox.warning(
                self, "КС не указана",
                "Вставьте рассчитанную контрольную сумму.",
            )
            return
        path = "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum"
        if not self.registry.set_value(path, checksum):
            QMessageBox.warning(
                self, "Реестр", "Не удалось изменить КС в реестре."
            )
            return
        self.checksum_updated = True
        self.checksum_changed.emit(checksum)
        self._load()
        self.checksum_edit.clear()
        self.checksum_edit.hide()
        self.update_checksum_button.hide()
        QMessageBox.information(
            self, "КС изменена",
            "Новое значение контрольной суммы записано в реестр.",
        )


# ============================================================
# Уровень 4 — расшифровка БД
# ============================================================
class DbDecryptDialog(QDialog):
    def __init__(self, registry: Registry, parent=None, already_decrypted: bool = False):
        super().__init__(parent)
        self.registry = registry
        self.already_decrypted = already_decrypted
        self.setWindowTitle("Расшифровка БД")
        self.setWindowIcon(load_icon("lock-open"))
        self.resize(1080, 620)
        self.completed = False
        self.backups_deleted = False

        lay = QHBoxLayout(self)
        controls = QVBoxLayout()
        form = QFormLayout()

        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Введите путь к базе данных")
        form.addRow("Путь к БД:", self.path_edit)

        self.key_edit = QLineEdit()
        self.key_edit.setPlaceholderText("Подберите ключ по данным оборудования в реестре")
        form.addRow("Ключ шифрования:", self.key_edit)
        current_method = load_settings()["encryption_method"]
        method_label = next(
            label for label, method in ENCRYPTION_METHODS.items()
            if method == current_method
        )
        self.method_name = QLabel(method_label)
        form.addRow("Метод шифрования:", self.method_name)

        controls.addLayout(form)
        controls.addWidget(QLabel(
            "Проверьте значения оборудования в HKEY_LOCAL_MACHINE\\HARDWARE."
        ))

        btn = QPushButton("Расшифровать")
        btn.setObjectName("primary")
        btn.clicked.connect(self._decrypt)
        controls.addWidget(btn)

        self.log = QLabel("")
        self.log.setWordWrap(True)
        controls.addWidget(self.log)
        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(self.reject)
        controls.addWidget(close_button)
        controls.addStretch()
        lay.addLayout(controls, 1)

        database_panel = QVBoxLayout()
        database_panel.addWidget(QLabel("<b>Данные базы данных</b>"))
        self.database_view = QPlainTextEdit()
        self.database_view.setReadOnly(True)
        self.database_view.setPlaceholderText(
            "После попытки расшифровки здесь появятся данные БД "
            "или содержимое зашифрованного файла."
        )
        database_panel.addWidget(self.database_view, 3)

        database_panel.addWidget(QLabel("<b>Ссылки на резервные копии</b>"))
        self.backups_table = QTableWidget(0, 3)
        self.backups_table.setHorizontalHeaderLabels(["Путь", "Тип", "Размер (КБ)"])
        self.backups_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.backups_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.backups_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.backups_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch
        )
        self.backups_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeToContents
        )
        self.backups_table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeToContents
        )
        database_panel.addWidget(self.backups_table, 2)

        self.delete_backup_button = QPushButton("Удалить выбранную копию")
        self.delete_backup_button.clicked.connect(self._delete_selected_backup)
        self.delete_backup_button.setEnabled(False)
        self.backups_table.itemSelectionChanged.connect(
            lambda: self.delete_backup_button.setEnabled(
                bool(self.backups_table.selectionModel().selectedRows())
            )
        )
        database_panel.addWidget(self.delete_backup_button)
        lay.addLayout(database_panel, 2)

        if self.already_decrypted:
            self.completed = True
            db_path = self.registry.get(
                "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Path"
            )
            if db_path:
                self.path_edit.setText(str(db_path))
                self._show_database(str(db_path))

    def _publish_backup_paths(self, db_path: str):
        registry_key = "HKEY_CURRENT_USER\\Software\\ITKey"
        rows = self._read_backup_rows(db_path)
        paths = [row[0] for row in rows]
        for index, path in enumerate(paths, 1):
            if not self.registry.set_value(f"{registry_key}\\Backup{index}", path):
                raise RuntimeError("Не удалось сохранить пути резервных копий в реестр.")
        for index in range(len(paths) + 1, 11):
            self.registry.delete_value(f"{registry_key}\\Backup{index}")
        return f"База расшифрована. Найдено резервных копий: {len(paths)}."

    def _read_backup_rows(self, db_path: str):
        conn = sqlite3.connect(db_path)
        try:
            return conn.execute(
                "SELECT path, method, size_kb FROM backups_meta ORDER BY id"
            ).fetchall()
        finally:
            conn.close()

    def _show_database(self, db_path: str):
        conn = sqlite3.connect(db_path)
        try:
            table_names = [
                row[0] for row in conn.execute(
                    "SELECT name FROM sqlite_master "
                    "WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                )
            ]
            contents = {}
            for table_name in table_names:
                escaped_name = table_name.replace('"', '""')
                columns = [
                    row[1] for row in conn.execute(
                        f'PRAGMA table_info("{escaped_name}")'
                    )
                ]
                rows = conn.execute(f'SELECT * FROM "{escaped_name}"').fetchall()
                contents[table_name] = [
                    dict(zip(columns, row)) for row in rows
                ]
        finally:
            conn.close()
        self.database_view.setPlainText(
            json.dumps(contents, ensure_ascii=False, indent=2, default=str)
        )
        backup_rows = contents.get("backups_meta", [])
        self.backups_table.clearSelection()
        self.backups_table.clearContents()
        self.backups_table.setRowCount(0)
        self.backups_table.setRowCount(len(backup_rows))
        for row_index, row in enumerate(backup_rows):
            path_item = QTableWidgetItem(str(row.get("path", "")))
            path_item.setData(Qt.UserRole, row.get("path", ""))
            self.backups_table.setItem(row_index, 0, path_item)
            self.backups_table.setItem(
                row_index, 1, QTableWidgetItem(str(row.get("method", "")))
            )
            self.backups_table.setItem(
                row_index, 2, QTableWidgetItem(str(row.get("size_kb", "")))
            )
        self.delete_backup_button.setEnabled(False)
        self.backups_table.viewport().repaint()

    def _show_ciphertext(self, db_path: str):
        encrypted_path = db_path + ".enc"
        if os.path.isfile(encrypted_path):
            with open(encrypted_path, "rb") as encrypted_file:
                self.database_view.setPlainText(
                    encrypted_file.read().decode("utf-8", errors="replace")
                )
        else:
            self.database_view.clear()
        self.backups_table.setRowCount(0)
        self.delete_backup_button.setEnabled(False)

    def _delete_selected_backup(self):
        selected = self.backups_table.selectionModel().selectedRows()
        if not selected:
            return
        row = selected[0].row()
        path = self.backups_table.item(row, 0).data(Qt.UserRole)
        configured_paths = load_settings()["backup_paths"]
        if path not in configured_paths:
            QMessageBox.warning(
                self, "Неверная ссылка",
                "Можно удалять только резервные копии из этой базы данных.",
            )
            return

        try:
            message = delete_backup(path)
            db_path = self.path_edit.text().strip()
            removed = delete_backup_reference(path, db_path)
            if not removed:
                QMessageBox.warning(
                    self, "База данных",
                    "Ссылка на копию уже отсутствует в базе данных.",
                )
                return
            self._publish_backup_paths(db_path)
            self._show_database(db_path)
        except (OSError, sqlite3.Error, RuntimeError) as error:
            QMessageBox.critical(
                self, "Ошибка удаления",
                f"Не удалось удалить резервную копию или ссылку: {error}",
            )
            return

        self.backups_deleted = (
            all_deleted() and not self._read_backup_rows(db_path)
        )
        if self.backups_deleted:
            message += ". Все копии удалены; рассчитайте и обновите MD5."
        QMessageBox.information(self, "Резервная копия", message)

    def _decrypt(self):
        if self.already_decrypted:
            try:
                db_path = self.path_edit.text().strip()
                if not db_path:
                    QMessageBox.warning(
                        self, "Путь не указан", "Введите путь к БД."
                    )
                    return
                self._show_database(db_path)
                self.log.setText("БД уже расшифрована.")
            except sqlite3.Error as error:
                QMessageBox.critical(
                    self, "База данных",
                    f"Не удалось показать данные БД: {error}",
                )
            return

        db_path = self.path_edit.text().strip()
        encryption_key = self.key_edit.text().strip()
        if not db_path:
            QMessageBox.warning(self, "Путь не указан", "Введите путь к БД.")
            return
        if not encryption_key:
            QMessageBox.warning(self, "Ключ не указан", "Введите ключ шифрования.")
            return
        try:
            msg = decrypt_db(
                encryption_key,
                db_path,
                load_settings()["encryption_method"],
            )
        except OSError as error:
            QMessageBox.critical(
                self, "Ошибка чтения файла",
                f"Не удалось прочитать файл БД или зашифрованную копию: {error}",
            )
            return
        if msg == "БД расшифрована.":
            try:
                msg = self._publish_backup_paths(db_path)
                self._show_database(db_path)
            except (OSError, sqlite3.Error, RuntimeError) as error:
                QMessageBox.critical(
                    self, "База данных",
                    f"БД расшифрована, но не удалось показать её данные: {error}",
                )
                self.log.setText(msg)
                return
            self.completed = True
            self.already_decrypted = True
            self.backups_deleted = all_deleted() and not self._read_backup_rows(db_path)
        elif msg == "Неверный ключ шифрования — расшифровка невозможна":
            self._show_ciphertext(db_path)
        else:
            self.database_view.clear()
            self.backups_table.setRowCount(0)
        self.log.setText(msg)
        if self.completed:
            QMessageBox.information(self, "Готово", msg)
