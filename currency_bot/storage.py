"""
Lightweight JSON file storage for user preferences and bot state.
No database dependency needed for a small personal bot.
"""

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)


class Storage:
    def __init__(self, path: str = "data.json"):
        self.path = path
        self._data: dict = {"users": {}, "meta": {}}
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    self._data = json.load(f)
            except Exception as e:
                logger.warning(f"Could not load storage: {e}")

    def _save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Could not save storage: {e}")

    def register_user(self, chat_id: int):
        key = str(chat_id)
        if key not in self._data["users"]:
            self._data["users"][key] = {}
            self._save()
            logger.info(f"Registered new user: {chat_id}")

    def get_user_prefs(self, chat_id: int) -> dict:
        return self._data["users"].get(str(chat_id), {})

    def set_threshold(self, chat_id: int, key: str, value: float):
        k = str(chat_id)
        if k not in self._data["users"]:
            self._data["users"][k] = {}
        self._data["users"][k][key] = value
        self._save()

    def get_all_users(self) -> list[int]:
        return [int(k) for k in self._data["users"].keys()]

    def get_user_count(self) -> int:
        return len(self._data["users"])

    def save_last_check(self, timestamp: str):
        self._data["meta"]["last_check"] = timestamp
        self._save()

    def get_last_check(self) -> str | None:
        return self._data["meta"].get("last_check")
