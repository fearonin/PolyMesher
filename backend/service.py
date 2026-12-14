import glob
import os
import shutil
from .backup import BackupManager
from .config import ConfigManager
from .database import DatabaseManager
from .exporter import TsvExporter
from .settings import SettingsManager
from .storage import PathManager
from .notetypes import NoteTypeManager

class PolyMesherService:
    def __init__(self, profile_dir: str):
        self.paths = PathManager(profile_dir)
        self.config = ConfigManager(self.paths)
        self.database = DatabaseManager(self.paths)
        self.settings = SettingsManager(self.paths)
        self.exporter = TsvExporter(self.paths, self.database, self.settings)
        self.backup = BackupManager(self.paths, self.config, self.database)
        self.notetypes = NoteTypeManager(self.paths)
        self._tree = self.config.load()
        self.sync_from_disk()

    def sync_from_disk(self) -> bool:
        """Scan PolyMesher_Spaces and merge any externally created folders into config."""
        changed = False
        if not os.path.isdir(self.paths.spaces_dir):
            return False

        for space in sorted(os.listdir(self.paths.spaces_dir)):
            space_path = os.path.join(self.paths.spaces_dir, space)
            if not os.path.isdir(space_path):
                continue
            if space not in self._tree:
                self._tree[space] = {}
                changed = True

            for cat in sorted(os.listdir(space_path)):
                cat_path = os.path.join(space_path, cat)
                if not os.path.isdir(cat_path):
                    continue
                if cat not in self._tree[space]:
                    self._tree[space][cat] = []
                    changed = True

                for src in sorted(os.listdir(cat_path)):
                    src_path = os.path.join(cat_path, src)
                    if not os.path.isdir(src_path):
                        continue
                    if src not in self._tree[space][cat]:
                        self._tree[space][cat].append(src)
                        changed = True

        if changed:
            self.config.save(self._tree)
        return changed

    def get_tree(self) -> dict: return self._tree

    def add_space(self, name):
        name = name.strip().replace(" ", "_")
        if not name: raise ValueError("Space name cannot be empty.")
        if name in self._tree: raise ValueError(f"Space '{name}' already exists.")
        self._tree[name] = {}
        self.config.save(self._tree)
        self.paths.ensure_space_dir(name)
        return name

    def rename_space(self, old, new):
        if old not in self._tree: raise ValueError(f"Space '{old}' not found.")
        new = new.strip().replace(" ", "_")
        if not new: raise ValueError("New name cannot be empty.")
        if new == old: return old
        if new in self._tree: raise ValueError(f"Space '{new}' already exists.")
        self._tree = {new if k == old else k: v for k, v in self._tree.items()}
        self.config.save(self._tree)
        old_dir, new_dir = self.paths.space_dir(old), self.paths.space_dir(new)
        if os.path.isdir(old_dir):
            try: os.rename(old_dir, new_dir)
            except OSError as exc: raise RuntimeError(f"Config updated, could not rename folder:\n{exc}")
        return new

    def delete_space(self, space):
        if space not in self._tree: raise ValueError(f"Space '{space}' not found.")
        del self._tree[space]
        self.config.save(self._tree)
        folder = self.paths.space_dir(space)
        if os.path.isdir(folder):
            try: shutil.rmtree(folder)
            except OSError as exc: raise RuntimeError(f"Config updated, could not delete folder:\n{exc}")

    def add_category(self, space, name):
        if space not in self._tree: raise ValueError(f"Space '{space}' not found.")
        name = name.strip().replace(" ", "_")
        if not name: raise ValueError("Category name cannot be empty.")
        if name in self._tree[space]: raise ValueError(f"Category '{name}' already exists.")
        self._tree[space][name] = []
        self.config.save(self._tree)
        self.paths.ensure_category_dir(space, name)
        return name

    def rename_category(self, space, old, new):
        if space not in self._tree or old not in self._tree[space]: raise ValueError(f"Category '{old}' not found.")
        new = new.strip().replace(" ", "_")
        if not new: raise ValueError("New name cannot be empty.")
        if new == old: return old
        if new in self._tree[space]: raise ValueError(f"Category '{new}' already exists.")
        self._tree[space] = {new if k == old else k: v for k, v in self._tree[space].items()}
        self.config.save(self._tree)
        old_dir, new_dir = self.paths.category_dir(space, old), self.paths.category_dir(space, new)
        if os.path.isdir(old_dir):
            try: os.rename(old_dir, new_dir)
            except OSError as exc: raise RuntimeError(f"Config updated, could not rename folder:\n{exc}")
        return new

    def delete_category(self, space, cat):
        if space not in self._tree or cat not in self._tree[space]: raise ValueError(f"Category '{cat}' not found.")
        del self._tree[space][cat]
        self.config.save(self._tree)
        folder = self.paths.category_dir(space, cat)
        if os.path.isdir(folder):
            try: shutil.rmtree(folder)
            except OSError as exc: raise RuntimeError(f"Config updated, could not delete folder:\n{exc}")

    def add_source(self, space, cat, name):
        if space not in self._tree or cat not in self._tree[space]: raise ValueError("Category not found.")
        name = name.strip().replace(" ", "_")
        if not name: raise ValueError("Source name cannot be empty.")
        if name in self._tree[space][cat]: raise ValueError(f"Source '{name}' already exists.")
        self._tree[space][cat].append(name)
        self.config.save(self._tree)
        self.paths.ensure_source_dir(space, cat, name)
        return name

    def rename_source(self, space, cat, old, new):
        if space not in self._tree or cat not in self._tree[space] or old not in self._tree[space][cat]:
            raise ValueError(f"Source '{old}' not found.")
        new = new.strip().replace(" ", "_")
        if not new: raise ValueError("New name cannot be empty.")
        if new == old: return old
        if new in self._tree[space][cat]: raise ValueError(f"Source '{new}' already exists.")
        idx = self._tree[space][cat].index(old)
        self._tree[space][cat][idx] = new
        self.config.save(self._tree)
        old_dir, new_dir = self.paths.source_dir(space, cat, old), self.paths.source_dir(space, cat, new)
        if os.path.isdir(old_dir):
            try: os.rename(old_dir, new_dir)
            except OSError as exc: raise RuntimeError(f"Config updated, could not rename folder:\n{exc}")
        return new

    def delete_source(self, space, cat, src):
        if space not in self._tree or cat not in self._tree[space] or src not in self._tree[space][cat]:
            raise ValueError(f"Source '{src}' not found.")
        self._tree[space][cat].remove(src)
        self.config.save(self._tree)
        folder = self.paths.source_dir(space, cat, src)
        if os.path.isdir(folder):
            try: shutil.rmtree(folder)
            except OSError as exc: raise RuntimeError(f"Config updated, could not delete folder:\n{exc}")

    # ---- COPY / PASTE SUPPORT ----

    def copy_category(self, src_space: str, cat: str, dest_space: str) -> str:
        if src_space not in self._tree or cat not in self._tree[src_space]:
            raise ValueError(f"Category '{cat}' not found in '{src_space}'.")
        if dest_space not in self._tree:
            raise ValueError(f"Destination space '{dest_space}' not found.")
        if dest_space == src_space:
            raise ValueError("Source and destination space are the same.")

        src_dir = self.paths.category_dir(src_space, cat)
        dst_dir = self.paths.category_dir(dest_space, cat)
        self.paths.ensure_category_dir(dest_space, cat)

        if os.path.isdir(src_dir):
            shutil.copytree(src_dir, dst_dir, dirs_exist_ok=True)

        # Merge any source names found on disk into config
        if os.path.isdir(dst_dir):
            for item in os.listdir(dst_dir):
                item_path = os.path.join(dst_dir, item)
                if os.path.isdir(item_path) and item not in self._tree[dest_space].get(cat, []):
                    self._tree[dest_space].setdefault(cat, []).append(item)

        if cat not in self._tree[dest_space]:
            self._tree[dest_space][cat] = []

        # Merge category db words into destination source dbs if needed
        for src in self._tree[dest_space][cat]:
            dst_db = os.path.join(self.paths.source_dir(dest_space, cat, src), self.paths.CATEGORY_DB_FILE)
            src_db = os.path.join(self.paths.source_dir(dest_space, cat, src), self.paths.CATEGORY_DB_FILE)
            if os.path.exists(dst_db):
                pass

        self.config.save(self._tree)
        return cat

    def copy_source(self, src_space: str, src_cat: str, src_name: str,
                    dest_space: str, dest_cat: str = None) -> str:
        if src_space not in self._tree or src_cat not in self._tree[src_space] or src_name not in self._tree[src_space][src_cat]:
            raise ValueError(f"Source '{src_name}' not found.")
        if dest_space not in self._tree:
            raise ValueError(f"Destination space '{dest_space}' not found.")
        if not dest_cat:
            dest_cat = src_cat
        if dest_space not in self._tree:
            raise ValueError("Destination space not found.")
        if dest_cat not in self._tree[dest_space]:
            self._tree[dest_space][dest_cat] = []
            self.paths.ensure_category_dir(dest_space, dest_cat)

        if dest_space == src_space and dest_cat == src_cat and dest_cat == src_cat and dest_space == src_space and dest_cat == src_cat and src_name == src_name and dest_space == src_space and dest_cat == src_cat and False:
            pass

        src_dir = self.paths.source_dir(src_space, src_cat, src_name)
        dst_dir = self.paths.source_dir(dest_space, dest_cat, src_name)
        self.paths.ensure_source_dir(dest_space, dest_cat, src_name)

        if os.path.isdir(src_dir):
            shutil.copytree(src_dir, dst_dir, dirs_exist_ok=True)

        if src_name not in self._tree[dest_space][dest_cat]:
            self._tree[dest_space][dest_cat].append(src_name)

        # Merge word database from source into destination source db
        src_words = self.database.load_category(src_space, src_cat, src_name)
        if src_words:
            dst_words = self.database.load_category(dest_space, dest_cat, src_name)
            dst_words.update(src_words)
            self.database.save_category(dest_space, dest_cat, src_name, dst_words)

        # Copy note type link if exists
        src_link_id = f"{src_space}/{src_cat}/{src_name}"
        dst_link_id = f"{dest_space}/{dest_cat}/{src_name}"
        links = self.notetypes.get_links()
        nt = links.get("Sources", {}).get(src_link_id)
        if nt and dest_space != src_space:
            self.notetypes.set_link("Sources", dst_link_id, nt)

        self.config.save(self._tree)
        return src_name

    def generate_tsv(self, space, cat, src, text, filter_mode):
        nt_name = self.notetypes.get_active_notetype(space, cat, src)
        fields = self.notetypes.get_types().get(nt_name, [])
        merge = self.settings.get("mergeOverflowIntoLastField", False)
        return self.exporter.export(space, cat, src, text, filter_mode, fields, merge)

    def export_database(self, path, tree_filter=None, with_metadata=True, full_cards=False):
        return self.backup.export(path, tree_filter, with_metadata, full_cards)

    def inspect_backup(self, path): return self.backup.inspect(path)

    def import_database(self, path, replace=False, full_cards=False):
        stats = self.backup.import_file(path, replace, full_cards)
        self._tree = self.config.load()
        self.sync_from_disk()
        return stats

    def preview_words(self, path, space, cat, src): return self.backup.preview_words(path, space, cat, src)
    def import_words(self, path, space, cat, src): return self.backup.import_words(path, space, cat, src)
    def count_words(self, space, cat, src): return len(self.database.load_category(space, cat, src))