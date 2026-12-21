"""Tiny TTL cache — no database, no extra dependency.

Satellite catalogue searches are read-only and repeatable, so caching
a query for a few minutes is safe and keeps a live demo fast (and
keeps us polite to the free providers). Keys are the canonical JSON of
the query; values expire after ``ttl_seconds``. Thread-safe enough for
a single-process demo server (one lock, dict).

Values are deep-copied on store and on retrieval: a caller that
mutates a returned value (e.g. stamping ``cached=True`` on it) must
never corrupt the stored entry.
"""
from __future__ import annotations

import copy
import hashlib
import json
import threading
import time
from typing import Any, Optional


class TTLCache:
    def __init__(self, ttl_seconds: int = 300, max_entries: int = 256):
        self.ttl = ttl_seconds
        self.max_entries = max_entries
        self._store: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    @staticmethod
    def key(payload: dict) -> str:
        canonical = json.dumps(payload, sort_keys=True, default=str)
        return hashlib.sha256(canonical.encode()).hexdigest()

    def get(self, key: str) -> Optional[Any]:
        with self._lock:
            entry = self._store.get(key)
            if not entry:
                return None
            expires_at, value = entry
            if time.time() > expires_at:
                del self._store[key]
                return None
            return copy.deepcopy(value)

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            if len(self._store) >= self.max_entries:
                # Evict the oldest entry.
                oldest = min(self._store, key=lambda k: self._store[k][0])
                del self._store[oldest]
            self._store[key] = (time.time() + self.ttl, copy.deepcopy(value))

    def clear(self) -> None:
        with self._lock:
            self._store.clear()
