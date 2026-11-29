import sys
from PySide6.QtWidgets import QApplication
from core.bootstrap import ensure_data
from ui.main_window import MainWindow


def main():
    ensure_data()
    app = QApplication(sys.argv)
    app.setApplicationName("ITKey")
    with open("assets/styles/main.qss", "r", encoding="utf-8") as f:
        app.setStyleSheet(f.read())
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()