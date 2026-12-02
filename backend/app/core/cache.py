import time
from typing import Any, Optional, Dict, Tuple

class SimpleMemoryCache:
    def __init__(self):
        # key -> (data, expiration_timestamp, store_id)
        self._cache: Dict[str, Tuple[Any, float, Optional[int]]] = {}

    def get(self, key: str) -> Optional[Any]:
        entry = self._cache.get(key)
        if not entry:
            return None
        data, expires_at, _ = entry
        if time.time() > expires_at:
            self._cache.pop(key, None)
            return None
        return data

    def set(self, key: str, value: Any, ttl: float = 30.0, store_id: Optional[int] = None) -> None:
        self._cache[key] = (value, time.time() + ttl, store_id)

    def delete(self, key: str) -> None:
        self._cache.pop(key, None)

    def invalidate_store(self, store_id: int) -> None:
        keys_to_delete = [k for k, v in self._cache.items() if v[2] == store_id]
        for k in keys_to_delete:
            self._cache.pop(k, None)

    def invalidate_prefix(self, prefix: str) -> None:
        keys_to_delete = [k for k in self._cache if k.startswith(prefix)]
        for k in keys_to_delete:
            self._cache.pop(k, None)

    def clear(self) -> None:
        self._cache.clear()

backend_cache = SimpleMemoryCache()
