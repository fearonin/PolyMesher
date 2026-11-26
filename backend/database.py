"""
PolyMesher — word databases (per-category and global).
"""

from typing import Set

from .storage import PathManager, atomic_json_read, atomic_json_write


class DatabaseManager:
    def __init__(self, paths: PathManager):
        self.paths = paths

    # ---- category -----------------------------------------------------
    def load_category(self, lang: str, source: str) -> Set[str]:
        path = self.paths.category_db_path(lang, source)
        return self._load_set(path)

    def save_category(self, lang: str, source: str, words: Set[str]) -> None:
        path = self.paths.category_db_path(lang, source)
        self._save_set(path, words)

    # ---- global -------------------------------------------------------
    def load_global(self) -> Set[str]:
        return self._load_set(self.paths.global_db_path)

    def save_global(self, words: Set[str]) -> None:
        self._save_set(self.paths.global_db_path, words)

    # ---- helpers ------------------------------------------------------
    @staticmethod
    def _load_set(path: str) -> Set[str]:
        raw = atomic_json_read(path)
        if isinstance(raw, list):
            return {w for w in raw if isinstance(w, str)}
        return set()

    @staticmethod
    def _save_set(path: str, words: Set[str]) -> None:
        atomic_json_write(path, sorted(words), indent=2)