import csv, json, os, urllib.parse, urllib.request
from datetime import datetime

START = open("run2_start.txt").read().strip()
END = datetime.now().astimezone().isoformat(timespec="seconds")
STEP = 5
QUERIES = {
    "requested_rps": "lab_requested_rps",
    "app_cpu": 'rate(lab_cpu_seconds_total{name="app"}[30s])',
    "app_memory": 'lab_memory_bytes{name="app"}',
    "upf_rx_bps": 'rate(lab_rx_bytes_total{name="upf"}[30s]) * 8',
    "upf_tx_bps": 'rate(lab_tx_bytes_total{name="upf"}[30s]) * 8',
}

start = datetime.fromisoformat(START).timestamp()
end = datetime.fromisoformat(END).timestamp()
data = {}
for column, query in QUERIES.items():
    params = urllib.parse.urlencode({"query": query, "start": start, "end": end, "step": STEP})
    with urllib.request.urlopen("http://metrics:9090/api/v1/query_range?" + params) as r:
        result = json.load(r)["data"]["result"]
    data[column] = {int(t): float(v) for series in result for t, v in series["values"]}
    print(column, len(data[column]), "points")

times = sorted(set.intersection(*(set(d) for d in data.values())))
if not times:
    raise SystemExit("No data found")

os.makedirs("data/run2", exist_ok=True)
with open("data/run2/data.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["timestamp", *QUERIES])
    for t in times:
        w.writerow([t, *(data[c][t] for c in QUERIES)])

with open("data/run2/meta.json", "w") as f:
    json.dump({"scenario": "baseline", "ues": 1, "cpu_limit": 1, "pbkdf2_iterations": 60000,
               "step_seconds": STEP, "start": START, "end": END, "queries": QUERIES}, f, indent=2)

gaps = sum(1 for a, b in zip(times, times[1:]) if b - a > STEP)
print(len(times), "rows,", round((times[-1] - times[0]) / 3600, 2), "hours,", gaps, "gaps")
print("max app CPU:", round(max(data["app_cpu"][t] for t in times), 2), "cores")
