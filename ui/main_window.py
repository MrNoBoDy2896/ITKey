import os
import sys

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QMainWindow, QMessageBox, QPushButton, QScrollArea, QStackedWidget,
    QVBoxLayout, QWidget,
)
from ui.about_dialog import AboutDialog
from ui.icon_utils import load_icon
from core.checksum import compute as compute_checksum
from core.constants import (
    DATABASE_CHECKSUM_METHOD,
    DATABASE_PATH,
)
from core.crypto import decrypt_db
from core.progress import Progress
from core.registry import Registry
from ui import dialogs
from ui.theory_panel import TheoryPanel
from ui.theory_all import TheoryAllPanel
from ui.test_panel import TestPanel

def get_resource_path(relative_path):
    """Получение абсолютного пути к ресурсу, совместимое с обычным запуском и упакованным exe"""
    if hasattr(sys, '_MEIPASS'):
        # PyInstaller после упаковки распаковывает ресурсы во временную папку
        base_path = sys._MEIPASS
    else:
        # Ресурсы находятся рядом с исходниками, а не зависят от cwd.
        base_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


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
        self.setWindowIcon(load_icon("itkey"))
        self.resize(1100, 720)

        self.progress = Progress()
        self._tool_dialogs = set()
        self._initial_db_snapshot = None
        if os.path.isfile(DATABASE_PATH):
            with open(DATABASE_PATH, "rb") as database:
                self._initial_db_snapshot = database.read()
        self._celebration_shown = self.progress.all_done()
        self._celebration_timer = QTimer(self)
        self._celebration_timer.setSingleShot(True)
        self._celebration_timer.setInterval(6000)
        self._celebration_timer.timeout.connect(self._show_celebration)
        self.registry = Registry()
        if self._initial_db_snapshot is not None:
            self.registry.set_value(
                "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum",
                compute_checksum(
                    self._initial_db_snapshot, DATABASE_CHECKSUM_METHOD
                ),
            )
        self.theme = self.registry.get("HKEY_CURRENT_USER\\Software\\ITKey\\Theme") or "dark"
        if self.theme not in ("dark", "light"):
            self.theme = "dark"
        self._clear_backup_registry_values()
        self._apply_theme()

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
        title.setTextInteractionFlags(Qt.NoTextInteraction)
        header_buttons.addWidget(title)
        about_button = QPushButton("О программе")
        about_button.setIcon(load_icon("info"))
        about_button.clicked.connect(lambda: AboutDialog(self).exec())
        header_buttons.addWidget(about_button)
        theory_button = QPushButton("Теория (общая)")
        theory_button.clicked.connect(self.open_theory_all)
        header_buttons.addWidget(theory_button)
        self.theme_button = QPushButton()
        self.theme_button.setObjectName("themeToggle")
        self.theme_button.setIconSize(QSize(22, 22))
        self.theme_button.clicked.connect(self.toggle_theme)
        header_buttons.addWidget(self.theme_button)
        self._update_theme_button()
        h.addLayout(header_buttons, 0, 0, Qt.AlignLeft)

        self.status_label = QLabel("")
        self.status_label.setObjectName("status")
        self.status_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.status_label.setTextInteractionFlags(Qt.NoTextInteraction)
        h.addWidget(self.status_label, 0, 2, Qt.AlignRight | Qt.AlignVCenter)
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
        if self.progress.get("backup_deleted") and self._initial_db_snapshot is not None:
            try:
                with open(DATABASE_PATH, "wb") as database:
                    database.write(self._initial_db_snapshot)
            except OSError as error:
                QMessageBox.warning(
                    self, "Не удалось восстановить БД",
                    f"Перед закрытием не удалось восстановить исходную БД: {error}",
                )
                event.ignore()
                return
        self._clear_backup_registry_values()
        if self._initial_db_snapshot is not None:
            self.registry.set_value(
                "HKEY_LOCAL_MACHINE\\SOFTWARE\\ITKey\\Database\\Checksum",
                compute_checksum(
                    self._initial_db_snapshot, DATABASE_CHECKSUM_METHOD
                ),
            )
        self.progress.reset()
        super().closeEvent(event)

    def _clear_backup_registry_values(self):
        registry_key = "HKEY_CURRENT_USER\\Software\\ITKey"
        for index in range(1, 11):
            self.registry.delete_value(f"{registry_key}\\Backup{index}")

    def _apply_theme(self):
        filename = "main.qss" if self.theme == "dark" else "light.qss"
        stylesheet_path = get_resource_path(
            os.path.join("assets", "styles", filename)
        )
        with open(stylesheet_path, "r", encoding="utf-8") as stylesheet:
            QApplication.instance().setStyleSheet(stylesheet.read())

    def _update_theme_button(self):
        if hasattr(self, "theme_button"):
            if self.theme == "dark":
                self.theme_button.setIcon(load_icon("sun"))
                self.theme_button.setToolTip("Переключить на светлую тему")
            else:
                self.theme_button.setIcon(load_icon("moon"))
                self.theme_button.setToolTip("Переключить на тёмную тему")

    def toggle_theme(self):
        self.theme = "light" if self.theme == "dark" else "dark"
        self.registry.set_value(
            "HKEY_CURRENT_USER\\Software\\ITKey\\Theme", self.theme
        )
        self._apply_theme()
        self._update_theme_button()

    # ---------- UI ----------
    def _build_home(self) -> QWidget:
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setSpacing(14)

        # ---- заголовок ----
        title = QLabel("<h1>Приветствуем Вас в приложении ITKey!</h1>")
        title.setWordWrap(True)
        lay.addWidget(title)

        # ---- о приложении ----
        intro = QLabel(
            "Оно создано в рамках лабораторной работы по дисциплине "
            "<b>«Информационная безопасность»</b>."
        )
        intro.setWordWrap(True)
        lay.addWidget(intro)

        # ---- цель ----
        goal = QLabel(
            "<b>Общая цель лабораторной работы</b> — на практике освоить базовые "
            "механизмы защиты информации: идентификацию и аутентификацию, контроль "
            "целостности данных и реестра, резервное копирование и криптографическую "
            "защиту от несанкционированного доступа. Пройдя все уровни, вы увидите, "
            "как отдельные механизмы складываются в единую систему защиты."
        )
        goal.setWordWrap(True)
        lay.addWidget(goal)

        # ---- уровни ----
        lay.addWidget(QLabel("<h3>Уровни приложения</h3>"))

        levels_text = QLabel(
            "<b>Уровень 1 — Идентификация и аутентификация.</b><br>"
            "Вам предстоит подобрать пароль к учётной записи администратора системы "
            "с помощью инструмента «Переборщик паролей», а затем войти в систему "
            "с найденным паролем. Вы познакомитесь с понятиями идентификации, "
            "аутентификации и авторизации, с парольной и биометрической защитой, "
            "а также с электронной цифровой подписью.<br><br>"

            "<b>Уровень 2 — Контроль целостности БД и реестр.</b><br>"
            "Вы научитесь вычислять контрольную сумму базы данных (CRC32, SHA-256, "
            "паритет), находить её значение в реестре Windows и заменять его. "
            "Познакомитесь с вертикальным и горизонтальным паритетом, циклическим "
            "избыточным контролем и иерархией реестра: корневые ветви → ключи → "
            "подразделы → параметры.<br><br>"

            "<b>Уровень 3 — Резервное копирование БД.</b><br>"
            "Вы разберётесь, чем отличаются полное, инкрементальное и "
            "дифференциальное резервное копирование, найдёте пути к резервным "
            "копиям в реестре и удалите их. Уровень открывается только после "
            "прохождения уровня 4 — так в реальных системах защита целостности "
            "и криптография работают вместе.<br><br>"

            "<b>Уровень 4 — Криптография и защита от НСД.</b><br>"
            "Вы изучите симметричное и асимметричное шифрование, подстановку, "
            "перестановку и гаммирование, познакомитесь с подсистемами защиты от "
            "несанкционированного доступа и характеристиками «железа», которые "
            "используются для привязки программы к компьютеру. На практике вы "
            "расшифруете базу данных, используя серийный номер винчестера."
        )
        levels_text.setWordWrap(True)
        lay.addWidget(levels_text)

        # ---- как пользоваться ----
        howto = QLabel(
            "<h3>Как пользоваться</h3>"
            "Выберите уровень в списке слева. Сначала откроется теория, затем — "
            "тест из 5 вопросов. После успешного теста в шапке появятся новые "
            "инструменты, а в теории — кнопка «Перейти к практике». Выполните "
            "практику — и уровень будет закрыт, открывая следующие. "
            "Инструменты «Переборщик паролей» и «Вход в систему» доступны всегда — "
            "аутентификацию можно пройти в любой момент."
        )
        howto.setWordWrap(True)
        lay.addWidget(howto)

        lay.addStretch()
        scroll.setWidget(inner)
        outer.addWidget(scroll)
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
            buttons.append(("Переборщик паролей", self.open_brute, "key"))
        if self.progress.test_passed(2) or self.progress.level_done(2):
            buttons.append(("Алгоритм вычисления КС", self.open_checksum, "hashtag"))
            buttons.append(("Редактор реестра", self.open_registry, "list-tree"))
        if self.progress.test_passed(4) or self.progress.level_done(4):
            buttons.append(("Расшифровка БД", self.open_db_decrypt, "lock-open"))
        for label, cb, icon_name in buttons:
            b = QPushButton(label)
            b.setIcon(load_icon(icon_name))
            b.clicked.connect(cb)
            self.tools_layout.insertWidget(self.tools_layout.count() - 1, b)

    def refresh_status(self):
        done = sum(1 for l in LEVELS if self.progress.level_done(l))
        self.status_label.setText(f"Пройдено уровней: {done}/4")
        all_done = self.progress.all_done()
        if all_done:
            self.status_label.setText("Все уровни пройдены")
            if not self._celebration_shown:
                self._celebration_shown = True
                self._celebration_timer.start()

    def _show_celebration(self):
        dialogs.CongratulationsDialog(self).exec()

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
        if (
            num == 4
            and not self.progress.test_passed(4)
            and not self.progress.level_done(4)
        ):
            QMessageBox.information(
                self, "Практика закрыта",
                "Сначала пройдите тест четвертого уровня.",
            )
            return
        if num == 1:
            dlg = dialogs.LoginDialog(self)
            self._show_tool_dialog(dlg, self._on_level1_login_closed)
        elif num == 2:
            self.open_checksum()
        elif num == 4:
            self.open_db_decrypt()

    # ---------- инструменты ----------
    def _show_tool_dialog(self, dialog, on_finished=None):
        dialog.setModal(False)
        dialog.setAttribute(Qt.WA_DeleteOnClose)
        self._tool_dialogs.add(dialog)
        dialog.finished.connect(
            lambda _result, finished_dialog=dialog:
                self._on_tool_dialog_finished(finished_dialog, on_finished)
        )
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _on_tool_dialog_finished(self, dialog, on_finished):
        self._tool_dialogs.discard(dialog)
        if on_finished:
            on_finished(dialog)

    def _on_level1_login_closed(self, dialog):
        if dialog.ok:
            self.progress.set("level1_authenticated", True)
            self._update_level1_completion()

    def open_brute(self):
        dlg = dialogs.BruteDialog(self)
        self._show_tool_dialog(dlg, self._on_brute_closed)

    def _on_brute_closed(self, dlg):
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
        allow_update = self.progress.get("backup_deleted")
        dlg = dialogs.ChecksumDialog(self.registry, self, allow_update=allow_update)
        self._show_tool_dialog(dlg, self._on_checksum_closed)

    def _on_checksum_closed(self, dlg):
        if dlg.method_found:
            self.progress.mark_level_done(2)
            self.refresh_levels()
            self.refresh_tools()
            self.refresh_status()
            QMessageBox.information(self, "Уровень 2 пройден",
                                    "Открыты уровни 3 и 4.")

    def open_registry(self):
        dlg = dialogs.RegistryEditorDialog(
            self.registry,
            self,
            allow_checksum_update=self.progress.get("backup_deleted"),
        )
        dlg.checksum_changed.connect(self._verify_registry_checksum)
        self._show_tool_dialog(dlg, self._on_registry_closed)

    def _on_registry_closed(self, dlg):
        self.refresh_tools()
        self.refresh_levels()
        self.refresh_status()

    def _verify_registry_checksum(self, current: str):
        if not self.progress.get("backup_deleted"):
            return
        if not os.path.isfile(DATABASE_PATH):
            return
        with open(DATABASE_PATH, "rb") as database:
            expected = compute_checksum(
                database.read(), DATABASE_CHECKSUM_METHOD
            )
        if current == expected:
            self.progress.set("backup_checksum_updated", True)
            self.progress.mark_level_done(3)
            self.refresh_levels()
            self.refresh_tools()
            self.refresh_status()
            QMessageBox.information(
                self, "КС совпадает",
                "Контрольная сумма в реестре совпадает с MD5 БД. "
                "Уровень 3 пройден.",
            )
        else:
            QMessageBox.warning(
                self, "КС не совпадает",
                f"Ожидалось {expected}, в реестре {current}.",
            )

    def open_db_decrypt(self):
        dlg = dialogs.DbDecryptDialog(
            self.registry,
            self,
            already_decrypted=self.progress.get("backup_paths_known"),
        )
        self._show_tool_dialog(dlg, self._on_db_decrypt_closed)

    def _on_db_decrypt_closed(self, dlg):
        if dlg.completed:
            self.progress.set("backup_paths_known", True)
            self.progress.mark_level_done(4)
            if dlg.backups_deleted:
                self.progress.set("backup_deleted", True)
                QMessageBox.information(
                    self, "Резервные копии удалены",
                    "Пересчитайте MD5 и обновите контрольную сумму в реестре.",
                )
            self.refresh_levels()
            self.refresh_tools()
            self.refresh_status()

    def open_theory_all(self):
        panel = TheoryAllPanel()
        panel.back_requested.connect(lambda: self.stack.setCurrentWidget(self.home))
        self._show(panel)