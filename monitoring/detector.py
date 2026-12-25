"""Watches the load metrics and flags anomalies with the thresholds learned offline."""
import json, math, time, urllib.request
from prometheus_client import Gauge, start_http_server

SOURCE = "http://nr_ue:9300/metrics"
limits = json.load(open("/limits.json"))
flag = Gauge("lab_anomaly", "1 while an anomaly is detected", ["reason"])

def check(metrics, last_failed):
    top = max((v for k, v in metrics.items() if k.startswith("lab_ue_rps")), default=0)
    failed = metrics.get('lab_requests_total{result="failed"}', 0)
    new = max(0, failed - last_failed) if last_failed is not None else 0
    return {"flood": top > limits["max_ue_rps"],
            "latency": math.log1p(metrics.get("lab_p95_ms", 0)) > limits["log_p95"],
            "failures": math.log1p(new) > limits["log_failed"]}, failed

def read():
    text = urllib.request.urlopen(SOURCE, timeout=3).read().decode()
    return {k: float(v) for k, v in (l.rsplit(" ", 1) for l in text.splitlines() if l.startswith("lab_"))}

if __name__ == "__main__":
    start_http_server(9400)
    last = None
    while True:
        try:
            found, last = check(read(), last)
        except Exception:                  # no load generator running
            found, last = dict.fromkeys(("flood", "latency", "failures"), False), None
        for reason, on in found.items():
            flag.labels(reason).set(on)
        if any(found.values()):
            print(time.strftime("%H:%M:%S"), "anomaly:", [r for r, on in found.items() if on], flush=True)
        time.sleep(5)
