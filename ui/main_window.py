import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QPushButton, QStackedWidget,
    QVBoxLayout, QWidget,
)
from ui.about_dialog import AboutDialog
from core.backup import all_deleted, delete_backup, list_backups
from core.checksum import compute as compute_checksum
from core.constants import EXPECTED_DB_PATH
from core.crypto import decrypt_db
from core.progress import Progress
from core.registry import Registry
from ui import dialogs
from ui.theory_panel import TheoryPanel
from ui.theory_all import TheoryAllPanel
from ui.test_panel import TestPanel


LEVELS = {
    1: "1 — Идентификация и аутентификация",
    2: "2 — Контроль целостности БД и реестр",
    3: "3 — Резервное копирование БД",
    4: "4 — Криптография и защита от НСД",
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ITKey")
        self.resize(1100, 720)

        self.progress = Progress()
        self.registry = Registry()
        self._clear_backup_registry_values()

        root = QWidget()
        self.setCentralWidget(root)
        v = QVBoxLayout(root)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        # ---- шапка ----
        header = QFrame()
        header.setObjectName("header")
        h = QGridLayout(header)
        h.setContentsMargins(16, 10, 16, 10)
        h.setColumnStretch(0, 1)
        h.setColumnStretch(2, 1)

        header_buttons = QHBoxLayout()
        title = QLabel("ITKey")
        title.setObjectName("title")
        header_buttons.addWidget(title)
        about_button = QPushButton("О программе")
        about_button.clicked.connect(lambda: AboutDialog(self).exec())
        header_buttons.addWidget(about_button)
        theory_button = QPushButton("Теория (общая)")
        theory_button.clicked.connect(self.open_theory_all)
        header_buttons.addWidget(theory_button)
        h.addLayout(header_buttons, 0, 0, Qt.AlignLeft)

        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignCenter)
        h.addWidget(self.status_label, 0, 1, Qt.AlignCenter)
        h.addWidget(QWidget(), 0, 2)
        v.addWidget(header)

        # ---- инструменты ----
        tools_bar = QFrame()
        t = QHBoxLayout(tools_bar)
        t.setContentsMargins(16, 6, 16, 6)
        self.tools_layout = t
        t.addStretch()
        v.addWidget(tools_bar)

        # ---- контент ----
        body = QHBoxLayout()
        body.setContentsMargins(12, 12, 12, 12)
        body.setSpacing(12)

        # левая колонка — уровни
        left = QVBoxLayout()
        left.addWidget(QLabel("Уровни"))
        self.levels_list = QListWidget()
        self.levels_list.setFixedWidth(320)
        self.levels_list.itemClicked.connect(self.on_level_clicked)
        left.addWidget(self.levels_list)
        body.addLayout(left)

        # правая — стек контента
        self.stack = QStackedWidget()
        self.home = self._build_home()
        self.stack.addWidget(self.home)
        body.addWidget(self.stack, 1)

        wrapper = QWidget()
        wrapper.setLayout(body)
        v.addWidget(wrapper, 1)

        self.refresh_levels()
        self.refresh_tools()
        self.refresh_status()

    def closeEvent(self, event):
        self._clear_backup_registry_values()
        self.registry.set_value(
            "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum",
            "A13BF872",
        )
        self.progress.reset()
        super().closeEvent(event)

    def _clear_backup_registry_values(self):
        registry_key = "HKEY_CURRENT_USER\\Software\\ITKey"
        self.registry.delete_value(f"{registry_key}\\BackupPaths")
        self.registry.delete_value(f"{registry_key}\\BackupPath1")
        self.registry.delete_value(f"{registry_key}\\BackupPath2")

    # ---------- UI ----------
    def _build_home(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addWidget(QLabel("<h2>Добро пожаловать в ITKey</h2>"))
        lay.addWidget(QLabel(
            "Выберите уровень слева. После теории пройдите тест — "
            "откроются инструменты и практика."
        ))
        lay.addStretch()
        return w

    def refresh_levels(self):
        self.levels_list.clear()
        for num, name in LEVELS.items():
            item = QListWidgetItem(name)
            if self.progress.level_done(num):
                item.setText(f"{name}  ✔")
            elif not self.progress.unlocked(num):
                item.setText(f"{name}  🔒")
            self.levels_list.addItem(item)
            item.setData(Qt.UserRole, num)

    def refresh_tools(self):
        # очищаем всё, кроме stretch (последний элемент)
        while self.tools_layout.count() > 1:
            item = self.tools_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        buttons = []
        if self.progress.test_passed(1) or self.progress.level_done(1):
            buttons.append(("Переборщик паролей", self.open_brute))
        if self.progress.test_passed(2) or self.progress.level_done(2):
            buttons.append(("Алгоритм вычисления КС", self.open_checksum))
            buttons.append(("Редактор реестра", self.open_registry))
        if self.progress.test_passed(4) or self.progress.level_done(4):
            buttons.append(("Алгоритм шифрования БД", self.open_db_crypto))
            buttons.append(("Расшифровка БД", self.open_db_decrypt))
        if self.progress.test_passed(3) or self.progress.level_done(3):
            buttons.append(("Поиск резервных копий", self.open_backup_search))
        for label, cb in buttons:
            b = QPushButton(label)
            b.clicked.connect(cb)
            self.tools_layout.insertWidget(self.tools_layout.count() - 1, b)

    def refresh_status(self):
        done = sum(1 for l in LEVELS if self.progress.level_done(l))
        self.status_label.setText(f"Пройдено уровней: {done}/4")
        if self.progress.all_done():
            self.status_label.setText("Все уровни пройдены")

    # ---------- навигация ----------
    def _show(self, widget: QWidget):
        # удаляем предыдущий (если не home)
        for i in range(self.stack.count() - 1, 0, -1):
            w = self.stack.widget(i)
            self.stack.removeWidget(w)
            w.deleteLater()
        self.stack.addWidget(widget)
        self.stack.setCurrentWidget(widget)

    def on_level_clicked(self, item: QListWidgetItem):
        num = item.data(Qt.UserRole)
        if not self.progress.unlocked(num):
            QMessageBox.information(self, "Уровень закрыт",
                                    "Сначала пройдите предыдущие уровни.")
            return
        self.open_level(num)

    def open_level(self, num: int):
        panel = TheoryPanel(num, self.progress)
        panel.test_requested.connect(lambda: self.open_test(num))
        panel.practice_requested.connect(lambda: self.open_practice(num))
        panel.back_requested.connect(lambda: self.stack.setCurrentWidget(self.home))
        self._show(panel)

    def open_test(self, num: int):
        panel = TestPanel(num, self.progress)
        panel.back_to_theory.connect(lambda: self.open_level(num))
        panel.passed.connect(lambda: self._on_test_passed(num))
        self._show(panel)

    def _on_test_passed(self, num: int):
        self.progress.mark_test_passed(num)
        self.refresh_tools()
        QMessageBox.information(self, "Тест пройден",
                                "Инструменты обновлены. Переходите к практике.")
        self.open_level(num)

    def open_practice(self, num: int):
        if num == 1:
            dlg = dialogs.LoginDialog(self)
            dlg.exec()
            if dlg.ok:
                self.progress.set("level1_authenticated", True)
                self._update_level1_completion()
        elif num == 2:
            self.open_checksum()
        elif num == 3:
            if not self.progress.get("backup_paths_known"):
                QMessageBox.warning(self, "Сначала пройдите уровень 4",
                                    "Сначала пройдите уровень 4")
                return
            self.open_backup_search()
        elif num == 4:
            self.open_db_decrypt()

    # ---------- инструменты ----------
    def open_brute(self):
        dlg = dialogs.BruteDialog(self)
        dlg.exec()
        if dlg.found:
            self.progress.set("level1_password_found", True)
            self._update_level1_completion()

    def _update_level1_completion(self):
        if (
            self.progress.get("level1_password_found")
            and self.progress.get("level1_authenticated")
        ):
            self.progress.mark_level_done(1)
            self.refresh_levels()
            self.refresh_tools()
            self.refresh_status()

    def open_checksum(self):
        dlg = dialogs.ChecksumDialog(self.registry, self)
        dlg.exec()
        if dlg.completed:
            # проверяем, что в реестре новая КС и она совпадает с вычисленной
            db_path = EXPECTED_DB_PATH
            if db_path and os.path.exists(db_path):
                with open(db_path, "rb") as f:
                    expected = compute_checksum(f.read(), "crc32")
                current = self.registry.get(
                    "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum"
                )
                if current == expected:
                    self.progress.mark_level_done(2)
                    self.refresh_levels()
                    self.refresh_tools()
                    self.refresh_status()
                    QMessageBox.information(self, "Уровень 2 пройден",
                                            "Открыты уровни 3 и 4.")
                else:
                    QMessageBox.warning(self, "КС не совпадает",
                                        f"Ожидалось {expected}, в реестре {current}.")

    def open_registry(self):
        dlg = dialogs.RegistryEditorDialog(self.registry, self)
        dlg.exec()
        # редактор мог изменить значения — обновим прогресс
        self.refresh_tools()

    def open_db_crypto(self):
        dlg = dialogs.DbCryptoDialog(self)
        dlg.exec()

    def open_db_decrypt(self):
        dlg = dialogs.DbDecryptDialog(self.registry, self)
        dlg.exec()
        if dlg.completed:
            self.progress.set("backup_paths_known", True)
            self.progress.mark_level_done(4)
            self.refresh_levels()
            self.refresh_tools()
            self.refresh_status()

    def open_backup_search(self):
        if not self.progress.get("backup_paths_known"):
            QMessageBox.warning(self, "Сначала пройдите уровень 4",
                                "Сначала пройдите уровень 4")
            return
        dlg = dialogs.BackupSearchDialog(self.registry, self)
        dlg.exec()
        if dlg.completed:
            self.progress.mark_level_done(3)
            self.progress.set("backup_deleted", True)
            self.refresh_levels()
            self.refresh_tools()
            self.refresh_status()
            QMessageBox.information(self, "Готово", "Все уровни пройдены")

    def open_theory_all(self):
        panel = TheoryAllPanel()
        panel.back_requested.connect(lambda: self.stack.setCurrentWidget(self.home))
        self._show(panel)