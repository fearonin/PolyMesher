import os
import sys
from PySide6.QtWidgets import QApplication
from backend.service import PolyMesherService
from frontend.main_window import PolyMesherWindow

APP_NAME = "PolyMesher"

def main() -> int:
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))

    service = PolyMesherService(base_dir)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    window = PolyMesherWindow(service)
    window.show()
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())