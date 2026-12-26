"""Local JSON save & load persistence manager (Schema v5 with 10-ring, 2P Co-op, Classes, Lv.10 Facilities, Chests & Mercs)."""

import json
import os
from typing import Any, Dict, Optional

from .settings import SAVE_FILE_PATH


class SaveManager:
    """Serializes 1P/2P player classes, stats, 8 Lv.10 facilities, chests, mercenaries, lumberjacks, and fog memory to JSON."""

    VERSION: int = 5

    def __init__(self, filepath: str = SAVE_FILE_PATH) -> None:
        self.filepath = filepath

    def exists(self) -> bool:
        return os.path.isfile(self.filepath)

    def save(self, game_state: Dict[str, Any]) -> bool:
        payload = {
            "version": self.VERSION,
            "state": game_state,
        }
        try:
            with open(self.filepath, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, ensure_ascii=False)
            return True
        except OSError:
            return False

    def load(self) -> Optional[Dict[str, Any]]:
        if not self.exists():
            return None
        try:
            with open(self.filepath, "r", encoding="utf-8") as fh:
                payload = json.load(fh)
            if not isinstance(payload, dict):
                return None
            state = payload.get("state")
            return state if isinstance(state, dict) else None
        except (OSError, json.JSONDecodeError):
            return None

    def clear(self) -> None:
        if self.exists():
            try:
                os.remove(self.filepath)
            except OSError:
                pass
