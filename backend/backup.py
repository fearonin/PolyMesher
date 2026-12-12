import glob
import os
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, List, Optional, Set, Tuple
from .config import ConfigManager
from .database import DatabaseManager
from .storage import PathManager, atomic_json_read, atomic_json_write, atomic_text_write

BACKUP_FORMAT_VERSION = 2
APP_NAME = "PolyMesher"

@dataclass
class BackupStats:
    spaces: int
    categories: int
    sources: int
    words: int
    global_words: int

@dataclass
class BackupInfo:
    tree_structure: Dict[str, Any]
    category_dbs: Dict[str, Any]
    global_db: list
    @property
    def spaces(self): return len(self.tree_structure)
    @property
    def categories(self): return sum(len(c) for c in self.tree_structure.values())
    @property
    def sources(self): return sum(len(s) for c in self.tree_structure.values() for s in c.values())
    @property
    def category_words(self): return sum(len(w) for w in self.category_dbs.values() if isinstance(w, list))
    @property
    def global_words(self): return len(self.global_db)

@dataclass
class ExportStats:
    spaces: int
    sources: int
    words: int
    metadata: bool
    file_path: str

class BackupManager:
    def __init__(self, paths, config, database):
        self.paths = paths
        self.config = config
        self.database = database

    def export(self, path: str, tree_filter: Optional[Dict[str, Dict[str, List[str]]]] = None, with_metadata: bool = True, full_cards: bool = False) -> ExportStats:
        if tree_filter is None:
            tree_filter = self.config.load()
            include_global = True
        else:
            include_global = False

        # --- NEW: FULL CARDS EXPORT ---
        if full_cards:
            data = {
                "app": APP_NAME,
                "format_version": BACKUP_FORMAT_VERSION,
                "type": "poly_mesher_full_cards_export",
                "exported_at": datetime.now().isoformat(timespec="seconds"),
                "tree_structure": tree_filter,
                "full_cards": {}
            }
            total_cards = 0
            for space, cats in tree_filter.items():
                cards = self.database.load_full_cards(space)
                if cards:
                    data["full_cards"][space] = cards
                    total_cards += len(cards)
            
            atomic_json_write(path, data, indent=2)
            return ExportStats(
                spaces=len(tree_filter),
                sources=sum(len(srcs) for cats in tree_filter.values() for srcs in cats.values()),
                words=total_cards,
                metadata=True,
                file_path=path
            )
        # ------------------------------

        category_dbs = {}
        for space, cats in tree_filter.items():
            for cat, srcs in cats.items():
                for src in srcs:
                    words = self.database.load_category(space, cat, src)
                    if words: category_dbs[f"{space}/{cat}/{src}"] = sorted(words)

        if with_metadata:
            data = {
                "app": APP_NAME,
                "format_version": BACKUP_FORMAT_VERSION,
                "type": "poly_mesher_export",
                "exported_at": datetime.now().isoformat(timespec="seconds"),
                "tree_structure": tree_filter,
                "category_dbs": category_dbs,
                "global_db": sorted(self.database.load_global()) if include_global else []
            }
            atomic_json_write(path, data, indent=2)
            meta = True
        else:
            all_words = set()
            for w in category_dbs.values(): all_words.update(w)
            atomic_text_write(path, "\n".join(sorted(all_words)) + ("\n" if all_words else ""))
            meta = False

        return ExportStats(
            spaces=len(tree_filter),
            sources=sum(len(srcs) for cats in tree_filter.values() for srcs in cats.values()),
            words=sum(len(w) for w in category_dbs.values()),
            metadata=meta,
            file_path=path
        )

    def parse_word_file(self, path: str) -> Set[str]:
        text = self._read_text_file(path)
        if not text.strip(): return set()
        lines = [ln for ln in text.splitlines() if ln.strip()]
        if len(lines) >= 2:
            counts = [len(ln.split("\t")) for ln in lines]
            if all(2 <= c <= 10 for c in counts) and len(set(counts)) == 1:
                return {ln.split("\t")[0].strip() for ln in lines if ln.split("\t")[0].strip()}

        has_non_space = any(ch in text for ch in "\t|;:,")
        if has_non_space:
            words = set()
            for ln in lines:
                for part in re.split(r"[\t|;:,]", ln):
                    part = part.strip()
                    if part: words.add(part)
            return words

        if len(lines) == 1 and len(lines[0].split()) > 1:
            return {w for w in lines[0].split() if w}
        return {ln.strip() for ln in lines if ln.strip()}

    @staticmethod
    def _read_text_file(path: str) -> str:
        for enc in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
            try:
                with open(path, "r", encoding=enc) as f: return f.read()
            except UnicodeDecodeError: continue
        raise ValueError("Cannot decode file with any supported encoding.")

    def preview_words(self, path, space, cat, src):
        incoming = self.parse_word_file(path)
        existing = self.database.load_category(space, cat, src)
        return len(incoming - existing), len(incoming & existing), len(incoming)

    def import_words(self, path, space, cat, src):
        incoming = self.parse_word_file(path)
        existing = self.database.load_category(space, cat, src)
        new = incoming - existing
        if new:
            existing.update(new)
            self.database.save_category(space, cat, src, existing)
        return len(new), len(incoming) - len(new)

    def inspect(self, path):
        data = atomic_json_read(path)
        if not isinstance(data, dict): raise ValueError("Not a valid PolyMesher export file.")
        return BackupInfo(
            tree_structure=data.get("tree_structure", {}),
            category_dbs=data.get("category_dbs", {}),
            global_db=data.get("global_db", [])
        )

    def import_file(self, path: str, replace=False, full_cards=False):
        data = atomic_json_read(path)
        if not isinstance(data, dict): raise ValueError("Not a valid PolyMesher export file.")

        # --- NEW: FULL CARDS IMPORT ---
        if full_cards:
            if "full_cards" not in data:
                raise ValueError("Not a valid Full Cards export file.")
            
            total_cards = 0
            for space, cards in data["full_cards"].items():
                if not isinstance(cards, list): continue
                if replace:
                    self.database.save_full_cards(space, cards)
                    total_cards += len(cards)
                else:
                    existing = set(self.database.load_full_cards(space))
                    new_cards = [c for c in cards if isinstance(c, str)]
                    existing.update(new_cards)
                    self.database.save_full_cards(space, list(existing))
                    total_cards += len(new_cards)
            
            return BackupStats(spaces=len(data["full_cards"]), categories=0, sources=0, words=total_cards, global_words=0)
        # ------------------------------

        info = self.inspect(path)
        if replace:
            self._clear_all_databases()
            tree = {}
        else:
            tree = self.config.load()

        for space, cats in info.tree_structure.items():
            if not isinstance(space, str) or not isinstance(cats, dict): continue
            tree.setdefault(space, {})
            self.paths.ensure_space_dir(space)
            for cat, srcs in cats.items():
                if not isinstance(cat, str) or not isinstance(srcs, list): continue
                tree[space].setdefault(cat, [])
                self.paths.ensure_category_dir(space, cat)
                for src in srcs:
                    if isinstance(src, str) and src not in tree[space][cat]:
                        tree[space][cat].append(src)
                    if isinstance(src, str): self.paths.ensure_source_dir(space, cat, src)

        cat_total = 0
        for key, words in info.category_dbs.items():
            if not isinstance(key, str) or not isinstance(words, list): continue
            parts = key.split("/")
            if len(parts) != 3: continue
            space, cat, src = parts
            if space not in tree: continue
            if cat not in tree[space] and not replace: tree[space][cat] = []
            if src not in tree[space].get(cat, []) and not replace: tree[space][cat].append(src)
            self.paths.ensure_source_dir(space, cat, src)

            valid = {w for w in words if isinstance(w, str)}
            cat_total += len(valid)

            if replace: self.database.save_category(space, cat, src, valid)
            else:
                merged = self.database.load_category(space, cat, src)
                merged.update(valid)
                self.database.save_category(space, cat, src, merged)

        valid_global = {w for w in info.global_db if isinstance(w, str)}
        if replace:
            if valid_global: self.database.save_global(valid_global)
        else:
            merged = self.database.load_global()
            merged.update(valid_global)
            if merged: self.database.save_global(merged)

        self.config.save(tree)
        return BackupStats(
            spaces=len(tree),
            categories=sum(len(c) for c in tree.values()),
            sources=sum(len(s) for c in tree.values() for s in c.values()),
            words=cat_total,
            global_words=len(valid_global)
        )

    def _clear_all_databases(self):
        if os.path.exists(self.paths.global_db_path):
            try: os.remove(self.paths.global_db_path)
            except OSError: pass
        pattern = os.path.join(self.paths.spaces_dir, "*", "*", "*", self.paths.CATEGORY_DB_FILE)
        for fp in glob.glob(pattern):
            try: os.remove(fp)
            except OSError: pass