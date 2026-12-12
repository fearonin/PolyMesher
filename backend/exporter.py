import glob
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Set
from .database import DatabaseManager
from .storage import PathManager
from .settings import SettingsManager

@dataclass
class ExportResult:
    file_path: str
    added: int
    skipped: int

class TsvExporter:
    def __init__(self, paths: PathManager, database: DatabaseManager, settings: SettingsManager):
        self.paths = paths
        self.database = database
        self.settings = settings

    def export(self, space: str, cat: str, src: str, text: str, filter_mode: str,
               fields: list = None, merge_overflow: bool = False) -> ExportResult:
        if not text.strip(): raise ValueError("The text area is empty")
        target_folder = self.paths.ensure_source_dir(space, cat, src)
        current_index = self._next_index(target_folder, src)
    
        existing: Optional[Set[str]] = None
        if filter_mode == "global": existing = self.database.load_global()
        elif filter_mode == "category": existing = self.database.load_category(space, cat, src)
    
        filtered_lines = []
        new_words: Set[str] = set()
        skipped = 0
        N = len(fields) if fields else 0
    
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped: continue
    
            # --- NEW: normalize columns against note type ---
            if N:
                parts = line.split("\t")
                if len(parts) > N:
                    if merge_overflow:
                        extras = " ".join(p.strip() for p in parts[N:] if p.strip())
                        merged = " ".join(x for x in (parts[N - 1], extras) if x)
                        parts = parts[:N - 1] + [merged]
                    else:
                        parts = parts[:N]
                elif len(parts) < N:
                    parts = parts + [""] * (N - len(parts))
                line = "\t".join(parts)
            # --- end NEW ---
    
            first_word = line.split("\t")[0].strip()
            if not first_word: continue
            if existing is not None and first_word in existing:
                skipped += 1
                continue
            if existing is not None: new_words.add(first_word)
            filtered_lines.append(line)

        if existing is not None and new_words:
            existing.update(new_words)
            if filter_mode == "global": self.database.save_global(existing)
            else: self.database.save_category(space, cat, src, existing)

        # --- NEW: Save full cards if enabled ---
        if self.settings.get("storeFullCards"):
            full_cards = self.database.load_full_cards(space)
            existing_set = set(full_cards)
            new_cards_added = False
            for line in filtered_lines:
                if line.strip() and line not in existing_set:
                    full_cards.append(line)
                    existing_set.add(line)
                    new_cards_added = True
            if new_cards_added:
                self.database.save_full_cards(space, full_cards)
        # ---------------------------------------

        today = datetime.now().strftime("%Y-%m-%d")
        file_name = f"{src}_{today}_№{current_index}.txt"
        full_path = os.path.join(target_folder, file_name)

        with open(full_path, "w", encoding="utf-8") as f:
            f.write("\n".join(filtered_lines))

        self._cleanup_old(target_folder, src, keep=full_path)
        return ExportResult(file_path=full_path, added=len(new_words), skipped=skipped)

    @staticmethod
    def _next_index(folder: str, src: str) -> int:
        pattern = os.path.join(folder, f"{src}_*_№*.txt")
        numbers = []
        for fp in glob.glob(pattern):
            base = os.path.basename(fp)
            if "№" in base:
                num_str = base.split("№")[-1].replace(".txt", "")
                if num_str.isdigit(): numbers.append(int(num_str))
        return (max(numbers) + 1) if numbers else 1

    @staticmethod
    def _cleanup_old(folder: str, src: str, keep: str) -> None:
        for ext in ("txt", "tsv"):
            pattern = os.path.join(folder, f"{src}_*_№*.{ext}")
            for fp in glob.glob(pattern):
                if os.path.abspath(fp) == os.path.abspath(keep): continue
                try: os.remove(fp)
                except OSError: pass