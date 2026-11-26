"""
PolyMesher — full database backup / restore.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict

from .config import ConfigManager
from .database import DatabaseManager
from .storage import PathManager, atomic_json_read, atomic_json_write

BACKUP_FORMAT_VERSION = 1
APP_NAME = "PolyMesher"


@dataclass
class BackupStats:
    languages: int
    categories: int
    category_words: int
    global_words: int


@dataclass
class BackupInfo:
    tree_structure: Dict[str, Any]
    category_dbs: Dict[str, Any]
    global_db: list

    @property
    def languages(self) -> int:
        return len(self.tree_structure)

    @property
    def categories(self) -> int:
        return len(self.category_dbs)

    @property
    def category_words(self) -> int:
        return sum(len(w) for w in self.category_dbs.values() if isinstance(w, list))

    @property
    def global_words(self) -> int:
        return len(self.global_db)


class BackupManager:
    def __init__(
        self,
        paths: PathManager,
        config: ConfigManager,
        database: DatabaseManager,
    ):
        self.paths = paths
        self.config = config
        self.database = database

    # ---- export -------------------------------------------------------
    def export(self, path: str) -> BackupStats:
        tree = self.config.load()
        category_dbs: Dict[str, list] = {}
        for lang, sources in tree.items():
            for src in sources:
                category_dbs[f"{lang}/{src}"] = sorted(
                    self.database.load_category(lang, src)
                )
        global_db = sorted(self.database.load_global())

        data = {
            "app": APP_NAME,
            "format_version": BACKUP_FORMAT_VERSION,
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "tree_structure": tree,
            "global_db": global_db,
            "category_dbs": category_dbs,
        }
        atomic_json_write(path, data, indent=2)

        return BackupStats(
            languages=len(tree),
            categories=len(category_dbs),
            category_words=sum(len(w) for w in category_dbs.values()),
            global_words=len(global_db),
        )

    # ---- inspect (before committing to an import) ---------------------
    def inspect(self, path: str) -> BackupInfo:
        data = atomic_json_read(path)
        if not isinstance(data, dict):
            raise ValueError("Not a valid PolyMesher backup file.")
        tree = data.get("tree_structure", {})
        cats = data.get("category_dbs", {})
        global_db = data.get("global_db", [])
        if not isinstance(tree, dict) or not isinstance(cats, dict):
            raise ValueError("Malformed tree / category data in backup.")
        if not isinstance(global_db, list):
            global_db = []
        return BackupInfo(tree_structure=tree, category_dbs=cats, global_db=global_db)

    # ---- import -------------------------------------------------------
    def import_file(self, path: str, replace: bool) -> BackupStats:
        info = self.inspect(path)

        if replace:
            self._clear_all_databases()
            tree: Dict[str, list] = {}
        else:
            tree = self.config.load()

        # Apply tree
        for lang, sources in info.tree_structure.items():
            if not isinstance(lang, str) or not isinstance(sources, list):
                continue
            tree.setdefault(lang, [])
            self.paths.ensure_language_dir(lang)
            for src in sources:
                if isinstance(src, str) and src not in tree[lang]:
                    tree[lang].append(src)
                if isinstance(src, str):
                    self.paths.ensure_category_dir(lang, src)

        # Apply category DBs
        cat_word_total = 0
        for key, words in info.category_dbs.items():
            if not isinstance(key, str) or "/" not in key or not isinstance(words, list):
                continue
            lang, src = key.split("/", 1)
            if lang not in tree:
                continue
            if src not in tree[lang] and not replace:
                tree[lang].append(src)
            self.paths.ensure_category_dir(lang, src)

            valid = {w for w in words if isinstance(w, str)}
            cat_word_total += len(valid)

            if replace:
                self.database.save_category(lang, src, valid)
            else:
                merged = self.database.load_category(lang, src)
                merged.update(valid)
                self.database.save_category(lang, src, merged)

        # Apply global DB
        valid_global = {w for w in info.global_db if isinstance(w, str)}
        if replace:
            if valid_global:
                self.database.save_global(valid_global)
        else:
            merged = self.database.load_global()
            merged.update(valid_global)
            if merged:
                self.database.save_global(merged)

        self.config.save(tree)

        return BackupStats(
            languages=len(tree),
            categories=len(info.category_dbs),
            category_words=cat_word_total,
            global_words=len(valid_global),
        )

    def _clear_all_databases(self) -> None:
        for path in [self.paths.global_db_path]:
            try:
                import os
                if os.path.exists(path):
                    os.remove(path)
            except OSError:
                pass
        # every <lang>/<src>/db.json
        import glob
        import os
        pattern = os.path.join(self.paths.base_dir, "*", "*", self.paths.CATEGORY_DB_FILE)
        for fp in glob.glob(pattern):
            try:
                os.remove(fp)
            except OSError:
                pass