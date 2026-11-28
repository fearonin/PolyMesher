from typing import Dict, List
from .storage import PathManager, atomic_json_read, atomic_json_write

DEFAULT_TREE = {"Languages": {"English": ["General_Verbs"]}}

class ConfigManager:
    def __init__(self, paths: PathManager):
        self.paths = paths

    def load(self) -> Dict[str, Dict[str, List[str]]]:
        raw = atomic_json_read(self.paths.config_path)
        if isinstance(raw, dict):
            cleaned = {}
            for space, cats in raw.items():
                if isinstance(space, str) and isinstance(cats, dict):
                    cleaned_space = {}
                    for cat, sources in cats.items():
                        if isinstance(cat, str) and isinstance(sources, list):
                            cleaned_space[cat] = [s for s in sources if isinstance(s, str)]
                    cleaned[space] = cleaned_space
            if cleaned: return cleaned
        return {k: dict(v) for k, v in DEFAULT_TREE.items()}

    def save(self, tree: Dict[str, Dict[str, List[str]]]) -> None:
        atomic_json_write(self.paths.config_path, tree, indent=4)