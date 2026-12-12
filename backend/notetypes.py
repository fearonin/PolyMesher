from .storage import PathManager, atomic_json_read, atomic_json_write

class NoteTypeManager:
    def __init__(self, paths: PathManager):
        self.paths = paths
        self._types = atomic_json_read(self.paths.notetypes_path, {})
        self._links = atomic_json_read(self.paths.links_path, {"Spaces": {}, "Sources": {}})

    def get_types(self) -> dict:
        return self._types

    def save_types(self):
        atomic_json_write(self.paths.notetypes_path, self._types)

    def add_type(self, name: str, fields: list):
        name = name.strip().replace(" ", "_")
        if not name: raise ValueError("Name required")
        self._types[name] = fields
        self.save_types()
        return name

    def delete_type(self, name: str):
        if name in self._types:
            del self._types[name]
            # Clean up links
            for k in list(self._links["Spaces"].keys()):
                if self._links["Spaces"][k] == name: del self._links["Spaces"][k]
            for k in list(self._links["Sources"].keys()):
                if self._links["Sources"][k] == name: del self._links["Sources"][k]
            self.save_types()
            self.save_links()

    def get_links(self) -> dict:
        return self._links

    def save_links(self):
        atomic_json_write(self.paths.links_path, self._links)

    def set_link(self, target_type: str, target_id: str, notetype_name: str):
        """target_type: 'Spaces' or 'Sources'. target_id: path string."""
        if notetype_name:
            self._links[target_type][target_id] = notetype_name
        else:
            if target_id in self._links[target_type]:
                del self._links[target_type][target_id]
        self.save_links()

    def get_active_notetype(self, space: str, cat: str, src: str) -> str:
        """Source overrides Space."""
        src_id = f"{space}/{cat}/{src}"
        if src_id in self._links["Sources"]:
            return self._links["Sources"][src_id]
        if space in self._links["Spaces"]:
            return self._links["Spaces"][space]
        return ""

    def rename_type(self, old_name: str, new_name: str):
        if old_name not in self._types: raise ValueError("Not found")
        new_name = new_name.strip().replace(" ", "_")
        if not new_name: raise ValueError("Name required")
        self._types[new_name] = self._types.pop(old_name)
        for k in list(self._links["Spaces"].keys()):
            if self._links["Spaces"][k] == old_name: self._links["Spaces"][k] = new_name
        for k in list(self._links["Sources"].keys()):
            if self._links["Sources"][k] == old_name: self._links["Sources"][k] = new_name
        self.save_types()
        self.save_links()

    def update_fields(self, name: str, fields: list):
        if name in self._types:
            self._types[name] = fields
            self.save_types()