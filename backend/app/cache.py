"""A tiny in-process cache for answers that are the same for every visitor."""

import time
from collections import OrderedDict
from collections.abc import Hashable


class TTLCache[V]:
    def __init__(self, ttl: float, max_items: int = 256) -> None:
        self.ttl = ttl
        self.max_items = max_items
        self._items: OrderedDict[Hashable, tuple[float, V]] = OrderedDict()

    def get(self, key: Hashable) -> V | None:
        hit = self._items.get(key)
        if hit is None:
            return None
        expires, value = hit
        if expires < time.monotonic():
            del self._items[key]
            return None
        return value

    def set(self, key: Hashable, value: V) -> None:
        self._items[key] = (time.monotonic() + self.ttl, value)
        self._items.move_to_end(key)
        while len(self._items) > self.max_items:
            self._items.popitem(last=False)

    def clear(self) -> None:
        self._items.clear()
