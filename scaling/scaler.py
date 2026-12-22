"""usage: python scaler.py current|forecast LOGFILE"""
import json, math, subprocess, sys, time
from collections import deque
import pandas as pd
from xgboost import XGBRegressor
from features import features

mode, log = sys.argv[1], sys.argv[2]
cost = json.load(open("model_info.json"))["cost"]
model = XGBRegressor()
model.load_model("model.json")

READ = ("import urllib.request as u;"
        "print(u.urlopen('http://localhost:9300').read().decode())")

def requested_rate():
    out = subprocess.run(["docker", "exec", "loadgen", "python", "-c", READ],
                         capture_output=True, text=True, timeout=4).stdout
    return float(next(l for l in out.splitlines() if l.startswith("lab_requested_rps ")).split()[1])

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
        if mode == "forecast" and len(history) == history.maxlen:
            row = features(pd.Series(list(history), dtype=float)).iloc[[-1]]
            predicted = rate + float(model.predict(row)[0])
        demand = max(rate, predicted) * cost                   # cores needed
        recent.append(min(4, max(1, math.ceil(demand / 0.6))))
        wanted = max(recent)
        if wanted != replicas:
            done = subprocess.run(["kubectl", "scale", "deployment", "app", f"--replicas={wanted}"])
            if done.returncode == 0:
                replicas = wanted
        f.write(f"{int(time.time())},{rate},{predicted:.1f},{replicas}\n")
        f.flush()
