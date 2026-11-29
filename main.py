import sys
from PySide6.QtWidgets import QApplication
from core.bootstrap import ensure_data
from ui.icon_utils import load_icon
from ui.main_window import MainWindow


def main():
    ensure_data()
    app = QApplication(sys.argv)
    app.setApplicationName("ITKey")
    app.setWindowIcon(load_icon("itkey"))
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()