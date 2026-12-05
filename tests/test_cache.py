import sys
import time
sys.path.insert(0, "proxy")
import cache

print("Empty cache (expect None):")
print(cache.get("a"))

print("After put (expect b'hello'):")
cache.put("a", b"hello")
print(cache.get("a"))

print("Short TTL, wait for expiry (expect None):")
cache.put("b", b"temp", ttl=1)
time.sleep(1.5)
print(cache.get("b"))

print("Stats (expect hits 1, misses 2, entries 1):")
print(cache.stats())
