import sys
from PySide6.QtWidgets import QApplication
from core.bootstrap import ensure_data, prepare_student_session
from core.progress import Progress
from ui.icon_utils import load_icon
from ui.main_window import MainWindow
from ui.auth_dialog import AdminSettingsDialog, LoginDialog


def main():
    ensure_data()
    app = QApplication(sys.argv)
    app.setApplicationName("ITKey")
    app.setWindowIcon(load_icon("itkey"))
    login = LoginDialog()
    if login.exec() != LoginDialog.Accepted:
        return
    if login.role == "admin":
        AdminSettingsDialog().exec()
        return
    prepare_student_session()
    Progress().reset()
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

#ksjdhfk
#kjhkjhk
if __name__ == "__main__":
    main()