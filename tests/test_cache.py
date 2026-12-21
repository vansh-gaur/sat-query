"""Tests for the TTL cache — no network needed."""
import time

from backend.cache import TTLCache


def test_cached_value_is_a_copy_not_the_stored_dict():
    """Mutating a returned value must not corrupt the stored entry.

    Regression: the API used to set cached["cached"] = True on the
    dict returned by cache.get(), which mutated the stored entry.
    """
    cache = TTLCache(ttl_seconds=60)
    cache.set("k", {"cached": False, "count": 1})
    got = cache.get("k")
    got["cached"] = True
    assert cache.get("k") == {"cached": False, "count": 1}


def test_expired_entry_is_gone():
    cache = TTLCache(ttl_seconds=0.05)
    cache.set("k", "v")
    assert cache.get("k") == "v"
    time.sleep(0.1)
    assert cache.get("k") is None


def test_max_entries_evicts_oldest():
    cache = TTLCache(ttl_seconds=60, max_entries=2)
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("c", 3)
    assert cache.get("a") is None
    assert cache.get("b") == 2
    assert cache.get("c") == 3


def test_key_is_stable_regardless_of_dict_order():
    assert TTLCache.key({"b": 1, "a": 2}) == TTLCache.key({"a": 2, "b": 1})
