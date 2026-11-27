"""
PolyMesher — import/export.
Handles metadata backups AND plain word-list transfer.
"""

import glob
import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple

from .config import ConfigManager
from .database import DatabaseManager
from .storage import (
    PathManager,
    atomic_json_read,
    atomic_json_write,
    atomic_text_write,
)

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
        return sum(
            len(w) for w in self.category_dbs.values() if isinstance(w, list)
        )

    @property
    def global_words(self) -> int:
        return len(self.global_db)


@dataclass
class ExportStats:
    languages: int
    sources: int
    words: int
    metadata: bool
    file_path: str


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

    # ==================================================================
    # EXPORT
    # ==================================================================
    def export(
        self,
        path: str,
        tree_filter: Optional[Dict[str, List[str]]] = None,
        with_metadata: bool = True,
    ) -> ExportStats:
        """Export words from the selected sources.

        tree_filter=None  -> export everything (all languages + global DB).
        tree_filter={...} -> export only those category DBs (no global).
        """
        if tree_filter is None:
            tree_filter = self.config.load()
            include_global = True
        else:
            include_global = False

        if with_metadata:
            return self._export_metadata(path, tree_filter, include_global)
        return self._export_plain(path, tree_filter)

    def _export_metadata(
        self,
        path: str,
        tree_filter: Dict[str, List[str]],
        include_global: bool,
    ) -> ExportStats:
        category_dbs: Dict[str, list] = {}
        for lang, sources in tree_filter.items():
            for src in sources:
                words = self.database.load_category(lang, src)
                if words:
                    category_dbs[f"{lang}/{src}"] = sorted(words)

        data = {
            "app": APP_NAME,
            "format_version": BACKUP_FORMAT_VERSION,
            "type": "poly_mesher_export",
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "tree_structure": {k: list(v) for k, v in tree_filter.items()},
            "category_dbs": category_dbs,
            "global_db": (
                sorted(self.database.load_global()) if include_global else []
            ),
        }
        atomic_json_write(path, data, indent=2)

        return ExportStats(
            languages=len(tree_filter),
            sources=sum(len(s) for s in tree_filter.values()),
            words=sum(len(w) for w in category_dbs.values()),
            metadata=True,
            file_path=path,
        )

    def _export_plain(
        self,
        path: str,
        tree_filter: Dict[str, List[str]],
    ) -> ExportStats:
        all_words: Set[str] = set()
        for lang, sources in tree_filter.items():
            for src in sources:
                all_words.update(self.database.load_category(lang, src))

        text = "\n".join(sorted(all_words))
        if text:
            text += "\n"
        atomic_text_write(path, text)

        return ExportStats(
            languages=len(tree_filter),
            sources=sum(len(s) for s in tree_filter.values()),
            words=len(all_words),
            metadata=False,
            file_path=path,
        )

    # ==================================================================
    # PLAIN WORD IMPORT
    # ==================================================================
    def parse_word_file(self, path: str) -> Set[str]:
        """Extract unique words from any text file.
    
        Handles:
          • Anki TSV       — 2+ lines, consistent 2-10 fields each → first field
          • Word lists     — split on Tab / | / ; / : / ,  (highest-priority wins…)
                             …but actually *all* non-space delimiters are used at once
          • Space-separated — single-line files with spaces only
          • One-per-line   — fallback
    
        Multi-word entries ("feeling phony") are preserved whenever any non-space
        delimiter is present, which is the case in every real Anki export.
        """
        text = self._read_text_file(path)
        if not text.strip():
            return set()
    
        lines = [ln for ln in text.splitlines() if ln.strip()]
    
        # -------- Anki TSV mode --------------------------------------------
        if len(lines) >= 2:
            counts = [len(ln.split("\t")) for ln in lines]
            if all(2 <= c <= 10 for c in counts) and len(set(counts)) == 1:
                return {
                    ln.split("\t")[0].strip()
                    for ln in lines
                    if ln.split("\t")[0].strip()
                }
    
        # -------- word-list mode -------------------------------------------
        has_non_space_delim = any(ch in text for ch in "\t|;:,")
    
        if has_non_space_delim:
            words: Set[str] = set()
            for ln in lines:
                for part in re.split(r"[\t|;:,]", ln):
                    part = part.strip()
                    if part:
                        words.add(part)
            return words
    
        # No non-space delimiter found.
        if len(lines) == 1 and len(lines[0].split()) > 1:
            # Single line, space-separated
            return {w for w in lines[0].split() if w}
    
        # Multi-line, one entry per line (spaces are part of the entry)
        return {ln.strip() for ln in lines if ln.strip()}
    
    
    @staticmethod
    def _read_text_file(path: str) -> str:
        for enc in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
            try:
                with open(path, "r", encoding=enc) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
        raise ValueError("Cannot decode file with any supported encoding.")

    def preview_words(
        self, path: str, lang: str, src: str
    ) -> Tuple[int, int, int]:
        """Return (new, duplicate, total)."""
        incoming = self.parse_word_file(path)
        existing = self.database.load_category(lang, src)
        return (
            len(incoming - existing),
            len(incoming & existing),
            len(incoming),
        )

    def import_words(
        self, path: str, lang: str, src: str
    ) -> Tuple[int, int]:
        """Merge words from a plain file into lang/src. Return (added, skipped)."""
        incoming = self.parse_word_file(path)
        existing = self.database.load_category(lang, src)
        new = incoming - existing
        if new:
            existing.update(new)
            self.database.save_category(lang, src, existing)
        return len(new), len(incoming) - len(new)

    # ==================================================================
    # METADATA IMPORT
    # ==================================================================
    def inspect(self, path: str) -> BackupInfo:
        data = atomic_json_read(path)
        if not isinstance(data, dict):
            raise ValueError("Not a valid PolyMesher export file.")
        tree = data.get("tree_structure", {})
        cats = data.get("category_dbs", {})
        g = data.get("global_db", [])
        if not isinstance(tree, dict) or not isinstance(cats, dict):
            raise ValueError("Malformed tree / category data.")
        if not isinstance(g, list):
            g = []
        return BackupInfo(tree_structure=tree, category_dbs=cats, global_db=g)

    def import_file(self, path: str, replace: bool = False) -> BackupStats:
        info = self.inspect(path)

        if replace:
            self._clear_all_databases()
            tree: Dict[str, List[str]] = {}
        else:
            tree = self.config.load()

        # Structure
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

        # Category DBs (merge by default)
        cat_total = 0
        for key, words in info.category_dbs.items():
            if (
                not isinstance(key, str)
                or "/" not in key
                or not isinstance(words, list)
            ):
                continue
            lang, src = key.split("/", 1)
            if lang not in tree:
                continue
            if src not in tree[lang] and not replace:
                tree[lang].append(src)
            self.paths.ensure_category_dir(lang, src)

            valid = {w for w in words if isinstance(w, str)}
            cat_total += len(valid)

            if replace:
                self.database.save_category(lang, src, valid)
            else:
                merged = self.database.load_category(lang, src)
                merged.update(valid)
                self.database.save_category(lang, src, merged)

        # Global DB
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
            category_words=cat_total,
            global_words=len(valid_global),
        )

    def _clear_all_databases(self) -> None:
        gpath = self.paths.global_db_path
        if os.path.exists(gpath):
            try:
                os.remove(gpath)
            except OSError:
                pass
        pattern = os.path.join(
            self.paths.base_dir, "*", "*", self.paths.CATEGORY_DB_FILE
        )
        for fp in glob.glob(pattern):
            try:
                os.remove(fp)
            except OSError:
                pass