import fcntl, http.client, math, random, socket, struct, sys, time
from concurrent.futures import ThreadPoolExecutor
from prometheus_client import Gauge, start_http_server
start_http_server(9300)
requested = Gauge("lab_requested_rps", "Requested rate")

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
src = socket.inet_ntoa(fcntl.ioctl(s.fileno(), 0x8915, struct.pack("256s", b"uesimtun0"))[20:24])
host = sys.argv[1]
random.seed(int(sys.argv[3]))
times, errors = [], []

def request():
    start = time.time()
    try:
        c = http.client.HTTPConnection(host, int(sys.argv[2]), timeout=5, source_address=(src, 0))
        c.request("GET", "/")
        c.getresponse().read()
        c.close()
        times.append(time.time() - start)
    except Exception as e:
        errors.append(str(e))

pool = ThreadPoolExecutor(50)
period, burst_end, burst, tick = 300, 0, 0, 0
while True:
    if tick % 300 == 0:
        period = random.randint(180, 480)
    if tick > burst_end:
        burst = 0
        if random.random() < 1 / 180:
            burst, burst_end = random.randint(20, 50), tick + random.randint(30, 120)
    rate = 30 + 20 * math.sin(2 * math.pi * tick / period) + burst + random.randint(-5, 5)
    rate = int(max(2, min(rate, 100)))
    requested.set(rate)
    for _ in range(rate):
        if pool._work_queue.qsize() < 100:
            pool.submit(request)
        else:
            errors.append("dropped")
        time.sleep(1 / rate)
    tick += 1
    if tick % 10 == 0:
        avg = 1000 * sum(times) / len(times) if times else 0
        print(f"t={time.time():.0f} rate={rate}/s p95={1000*sorted(times)[int(len(times)*0.95)] if times else 0:.0f}ms ok={len(times)} errors={len(errors)} avg={avg:.0f}ms", flush=True)
        times.clear()
        errors.clear()
