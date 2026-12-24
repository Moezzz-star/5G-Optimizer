"""usage: python3 scripts/grafana_compare.py SEED  ->  docs/grafana_compare.json"""
import json, os, re, sys

seed = sys.argv[1] if len(sys.argv) > 1 else "42"
NAMES = {"reactive": "HPA (no model)", "fixed2": "2 fixed copies",
         "current": "Fast scaler (no model)", "forecast": "Fast scaler + model"}
T0 = 1767225600000   # every run is shown from the same start: 2026-01-01 00:00 UTC
DS = {"type": "grafana-testdata-datasource", "uid": "${DS_TEST}"}

failed, p95, copies = {}, {}, {}
for mode, name in NAMES.items():
    d = f"data/experiments/{mode}_seed{seed}/"
    if not os.path.exists(d + "loadgen.log"):
        continue
    log = [tuple(map(int, m)) for m in re.findall(
        r"t=(\d+) rate=\d+/s p95=(\d+)ms ok=\d+ errors=(\d+)", open(d + "loadgen.log").read())]
    start, total = log[0][0], 0
    failed[name], p95[name] = [], []
    for t, slow, errors in log:
        total += errors
        ms = T0 + (t - start) * 1000
        failed[name].append((ms, total))
        p95[name].append((ms, slow))
    rows = [l.split(",") for l in open(d + "cluster.csv").read().split()[1:]]
    copies[name] = [(T0 + (int(r[0]) - start) * 1000, int(r[1])) for r in rows if r[1] and int(r[0]) >= start]
assert failed, f"no experiment found for seed {seed}"

def panel(i, title, series, calc, custom=None, unit="short"):
    targets = [{"refId": "ABCD"[n], "datasource": DS, "scenarioId": "csv_content",
                "csvContent": f"time,{name}\n" + "\n".join(f"{t},{v}" for t, v in points)}
               for n, (name, points) in enumerate(series.items())]
    return {"id": i, "type": "timeseries", "title": title, "datasource": DS, "targets": targets,
            "gridPos": {"x": 0, "y": (i - 1) * 9, "w": 24, "h": 9},
            "fieldConfig": {"defaults": {"unit": unit, "custom": custom or {}}, "overrides": []},
            "options": {"legend": {"displayMode": "table", "placement": "right", "calcs": [calc]},
                        "tooltip": {"mode": "multi"}}}

dashboard = {
    "__inputs": [{"name": "DS_TEST", "label": "TestData", "type": "datasource",
                  "pluginId": "grafana-testdata-datasource"}],
    "title": f"With and without the model (seed {seed})", "timezone": "utc", "schemaVersion": 39,
    "time": {"from": "2026-01-01T00:00:00Z", "to": "2026-01-01T01:00:00Z"},
    "panels": [
        panel(1, "Failed requests (running total)", failed, "lastNotNull"),
        panel(2, "p95 response time", p95, "max", {"scaleDistribution": {"type": "log", "log": 10}}, "ms"),
        panel(3, "Copies of the app (mean in legend)", copies, "mean", {"lineInterpolation": "stepAfter"}),
    ],
}
os.makedirs("docs", exist_ok=True)
json.dump(dashboard, open("docs/grafana_compare.json", "w"))
print("saved docs/grafana_compare.json:", ", ".join(failed))
