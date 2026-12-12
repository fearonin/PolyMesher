import os
import json
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QListWidget, 
                               QPushButton, QInputDialog, QMessageBox, QWidget)
import shutil

class ProfileDialog(QDialog):
    def __init__(self, base_dir, current_profile, parent=None):
        super().__init__(parent)
        self.base_dir = base_dir
        self.profiles_dir = os.path.join(base_dir, "Profiles")
        self.current_profile = current_profile
        self.setWindowTitle("Profiles")
        self.resize(400, 300)
        self._build_ui()
        self._refresh()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)
        
        btn_layout = QVBoxLayout()
        self.open_btn = QPushButton("Open")
        self.open_btn.clicked.connect(self._on_open)
        self.add_btn = QPushButton("Add")
        self.add_btn.clicked.connect(self._on_add)
        self.rename_btn = QPushButton("Rename")
        self.rename_btn.clicked.connect(self._on_rename)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.clicked.connect(self._on_delete)
        
        btn_layout.addWidget(self.open_btn)
        btn_layout.addWidget(self.add_btn)
        btn_layout.addWidget(self.rename_btn)
        btn_layout.addWidget(self.delete_btn)
        layout.addLayout(btn_layout)

    def _refresh(self):
        self.list_widget.clear()
        if os.path.exists(self.profiles_dir):
            for p in os.listdir(self.profiles_dir):
                if os.path.isdir(os.path.join(self.profiles_dir, p)):
                    self.list_widget.addItem(p)
        
        for i in range(self.list_widget.count()):
            if self.list_widget.item(i).text() == self.current_profile:
                self.list_widget.setCurrentRow(i)

    def _on_open(self):
        item = self.list_widget.currentItem()
        if not item: return
        new_prof = item.text()
        if new_prof == self.current_profile:
            self.accept(); return

        global_path = os.path.join(self.base_dir, "global_settings.json")
        try:
            with open(global_path, "w", encoding="utf-8") as f:
                json.dump({"active_profile": new_prof}, f)
            QMessageBox.information(self, "Restart Required", "Profile changed. The app will now restart.")
            self.done(2) # Custom code for restart
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def _on_add(self):
        name, ok = QInputDialog.getText(self, "New Profile", "Profile Name:")
        if ok and name.strip():
            path = os.path.join(self.profiles_dir, name.strip())
            if not os.path.exists(path):
                os.makedirs(path)
                self._refresh()

    def _on_rename(self):
        item = self.list_widget.currentItem()
        if not item: return
        old = item.text()
        if old == self.current_profile:
            QMessageBox.warning(self, "Error", "Cannot rename active profile.")
            return
        new, ok = QInputDialog.getText(self, "Rename", "New Name:", text=old)
        if ok and new.strip() and new != old:
            os.rename(os.path.join(self.profiles_dir, old), os.path.join(self.profiles_dir, new.strip()))
            self._refresh()

    def _on_delete(self):
        item = self.list_widget.currentItem()
        if not item: return
        name = item.text()
        if name == self.current_profile:
            QMessageBox.warning(self, "Error", "Cannot delete active profile.")
            return
        if QMessageBox.question(self, "Confirm", f"Delete profile '{name}'?") == QMessageBox.Yes:
            shutil.rmtree(os.path.join(self.profiles_dir, name))
            self._refresh()