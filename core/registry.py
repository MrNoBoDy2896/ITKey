"""Эмуляция редактора реестра. Данные — из data/tests/registry.json."""
import json
import os

REGISTRY_PATH = os.path.join("data", "tests", "registry.json")


class Registry:
    def __init__(self):
        self.data = {}
        self.load()

    def load(self):
        if os.path.exists(REGISTRY_PATH):
            with open(REGISTRY_PATH, "r", encoding="utf-8") as f:
                self.data = json.load(f)
        else:
            self.data = {"HKEY_LOCAL_MACHINE": {}}

    def save(self):
        with open(REGISTRY_PATH, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def walk(self):
        """Плоский список (path, value) для отображения в редакторе."""
        out = []

        def rec(node, path):
            for k, v in node.items():
                full = f"{path}\\{k}"
                if isinstance(v, dict):
                    rec(v, full)
                else:
                    out.append((full, v))

        rec(self.data, "")
        return out

    def get(self, path: str):
        node = self.data
        for part in [p for p in path.split("\\") if p]:
            if not isinstance(node, dict) or part not in node:
                return None
            node = node[part]
        return node

    def set_value(self, path: str, value: str) -> bool:
        parts = [p for p in path.split("\\") if p]
        if not parts:
            return False
        node = self.data
        for part in parts[:-1]:
            node = node.setdefault(part, {})
            if not isinstance(node, dict):
                return False
        node[parts[-1]] = value
        self.save()
        return True

    def delete_value(self, path: str) -> bool:
        parts = [p for p in path.split("\\") if p]
        if not parts:
            return False
        node = self.data
        for part in parts[:-1]:
            if not isinstance(node, dict) or part not in node:
                return False
            node = node[part]
        if not isinstance(node, dict) or parts[-1] not in node:
            return False
        del node[parts[-1]]
        self.save()
        return True