import sys
sys.path.insert(0, "proxy")
import balancer as b

print("Round-robin (expect 8001, 8002, 8003, 8001, 8002, 8003):")
print([p for _, p in (b.pick_backend() for _ in range(6))])

print("Backend 8002 down (expect only 8001 and 8003):")
b.set_status(("127.0.0.1", 8002), False)
print([p for _, p in (b.pick_backend() for _ in range(4))])

print("All down (expect None):")
for x in b.get_backends():
    b.set_status(x, False)
print(b.pick_backend())
