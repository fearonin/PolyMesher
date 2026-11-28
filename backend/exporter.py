"""
PolyMesher — TSV exporter.
"""

import glob
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Set

from .database import DatabaseManager
from .storage import PathManager


@dataclass
class ExportResult:
    file_path: str
    added: int
    skipped: int


class TsvExporter:
    def __init__(self, paths: PathManager, database: DatabaseManager):
        self.paths = paths
        self.database = database

    def export(
        self,
        lang: str,
        source: str,
        text: str,
        filter_mode: str,
    ) -> ExportResult:
        """
        filter_mode: "none" | "category" | "global"
        Raises ValueError on bad input, OSError on disk failure.
        """
        if not text.strip():
            raise ValueError("The text area is empty")

        target_folder = self.paths.ensure_category_dir(lang, source)
        current_index = self._next_index(target_folder, source)

        existing: Optional[Set[str]] = None
        if filter_mode == "global":
            existing = self.database.load_global()
        elif filter_mode == "category":
            existing = self.database.load_category(lang, source)

        filtered_lines = []
        new_words: Set[str] = set()
        skipped = 0

        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                filtered_lines.append(line)
                continue
            first_word = line.split("\t")[0].strip()
            if not first_word:
                filtered_lines.append(line)
                continue
            if existing is not None and first_word in existing:
                skipped += 1
                continue
            if existing is not None:
                new_words.add(first_word)
            filtered_lines.append(line)

        # Persist DB *before* writing TSV — if the DB save fails, nothing is lost.
        if existing is not None and new_words:
            existing.update(new_words)
            if filter_mode == "global":
                self.database.save_global(existing)
            else:
                self.database.save_category(lang, source, existing)

        today = datetime.now().strftime("%Y-%m-%d")
        file_name = f"{source}_{today}_№{current_index}.txt"
        full_path = os.path.join(target_folder, file_name)

        with open(full_path, "w", encoding="utf-8") as f:
            f.write("\n".join(filtered_lines))

        # Cleanup *after* successful write (stability improvement vs original).
        self._cleanup_old(target_folder, source, keep=full_path)

        return ExportResult(file_path=full_path, added=len(new_words), skipped=skipped)

    # ---- helpers ------------------------------------------------------
    @staticmethod
    def _next_index(folder: str, source: str) -> int:
        pattern = os.path.join(folder, f"{source}_*_№*.txt")
        numbers = []
        for fp in glob.glob(pattern):
            base = os.path.basename(fp)
            if "№" in base:
                num_str = base.split("№")[-1].replace(".txt", "")
                if num_str.isdigit():
                    numbers.append(int(num_str))
        return (max(numbers) + 1) if numbers else 1

    @staticmethod
    def _cleanup_old(folder: str, source: str, keep: str) -> None:
        for ext in ("txt", "tsv"):
            pattern = os.path.join(folder, f"{source}_*_№*.{ext}")
            for fp in glob.glob(pattern):
                if os.path.abspath(fp) == os.path.abspath(keep):
                    continue
                try:
                    os.remove(fp)
                except OSError:
                    pass