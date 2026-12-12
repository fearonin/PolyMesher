from typing import Set, List
from .storage import PathManager, atomic_json_read, atomic_json_write

class DatabaseManager:
    def __init__(self, paths: PathManager):
        self.paths = paths

    def load_category(self, space: str, cat: str, src: str) -> Set[str]:
        return self._load_set(self.paths.category_db_path(space, cat, src))

    def save_category(self, space: str, cat: str, src: str, words: Set[str]) -> None:
        self._save_set(self.paths.category_db_path(space, cat, src), words)

    def load_global(self) -> Set[str]:
        return self._load_set(self.paths.global_db_path)

    def save_global(self, words: Set[str]) -> None:
        self._save_set(self.paths.global_db_path, words)

    # --- NEW METHODS FOR FULL CARDS ---
    def load_full_cards(self, space: str) -> List[str]:
        raw = atomic_json_read(self.paths.full_cards_db_path(space))
        return raw if isinstance(raw, list) else []

    def save_full_cards(self, space: str, cards: List[str]) -> None:
        atomic_json_write(self.paths.full_cards_db_path(space), cards, indent=2)
    # ----------------------------------

    @staticmethod
    def _load_set(path: str) -> Set[str]:
        raw = atomic_json_read(path)
        return {w for w in raw if isinstance(w, str)} if isinstance(raw, list) else set()

    @staticmethod
    def _save_set(path: str, words: Set[str]) -> None:
        atomic_json_write(path, sorted(words), indent=2)