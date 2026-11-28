"""
PolyMesher — service facade.
The single object the frontend talks to. All errors surface as exceptions.
"""
import os
import shutil

from .backup import BackupInfo, BackupStats, ExportStats, BackupManager
from .config import ConfigManager
from .settings import SettingsManager
from .database import DatabaseManager
from .exporter import ExportResult, TsvExporter
from .storage import PathManager


class PolyMesherService:
    def __init__(self, base_dir: str):
        self.paths = PathManager(base_dir)
        self.config = ConfigManager(self.paths)
        self.database = DatabaseManager(self.paths)
        self.settings = SettingsManager(self.paths)        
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
    
        folder = self.paths.language_dir(lang)
        if os.path.isdir(folder):
            try:
                shutil.rmtree(folder)
            except OSError as exc:
                raise RuntimeError(
                    f"Config updated, but could not delete folder:\n{exc}"
                )
    
    def delete_source(self, lang: str, src: str) -> None:
        if lang not in self._tree or src not in self._tree[lang]:
            raise ValueError(f"Source '{src}' not found under '{lang}'.")
        self._tree[lang].remove(src)
        self.config.save(self._tree)
    
        folder = self.paths.category_dir(lang, src)
        if os.path.isdir(folder):
            try:
                shutil.rmtree(folder)
            except OSError as exc:
                raise RuntimeError(
                    f"Config updated, but could not delete folder:\n{exc}"
                )
    
    # ---- rename ---------------------------------------------------------
    
    def rename_language(self, old: str, new: str) -> str:
        if old not in self._tree:
            raise ValueError(f"Language '{old}' not found.")
        new = new.strip().replace(" ", "_")
        if not new:
            raise ValueError("New name cannot be empty.")
        if new == old:
            return old
        if new in self._tree:
            raise ValueError(f"Language '{new}' already exists.")
    
        self._tree = {new if k == old else k: v for k, v in self._tree.items()}
        self.config.save(self._tree)
    
        old_dir = self.paths.language_dir(old)
        new_dir = self.paths.language_dir(new)
        if os.path.isdir(old_dir):
            try:
                os.rename(old_dir, new_dir)
            except OSError as exc:
                raise RuntimeError(
                    f"Config updated, but could not rename folder:\n{exc}"
                )
        return new
    
    def rename_source(self, lang: str, old: str, new: str) -> str:
        if lang not in self._tree or old not in self._tree[lang]:
            raise ValueError(f"Source '{old}' not found under '{lang}'.")
        new = new.strip().replace(" ", "_")
        if not new:
            raise ValueError("New name cannot be empty.")
        if new == old:
            return old
        if new in self._tree[lang]:
            raise ValueError(f"Source '{new}' already exists under '{lang}'.")
    
        idx = self._tree[lang].index(old)
        self._tree[lang][idx] = new
        self.config.save(self._tree)
    
        old_dir = self.paths.category_dir(lang, old)
        new_dir = self.paths.category_dir(lang, new)
        if os.path.isdir(old_dir):
            try:
                os.rename(old_dir, new_dir)
            except OSError as exc:
                raise RuntimeError(
                    f"Config updated, but could not rename folder:\n{exc}"
                )
        return new

    # ---- export ------------------------------------------------------
    def generate_tsv(
        self, lang: str, src: str, text: str, filter_mode: str
    ) -> ExportResult:
        if lang not in self._tree or src not in self._tree.get(lang, []):
            raise ValueError("Selected source is no longer in the tree.")
        return self.exporter.export(lang, src, text, filter_mode)

    # ---- backup ------------------------------------------------------
    def export_database(
        self,
        path: str,
        tree_filter=None,
        with_metadata: bool = True,
    ) -> ExportStats:
        """Export a selection (or all) as metadata JSON or plain word list."""
        return self.backup.export(path, tree_filter, with_metadata)
    
    def inspect_backup(self, path: str) -> BackupInfo:
        return self.backup.inspect(path)
    
    def import_database(self, path: str, replace: bool = False) -> BackupStats:
        stats = self.backup.import_file(path, replace)
        self._tree = self.config.load()
        return stats
    
    def preview_words(self, path: str, lang: str, src: str) -> tuple:
        """Return (new, duplicate, total)."""
        return self.backup.preview_words(path, lang, src)
    
    def import_words(self, path: str, lang: str, src: str) -> tuple:
        """Return (added, skipped)."""
        return self.backup.import_words(path, lang, src)
    
    def count_words(self, lang: str, src: str) -> int:
        """Used by the export dialog preview."""
        return len(self.database.load_category(lang, src))