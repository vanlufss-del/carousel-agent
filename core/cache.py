from __future__ import annotations

import hashlib
import json
from collections import OrderedDict
from typing import Any


def hash_key(*parts: Any) -> str:
    h = hashlib.sha256()
    for p in parts:
        if isinstance(p, (dict, list)):
            h.update(json.dumps(p, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        else:
            h.update(str(p).encode("utf-8"))
        h.update(b"\x00")
    return h.hexdigest()


class LRUCache:
    def __init__(self, max_items: int = 64) -> None:
        self._store: OrderedDict[str, Any] = OrderedDict()
        self._max = max_items

    def get(self, key: str) -> Any | None:
        if key not in self._store:
            return None
        self._store.move_to_end(key)
        return self._store[key]

    def set(self, key: str, value: Any) -> None:
        self._store[key] = value
        self._store.move_to_end(key)
        while len(self._store) > self._max:
            self._store.popitem(last=False)
