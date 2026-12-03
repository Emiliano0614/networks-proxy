import sys
import time
sys.path.insert(0, "proxy")
import balancer
import health

health.start(interval=2)
print("Watching for 30 seconds. Stop and start backend2 in another terminal.")
for i in range(30):
    picks = [balancer.pick_backend() for _ in range(3)]
    print(i, [p[1] if p else None for p in picks], flush=True)
    time.sleep(1)
