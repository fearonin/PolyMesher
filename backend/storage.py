import json
import os

class PathManager:
    CONFIG_FILE = "config_tree.json"
    GLOBAL_DB_FILE = "global_db.json"
    SETTINGS_FILE = "settings.json"
    CATEGORY_DB_FILE = "db.json"
    NOTETYPES_FILE = "note_types.json"
    LINKS_FILE = "note_links.json"
    FULL_CARDS_FILE = "full_cards.json"          
    LEGACY_FULL_CARDS_FILE = "full_cards_db.json" 

    def __init__(self, profile_dir: str):
        self.profile_dir = os.path.abspath(profile_dir)
        self.data_dir = os.path.join(self.profile_dir, "PolyMesher_Data")
        self.spaces_dir = os.path.join(self.profile_dir, "PolyMesher_Spaces")
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.spaces_dir, exist_ok=True)

    @property
    def config_path(self) -> str:
        return os.path.join(self.data_dir, self.CONFIG_FILE)

    @property
    def global_db_path(self) -> str:
        return os.path.join(self.data_dir, self.GLOBAL_DB_FILE)

    @property
    def settings_path(self) -> str:
        return os.path.join(self.data_dir, self.SETTINGS_FILE)

    @property
    def notetypes_path(self) -> str:
        return os.path.join(self.data_dir, self.NOTETYPES_FILE)

    @property
    def links_path(self) -> str:
        return os.path.join(self.data_dir, self.LINKS_FILE)

    def space_dir(self, space: str) -> str:
        return os.path.join(self.spaces_dir, space)

    def category_dir(self, space: str, cat: str) -> str:
        return os.path.join(self.space_dir(space), cat)

    def source_dir(self, space: str, cat: str, src: str) -> str:
        return os.path.join(self.category_dir(space, cat), src)

    def category_db_path(self, space: str, cat: str, src: str) -> str:
        return os.path.join(self.source_dir(space, cat, src), self.CATEGORY_DB_FILE)

    def full_cards_db_path(self, space: str) -> str:
        return os.path.join(self.space_dir(space), "full_cards_db.json")

    def ensure_space_dir(self, space: str) -> str:
        path = self.space_dir(space)
        os.makedirs(path, exist_ok=True)
        return path

    def ensure_category_dir(self, space: str, cat: str) -> str:
        path = self.category_dir(space, cat)
        os.makedirs(path, exist_ok=True)
        return path

    def ensure_source_dir(self, space: str, cat: str, src: str) -> str:
        path = self.source_dir(space, cat, src)
        os.makedirs(path, exist_ok=True)
        return path

    def source_full_cards_path(self, space: str, cat: str, src: str) -> str:
        return os.path.join(self.source_dir(space, cat, src), self.FULL_CARDS_FILE)

    def full_cards_db_path(self, space: str) -> str:
        # Legacy (pre-1.1.1) Space-level file — only read during migration
        return os.path.join(self.space_dir(space), self.LEGACY_FULL_CARDS_FILE)

def atomic_json_write(path: str, data, indent: int = 2) -> None:
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp): os.remove(tmp)
        except OSError: pass
        raise

def atomic_json_read(path: str, default=None):
    if not os.path.exists(path): return default
    try:
        with open(path, "r", encoding="utf-8") as f: return json.load(f)
    except (json.JSONDecodeError, OSError): return default

def atomic_text_write(path: str, text: str) -> None:
    parent = os.path.dirname(path) or "."
    os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise