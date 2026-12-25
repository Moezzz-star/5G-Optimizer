"""usage: python scaler.py current|forecast LOGFILE"""
import json, math, subprocess, sys, time, urllib.request
from collections import deque

mode, log = sys.argv[1], sys.argv[2]
cost = json.load(open("model_info.json"))["cost"]

READ = ("import urllib.request as u;"
        "print(u.urlopen('http://localhost:9300').read().decode())")

def requested_rate():
    out = subprocess.run(["docker", "exec", "loadgen", "python", "-c", READ],
                         capture_output=True, text=True, timeout=4).stdout
    return float(next(l for l in out.splitlines() if l.startswith("lab_requested_rps ")).split()[1])

def forecast(rates):
    req = urllib.request.Request("http://localhost:8001/predict", json.dumps({"rates": rates}).encode(),
                                 {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=2) as r:
        return json.load(r)["predicted_rps"]

history = deque(maxlen=25)
recent = deque(maxlen=60)          # last 5 minutes: wait that long before removing copies
replicas = 1
with open(log, "w") as f:
    f.write("timestamp,rate,predicted,replicas\n")
    while True:
        time.sleep(5 - time.time() % 5)
        try:
            rate = requested_rate()
        except Exception as e:
            print("no rate yet:", type(e).__name__, flush=True)
            continue
        history.append(rate)
        predicted = rate
        if mode == "forecast":          # until 2 minutes exist, assume traffic was steady before
            try:
                h = list(history)
                predicted = forecast([h[0]] * (history.maxlen - len(h)) + h)
            except Exception as e:      # API down: fall back to the current rate
                print("forecast failed:", type(e).__name__, flush=True)
        demand = max(rate, predicted) * cost                   # cores needed
        recent.append(min(4, max(1, math.ceil(demand / 0.6))))
        wanted = max(recent)
        if wanted != replicas:
            done = subprocess.run(["kubectl", "scale", "deployment", "app", f"--replicas={wanted}"])
            if done.returncode == 0:
                replicas = wanted
        f.write(f"{int(time.time())},{rate},{predicted:.1f},{replicas}\n")
        f.flush()
