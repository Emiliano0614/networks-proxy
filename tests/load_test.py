import sys
import urllib.request
from collections import Counter

URL = "http://localhost:8080/"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 300

counts = Counter()
for _ in range(N):
    try:
        with urllib.request.urlopen(URL, timeout=5) as r:
            body = r.read().decode().strip()
            counts[body] += 1
    except Exception as e:
        counts[f"ERROR: {e}"] += 1

print(f"Sent {N} requests to {URL}")
for answer, n in sorted(counts.items()):
    print(f"  {answer}: {n} ({n / N:.0%})")
