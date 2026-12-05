import sys
sys.path.insert(0, "proxy")
import balancer as b

b.STRATEGY = "least_connections"

print("3 picks with nothing finishing (expect 8001, 8002, 8003):")
picks = [b.pick_backend() for _ in range(3)]
print([p for _, p in picks])

print("Finish the 8001 request, then pick (expect 8001):")
b.mark_done(("127.0.0.1", 8001))
print(b.pick_backend()[1])

print("Mark 8002 down, 2 more picks (expect no 8002):")
b.set_status(("127.0.0.1", 8002), False)
print([b.pick_backend()[1] for _ in range(2)])
