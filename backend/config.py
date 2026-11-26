"""
PolyMesher — tree configuration.
Validates and persists the language -> source hierarchy.
"""

from typing import Dict, List

from .storage import PathManager, atomic_json_read, atomic_json_write

DEFAULT_TREE: Dict[str, List[str]] = {"English": ["General_Verbs"]}


class ConfigManager:
    def __init__(self, paths: PathManager):
        self.paths = paths

    def load(self) -> Dict[str, List[str]]:
        raw = atomic_json_read(self.paths.config_path)
        if isinstance(raw, dict):
            cleaned: Dict[str, List[str]] = {}
            for lang, sources in raw.items():
                if isinstance(lang, str) and isinstance(sources, list):
                    cleaned[lang] = [s for s in sources if isinstance(s, str)]
            if cleaned:
                return cleaned
        return {k: list(v) for k, v in DEFAULT_TREE.items()}

    def save(self, tree: Dict[str, List[str]]) -> None:
        atomic_json_write(self.paths.config_path, tree, indent=4)