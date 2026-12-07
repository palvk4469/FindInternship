from pytest import MonkeyPatch

from app.cache import TTLCache


def test_ttl_cache_expires_and_stays_bounded(monkeypatch: MonkeyPatch) -> None:
    now = [100.0]
    monkeypatch.setattr("app.cache.time.monotonic", lambda: now[0])
    cache: TTLCache[str] = TTLCache(ttl=30, max_items=2)
    cache.set("a", "1")
    assert cache.get("a") == "1"
    now[0] += 31
    assert cache.get("a") is None  # expired
    cache.set("a", "1")
    cache.set("b", "2")
    cache.set("c", "3")
    assert cache.get("a") is None and cache.get("c") == "3"  # oldest dropped
