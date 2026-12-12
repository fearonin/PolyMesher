from .storage import PathManager, atomic_json_read, atomic_json_write

class NoteTypeManager:
    def __init__(self, paths: PathManager):
        self.paths = paths
        self._types = atomic_json_read(self.paths.notetypes_path, {})
        # Added Categories to the default structure
        self._links = atomic_json_read(self.paths.links_path, {"Spaces": {}, "Categories": {}, "Sources": {}})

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

    def rename_type(self, old_name: str, new_name: str):
        if old_name not in self._types: raise ValueError("Not found")
        new_name = new_name.strip().replace(" ", "_")
        if not new_name: raise ValueError("Name required")
        self._types[new_name] = self._types.pop(old_name)
        for group in ["Spaces", "Categories", "Sources"]:
            if group in self._links:
                for k in list(self._links[group].keys()):
                    if self._links[group][k] == old_name: 
                        self._links[group][k] = new_name
        self.save_types()
        self.save_links()

    def update_fields(self, name: str, fields: list):
        if name in self._types:
            self._types[name] = fields
            self.save_types()

    def delete_type(self, name: str):
        if name in self._types:
            del self._types[name]
            for group in ["Spaces", "Categories", "Sources"]:
                if group in self._links:
                    for k in list(self._links[group].keys()):
                        if self._links[group][k] == name: 
                            del self._links[group][k]
            self.save_types()
            self.save_links()

    def get_links(self) -> dict:
        return self._links

    def save_links(self):
        atomic_json_write(self.paths.links_path, self._links)

    def set_link(self, target_type: str, target_id: str, notetype_name: str):
        if target_type not in self._links:
            self._links[target_type] = {}
            
        if notetype_name:
            self._links[target_type][target_id] = notetype_name
        else:
            if target_id in self._links[target_type]:
                del self._links[target_type][target_id]
        self.save_links()

    def get_active_notetype(self, space: str, cat: str, src: str) -> str:
        """Priority: Source overrides Category, Category overrides Space."""
        src_id = f"{space}/{cat}/{src}"
        cat_id = f"{space}/{cat}"
        
        if src_id in self._links.get("Sources", {}):
            return self._links["Sources"][src_id]
        if cat_id in self._links.get("Categories", {}):
            return self._links["Categories"][cat_id]
        if space in self._links.get("Spaces", {}):
            return self._links["Spaces"][space]
        return ""