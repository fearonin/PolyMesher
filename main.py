import os
import sys
import shutil
from PySide6.QtWidgets import QApplication
from backend.service import PolyMesherService
from frontend.main_window import PolyMesherWindow

APP_NAME = "PolyMesher"

def migrate_folders(base_dir):
    """Moves old Data/Spaces folders into Profiles/Default if they exist."""
    old_data = os.path.join(base_dir, "PolyMesher_Data")
    old_spaces = os.path.join(base_dir, "PolyMesher_Spaces")
    default_profile = os.path.join(base_dir, "Profiles", "Default")
    
    if os.path.exists(old_data) and not os.path.exists(os.path.join(default_profile, "PolyMesher_Data")):
        os.makedirs(default_profile, exist_ok=True)
        try:
            shutil.move(old_data, os.path.join(default_profile, "PolyMesher_Data"))
            if os.path.exists(old_spaces):
                shutil.move(old_spaces, os.path.join(default_profile, "PolyMesher_Spaces"))
        except Exception as e:
            print(f"Migration error: {e}")

def main() -> int:
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))

    migrate_folders(base_dir)

    # Determine active profile from global settings
    global_settings_path = os.path.join(base_dir, "global_settings.json")
    active_profile = "Default"
    if os.path.exists(global_settings_path):
        import json
        try:
            with open(global_settings_path, "r", encoding="utf-8") as f:
                active_profile = json.load(f).get("active_profile", "Default")
        except: pass

    profile_dir = os.path.join(base_dir, "Profiles", active_profile)
    os.makedirs(profile_dir, exist_ok=True)

    service = PolyMesherService(profile_dir)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    
    window = PolyMesherWindow(service)
    window.show()
    return app.exec()

if __name__ == "__main__":
    sys.exit(main())