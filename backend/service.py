"""
PolyMesher — service facade.
The single object the frontend talks to. All errors surface as exceptions.
"""

from .backup import BackupInfo, BackupManager, BackupStats
from .config import ConfigManager
from .database import DatabaseManager
from .exporter import ExportResult, TsvExporter
from .storage import PathManager


class PolyMesherService:
    def __init__(self, base_dir: str):
        self.paths = PathManager(base_dir)
        self.config = ConfigManager(self.paths)
        self.database = DatabaseManager(self.paths)
        self.exporter = TsvExporter(self.paths, self.database)
        self.backup = BackupManager(self.paths, self.config, self.database)
        self._tree = self.config.load()

    # ---- tree read ----------------------------------------------------
    def get_tree(self) -> dict:
        return self._tree

    # ---- tree mutations ----------------------------------------------
    def add_language(self, name: str) -> str:
        name = name.strip().replace(" ", "_")
        if not name:
            raise ValueError("Language name cannot be empty.")
        if name in self._tree:
            raise ValueError(f"Language '{name}' already exists.")
        self._tree[name] = []
        self.config.save(self._tree)
        self.paths.ensure_language_dir(name)
        return name

    def add_source(self, lang: str, src: str) -> str:
        if lang not in self._tree:
            raise ValueError(f"Language '{lang}' not found.")
        src = src.strip().replace(" ", "_")
        if not src:
            raise ValueError("Source name cannot be empty.")
        if src in self._tree[lang]:
            raise ValueError(f"Source '{src}' already exists under '{lang}'.")
        self._tree[lang].append(src)
        self.config.save(self._tree)
        self.paths.ensure_category_dir(lang, src)
        return src

    def delete_language(self, lang: str) -> None:
        if lang not in self._tree:
            raise ValueError(f"Language '{lang}' not found.")
        del self._tree[lang]
        self.config.save(self._tree)

    def delete_source(self, lang: str, src: str) -> None:
        if lang not in self._tree or src not in self._tree[lang]:
            raise ValueError(f"Source '{src}' not found under '{lang}'.")
        self._tree[lang].remove(src)
        self.config.save(self._tree)

    # ---- export ------------------------------------------------------
    def generate_tsv(
        self, lang: str, src: str, text: str, filter_mode: str
    ) -> ExportResult:
        if lang not in self._tree or src not in self._tree.get(lang, []):
            raise ValueError("Selected source is no longer in the tree.")
        return self.exporter.export(lang, src, text, filter_mode)

    # ---- backup ------------------------------------------------------
    def export_database(self, path: str) -> BackupStats:
        return self.backup.export(path)

    def inspect_backup(self, path: str) -> BackupInfo:
        return self.backup.inspect(path)

    def import_database(self, path: str, replace: bool) -> BackupStats:
        stats = self.backup.import_file(path, replace)
        self._tree = self.config.load()
        return stats