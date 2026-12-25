"""usage: python scenario.py HOST PORT normal|surge|flash|flood   (10 minutes)"""
import fcntl, http.client, random, socket, struct, sys, time
from concurrent.futures import ThreadPoolExecutor
from prometheus_client import Counter, Gauge, start_http_server

host, port, name = sys.argv[1], int(sys.argv[2]), sys.argv[3]
MINUTES, UES = 10, 10

def plan(t):
    """requests per second of each UE at second t, and 1 if this is an anomaly"""
    rates, anomaly = [0] * UES, 0
    if name == "normal":
        rates[:4] = [8] * 4
    elif name == "mixed":              # healthy, varied: changes every minute
        pick = random.Random(int(t // 60) + 100)
        n = pick.randint(1, 10)
        rates[:n] = [pick.randint(3, 11) for _ in range(n)]
    elif name == "surge":              # one UE joins every 45 s
        n = min(UES, 1 + int(t // 45))
        rates[:n] = [10] * n
    elif name == "flash":              # everyone arrives at once, twice
        burst = 120 <= t < 240 or 420 <= t < 540
        n, r = (10, 11) if burst else (2, 10)
        rates[:n] = [r] * n
    elif name == "flood":              # one UE misbehaves
        rates[:5] = [7] * 5
        if 240 <= t < 420:
            rates[0], anomaly = 80, 1
    else:
        sys.exit("unknown scenario")
    return rates, anomaly

def address(i):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    req = struct.pack("256s", f"uesimtun{i}".encode())
    return socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, req)[20:24])

sources = [address(i) for i in range(UES)]
start_http_server(9300)
requested = Gauge("lab_requested_rps", "Requested rate")
active = Gauge("lab_active_ues", "UEs sending traffic")
per_ue = Gauge("lab_ue_rps", "Requested rate per UE", ["ue"])
p95 = Gauge("lab_p95_ms", "p95 response time over 5 s")
label = Gauge("lab_anomaly_label", "1 while an anomaly is injected")
total = Counter("lab_requests", "Requests", ["result"])
good, bad = total.labels("ok"), total.labels("failed")
times, errors = [], []

def request(source):
    begin = time.time()
    try:
        c = http.client.HTTPConnection(host, port, timeout=5, source_address=(source, 0))
        c.request("GET", "/")
        c.getresponse().read()
        c.close()
        times.append(time.time() - begin)
        good.inc()
    except Exception as e:
        errors.append(str(e))
        bad.inc()

def quantile(values):
    return 1000 * sorted(values)[int(len(values) * 0.95)] if values else 0

pool = ThreadPoolExecutor(100)
random.seed(1)
start, done = time.time(), 0
for second in range(MINUTES * 60):
    rates, anomaly = plan(second)
    rates = [max(1, r + random.randint(-1, 1)) if r else 0 for r in rates]
    requested.set(sum(rates))
    active.set(sum(r > 0 for r in rates))
    label.set(anomaly)
    for i, r in enumerate(rates):
        per_ue.labels(str(i)).set(r)
    order = [sources[i] for i, r in enumerate(rates) for _ in range(r)]
    random.shuffle(order)
    for k, source in enumerate(order):
        time.sleep(max(0, start + second + k / len(order) - time.time()))
        if pool._work_queue.qsize() < 200:
            pool.submit(request, source)
        else:
            errors.append("dropped")
            bad.inc()
    time.sleep(max(0, start + second + 1 - time.time()))
    if second % 5 == 4:
        p95.set(quantile(times[done:]))
        done = len(times)
    if second % 10 == 9:
        avg = 1000 * sum(times) / len(times) if times else 0
        print(f"t={time.time():.0f} rate={sum(rates)}/s p95={quantile(times):.0f}ms "
              f"ok={len(times)} errors={len(errors)} avg={avg:.0f}ms", flush=True)
        times.clear()
        errors.clear()
        done = 0
print("scenario finished", flush=True)
