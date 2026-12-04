"""Состояние прогресса: какие уровни пройдены, флаги практик."""
import json
import os

PROGRESS_PATH = os.path.join("data", "progress.json")


class Progress:
    def __init__(self):
        self.state = {
            "level1_test_passed": False,
            "level1_authenticated": False,
            "level2_test_passed": False,
            "level3_test_passed": False,
            "level4_test_passed": False,
            "level1_done": False,
            "level2_done": False,
            "level3_done": False,
            "level4_done": False,
            "level1_password_found": False,
            "backup_paths_known": False,   # после расшифровки БД на ур.4
            "backup_deleted": False,
            "backup_checksum_updated": False,
        }
        self.load()

    def reset(self):
        for key in list(self.state):
            self.state[key] = False
        if os.path.exists(PROGRESS_PATH):
            os.remove(PROGRESS_PATH)

    def load(self):
        if os.path.exists(PROGRESS_PATH):
            try:
                with open(PROGRESS_PATH, "r", encoding="utf-8") as f:
                    self.state.update(json.load(f))
            except Exception:
                pass
        if self.state["level1_done"] and not (
            self.state["level1_password_found"] and self.state["level1_authenticated"]
        ):
            self.state["level1_done"] = False

    def save(self):
        os.makedirs(os.path.dirname(PROGRESS_PATH), exist_ok=True)
        with open(PROGRESS_PATH, "w", encoding="utf-8") as f:
            json.dump(self.state, f, ensure_ascii=False, indent=2)

    def get(self, key: str) -> bool:
        return bool(self.state.get(key, False))

    def set(self, key: str, value: bool = True):
        self.state[key] = value
        self.save()

    # ---- удобные хелперы ----
    def test_passed(self, level: int) -> bool:
        return self.get(f"level{level}_test_passed")

    def level_done(self, level: int) -> bool:
        return self.get(f"level{level}_done")

    def mark_test_passed(self, level: int):
        self.set(f"level{level}_test_passed", True)

    def mark_level_done(self, level: int):
        self.set(f"level{level}_done", True)

    def unlocked(self, level: int) -> bool:
        if level == 1:
            return True
        if level == 2:
            return self.level_done(1)
        if level in (3, 4):
            return self.level_done(2)
        return False

    def all_done(self) -> bool:
        return all(self.level_done(l) for l in (1, 2, 3, 4))