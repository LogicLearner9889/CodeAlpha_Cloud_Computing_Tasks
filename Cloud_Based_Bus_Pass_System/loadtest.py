"""Usage: python loadtest.py http://127.0.0.1:5000"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen


def hit(_):
    start = time.time()
    try:
        with urlopen(sys.argv[1].rstrip("/") + "/api/trips", timeout=10) as reply:
            return reply.status == 200, time.time() - start
    except OSError:
        return False, time.time() - start


with ThreadPoolExecutor(50) as pool:
    results = list(pool.map(hit, range(1000)))
times = sorted(t for _, t in results)
print(f"Failed: {sum(not ok for ok, _ in results)} of {len(results)}")
print(f"95 percent answered within {times[949]:.2f} seconds")
