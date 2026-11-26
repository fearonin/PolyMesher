"""
PolyMesher — storage layer.
Path management and crash-safe JSON I/O. No UI dependencies.
"""

import json
import os


class PathManager:
    """Owns every filesystem path the app uses."""

    CONFIG_FILE = "config_tree.json"
    GLOBAL_DB_FILE = "global_db.json"
    CATEGORY_DB_FILE = "db.json"

    def __init__(self, base_dir: str):
        self.base_dir = os.path.abspath(base_dir)

    # ---- single files -------------------------------------------------
    @property
    def config_path(self) -> str:
        return os.path.join(self.base_dir, self.CONFIG_FILE)

    @property
    def global_db_path(self) -> str:
        return os.path.join(self.base_dir, self.GLOBAL_DB_FILE)

    # ---- directories --------------------------------------------------
    def language_dir(self, lang: str) -> str:
        return os.path.join(self.base_dir, lang)

    def category_dir(self, lang: str, source: str) -> str:
        return os.path.join(self.base_dir, lang, source)

    def category_db_path(self, lang: str, source: str) -> str:
        return os.path.join(self.category_dir(lang, source), self.CATEGORY_DB_FILE)

    # ---- ensured existence -------------------------------------------
    def ensure_language_dir(self, lang: str) -> str:
        path = self.language_dir(lang)
        os.makedirs(path, exist_ok=True)
        return path

    def ensure_category_dir(self, lang: str, source: str) -> str:
        path = self.category_dir(lang, source)
        os.makedirs(path, exist_ok=True)
        return path


def atomic_json_write(path: str, data, indent: int = 2) -> None:
    """Write JSON via a .tmp file + os.replace so crashes can't corrupt data."""
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise


def atomic_json_read(path: str, default=None):
    """Read JSON; return `default` if missing or invalid."""
    if not os.path.exists(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return default