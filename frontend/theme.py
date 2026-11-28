"""
PolyMesher — theme manager.
Applies Light / Dark palettes; "system" restores the OS default.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication


def _system_is_dark() -> bool:
    try:
        hints = QGuiApplication.styleHints()
        if hasattr(hints, "colorScheme"):
            return hints.colorScheme() == Qt.ColorScheme.Dark
    except Exception:
        pass
    pal = QGuiApplication.palette()
    return pal.color(QPalette.Window).lightness() < 128


def _light_palette() -> QPalette:
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(240, 240, 240))
    pal.setColor(QPalette.WindowText, QColor(20, 20, 20))
    pal.setColor(QPalette.Base, QColor(255, 255, 255))
    pal.setColor(QPalette.AlternateBase, QColor(245, 245, 245))
    pal.setColor(QPalette.ToolTipBase, QColor(255, 255, 255))
    pal.setColor(QPalette.ToolTipText, QColor(20, 20, 20))
    pal.setColor(QPalette.Text, QColor(20, 20, 20))
    pal.setColor(QPalette.PlaceholderText, QColor(120, 120, 120))
    pal.setColor(QPalette.Button, QColor(240, 240, 240))
    pal.setColor(QPalette.ButtonText, QColor(20, 20, 20))
    pal.setColor(QPalette.BrightText, QColor(255, 0, 0))
    pal.setColor(QPalette.Link, QColor(0, 102, 204))
    pal.setColor(QPalette.Highlight, QColor(0, 120, 215))
    pal.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(120, 120, 120))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(120, 120, 120))
    return pal


def _dark_palette() -> QPalette:
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(45, 45, 45))
    pal.setColor(QPalette.WindowText, QColor(220, 220, 220))
    pal.setColor(QPalette.Base, QColor(30, 30, 30))
    pal.setColor(QPalette.AlternateBase, QColor(50, 50, 50))
    pal.setColor(QPalette.ToolTipBase, QColor(30, 30, 30))
    pal.setColor(QPalette.ToolTipText, QColor(220, 220, 220))
    pal.setColor(QPalette.Text, QColor(220, 220, 220))
    pal.setColor(QPalette.PlaceholderText, QColor(140, 140, 140))
    pal.setColor(QPalette.Button, QColor(60, 60, 60))
    pal.setColor(QPalette.ButtonText, QColor(220, 220, 220))
    pal.setColor(QPalette.BrightText, QColor(255, 80, 80))
    pal.setColor(QPalette.Link, QColor(100, 180, 255))
    pal.setColor(QPalette.Highlight, QColor(0, 120, 215))
    pal.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(120, 120, 120))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(120, 120, 120))
    return pal


class ThemeManager:
    def __init__(self, app: QApplication):
        self.app = app
        self._original_palette = QPalette(app.palette())
        try:
            self._original_style = app.style().name()
        except Exception:
            self._original_style = None

    def apply(self, mode: str) -> None:
        """mode: 'system' | 'light' | 'dark'."""
        if mode == "light":
            self.app.setStyle("Fusion")
            self.app.setPalette(_light_palette())
        elif mode == "dark":
            self.app.setStyle("Fusion")
            self.app.setPalette(_dark_palette())
        else:
            if self._original_style:
                try:
                    self.app.setStyle(self._original_style)
                except Exception:
                    pass
            self.app.setPalette(self._original_palette)