"""usage: python3 scripts/video_dashboard.py  ->  docs/video_compare.json + a summary table"""
import csv
import json
import os

MODES = {"reactive": "HPA", "current": "Scaler, no model", "forecast": "Scaler + model"}
T0 = 1767225600000   # every run is drawn from the same start: 2026-01-01 00:00 UTC
DS = {"type": "grafana-testdata-datasource", "uid": "${DS_TEST}"}
# column, title, legend value, unit
ROWS = [("copies", "Copies of the app", "mean", "short"),
        ("cpu_m", "CPU used by the app (millicores)", "mean", "short"),
        ("memory_mi", "Memory used by the app", "mean", "mbytes"),
        ("failed", "Failed requests (running total)", "lastNotNull", "short"),
        ("p95_ms", "p95 response time", "max", "ms")]

runs = {}
for sc in ["normal", "surge", "flash", "mixed", "flood", "failure"]:
    for mode in MODES:
        path = f"data/video/{sc}_{mode}.csv"
        if os.path.exists(path):
            rows = list(csv.DictReader(open(path)))
            if rows:
                runs.setdefault(sc, {})[MODES[mode]] = rows
assert runs, "no runs found in data/video"


def points(rows, column):
    start = int(rows[0]["timestamp"])
    return "\n".join(f"{T0 + (int(r['timestamp']) - start) * 1000},{float(r[column])}" for r in rows)


def panel(i, title, series, column, calc, unit, x, y, width):
    targets = [{"refId": "ABC"[n], "datasource": DS, "scenarioId": "csv_content",
                "csvContent": f"time,{name}\n" + points(rows, column)}
               for n, (name, rows) in enumerate(series.items())]
    custom = {"lineWidth": 2, "lineInterpolation": "stepAfter" if column == "copies" else "linear"}
    if column == "p95_ms":
        custom["scaleDistribution"] = {"type": "log", "log": 10}
    return {"id": i, "type": "timeseries", "title": title, "datasource": DS, "targets": targets,
            "gridPos": {"x": x, "y": y, "w": width, "h": 7},
            "fieldConfig": {"defaults": {"unit": unit, "custom": custom}, "overrides": []},
            "options": {"legend": {"displayMode": "list", "placement": "bottom", "calcs": [calc]},
                        "tooltip": {"mode": "multi"}}}


panels, width = [], 24 // len(runs)
for col, (sc, series) in enumerate(runs.items()):
    first = {"Requests per second": next(iter(series.values()))}
    panels.append(panel(len(panels) + 1, f"{sc}: load sent", first, "rps", "max", "reqps", col * width, 0, width))
    for row, (column, title, calc, unit) in enumerate(ROWS, 1):
        panels.append(panel(len(panels) + 1, f"{sc}: {title}", series, column, calc, unit,
                            col * width, row * 7, width))

dashboard = {
    "__inputs": [{"name": "DS_TEST", "label": "TestData", "type": "datasource",
                  "pluginId": "grafana-testdata-datasource"}],
    "title": "Before and after the model, by scenario", "timezone": "utc", "schemaVersion": 39,
    "time": {"from": "2026-01-01T00:00:00Z", "to": "2026-01-01T00:10:00Z"},
    "panels": panels,
}
os.makedirs("docs", exist_ok=True)
json.dump(dashboard, open("docs/video_compare.json", "w"))

print(f"{'scenario':9}{'setup':18}{'failed':>8}{'copies':>8}{'cpu m':>8}{'mem Mi':>8}{'worst p95':>11}")
for sc, series in runs.items():
    for name, rows in series.items():
        avg = lambda c: sum(float(r[c]) for r in rows) / len(rows)
        print(f"{sc:9}{name:18}{float(rows[-1]['failed']):>8.0f}{avg('copies'):>8.2f}{avg('cpu_m'):>8.0f}"
              f"{avg('memory_mi'):>8.0f}{max(float(r['p95_ms']) for r in rows):>9.0f}ms")
print("\nsaved docs/video_compare.json")
