"""usage: python3 scripts/story_dashboard.py  ->  docs/story.json and docs/live.json"""
import csv
import json
import os

TAKEAWAY = "Result: in short test runs, the predictive scaler had zero failed requests, with about the same replicas as the request-rate scaler."   # one sentence, written after reading the results

MODES = {"reactive": "Kubernetes HPA (CPU)", "current": "Request-rate scaler", "forecast": "Predictive scaler (ML)"}
COLORS = {"Kubernetes HPA (CPU)": "orange", "Request-rate scaler": "blue", "Predictive scaler (ML)": "green"}
SCENARIOS = {"surge": "**Gradual surge:** a new user equipment (UE) joins every 45 seconds, up to 10.",
             "flash": "**Flash crowd:** traffic jumps from 2 to 10 UEs at once, twice."}
T0 = 1767225600000
TEST = {"type": "grafana-testdata-datasource", "uid": "${DS_TEST}"}
PROM = {"type": "prometheus", "uid": "${DS_PROM}"}
ROWS = [("copies", "Application replicas", "mean", "short"),
        ("cpu_m", "Application CPU (millicores)", "mean", "short"),
        ("memory_mi", "Application memory", "mean", "mbytes"),
        ("failed", "Failed requests (cumulative)", "lastNotNull", "short"),
        ("p95_ms", "Response time, p95", "max", "ms")]

runs = {}
for sc in SCENARIOS:
    for mode, name in MODES.items():
        path = f"data/video/{sc}_{mode}.csv"
        if os.path.exists(path):
            rows = list(csv.DictReader(open(path)))
            if rows:
                runs.setdefault(sc, {})[name] = rows
assert runs, "no runs found in data/video"

panels = []


def add(panel, x, y, w, h):
    panel.update(id=len(panels) + 1, gridPos={"x": x, "y": y, "w": w, "h": h})
    panels.append(panel)


def text(content, x, y, w, h):
    add({"type": "text", "title": "", "transparent": True,
         "options": {"mode": "markdown", "content": content}}, x, y, w, h)


def graph(title, datasource, targets, unit, custom=None, calcs=(), overrides=None):
    return {"type": "timeseries", "title": title, "datasource": datasource, "targets": targets,
            "fieldConfig": {"defaults": {"unit": unit, "custom": {"lineWidth": 2, **(custom or {})}},
                            "overrides": overrides or []},
            "options": {"legend": {"displayMode": "list", "placement": "bottom", "calcs": list(calcs)},
                        "tooltip": {"mode": "multi"}}}


def replay(title, series, column, unit, calc):
    targets = []
    for n, (name, rows) in enumerate(series.items()):
        start = int(rows[0]["timestamp"])
        body = "\n".join(f"{T0 + (int(r['timestamp']) - start) * 1000},{float(r[column])}" for r in rows)
        targets.append({"refId": "ABC"[n], "datasource": TEST, "scenarioId": "csv_content",
                        "csvContent": f"time,{name}\n{body}"})
    custom = {"lineInterpolation": "stepAfter" if column == "copies" else "linear"}
    if column == "p95_ms":
        custom["scaleDistribution"] = {"type": "log", "log": 10}
    colors = [{"matcher": {"id": "byName", "options": name},
               "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]}
              for name, c in COLORS.items()]
    return graph(title, TEST, targets, unit, custom, [calc], colors)


text("# Cloud-native 5G lab: monitoring, forecasting and autoscaling\n"
     "**Open5GS** 5G core and **UERANSIM** radio with 10 simulated UEs, an application on **Kubernetes**, "
     "monitoring with **Prometheus and Grafana**, models tracked in **MLflow** and served by **FastAPI**."
     + (f"\n\n### {TAKEAWAY}" if TAKEAWAY else ""), 0, 0, 24, 5)
text("### Three scaling approaches, same load\n"
     "| Approach | Decides from | Character |\n|---|---|---|\n"
     "| **Kubernetes HPA** | CPU usage | Standard baseline, reacts after CPU rises |\n"
     "| **Request-rate scaler** | Current requests per second | Reacts as soon as traffic changes |\n"
     "| **Predictive scaler** | Current rate and an XGBoost forecast 30 s ahead | Tries to act before the load arrives |\n",
     0, 5, 24, 6)

table = "### Results\n| Scenario | Approach | Failed requests | Mean replicas | Mean CPU (m) | Mean memory (Mi) | Worst p95 (ms) |\n|---|---|--:|--:|--:|--:|--:|\n"
for sc, series in runs.items():
    for name, rows in series.items():
        mean = lambda c: sum(float(r[c]) for r in rows) / len(rows)
        table += (f"| {sc} | {name} | {float(rows[-1]['failed']):.0f} | {mean('copies'):.2f} | {mean('cpu_m'):.0f} "
                  f"| {mean('memory_mi'):.0f} | {max(float(r['p95_ms']) for r in rows):.0f} |\n")
text(table + "\n*One 10-minute run per row. Charts below replay the recorded measurements.*", 0, 11, 24, 10)

width = 24 // len(runs)
for col, (sc, series) in enumerate(runs.items()):
    x = col * width
    text("### " + SCENARIOS[sc], x, 21, width, 3)
    add(replay("Offered load (requests/s)", {"Load": next(iter(series.values()))}, "rps", "reqps", "max"),
        x, 24, width, 6)
    for i, (column, title, calc, unit) in enumerate(ROWS):
        add(replay(title, series, column, unit, calc), x, 30 + i * 7, width, 7)

text("### Anomaly detection: three methods compared\n"
     "| Method | Precision | Recall | F1 | False alarms |\n|---|--:|--:|--:|--:|\n"
     "| **Thresholds learned from healthy traffic** (deployed) | 0.78 | 0.96 | **0.86** | 6.8% |\n"
     "| Local Outlier Factor | 0.69 | 0.96 | 0.80 | 11.0% |\n"
     "| Isolation Forest | 0.35 | 0.79 | 0.49 | 36.6% |\n\n"
     "*Small test: 3 injected incidents (traffic flood and service outage).*", 0, 65, 12, 9)
text("### Limits\n"
     "- A single-machine lab with simulated radio and UEs.\n"
     "- One run per scenario and approach, so differences can be chance.\n"
     "- On the multi-UE scenarios, the forecast was **not** more accurate than assuming traffic stays the same.\n"
     "- Not tested: a fixed safety margin, which might give a similar gain.\n- Next: more recordings per scenario, then retrain.", 12, 65, 12, 9)


def board(uid, title, inputs, panels, time, refresh=""):
    return {"__inputs": inputs, "uid": uid, "title": title, "timezone": "utc", "schemaVersion": 39,
            "time": time, "refresh": refresh, "panels": panels}


os.makedirs("docs", exist_ok=True)
test_input = {"name": "DS_TEST", "label": "TestData", "type": "datasource", "pluginId": "grafana-testdata-datasource"}
json.dump(board("lab-story", "5G lab: approaches and results", [test_input], panels,
                {"from": "2026-01-01T00:00:00Z", "to": "2026-01-01T00:10:00Z"}), open("docs/story.json", "w"))

story, panels = panels, []


def live(title, expr, legend, unit, x, y, w, h):
    add(graph(title, PROM, [{"refId": "A", "datasource": PROM, "expr": expr, "legendFormat": legend}], unit),
        x, y, w, h)


text("## Live view of the lab\nEach line is a running container: 5G core functions, radio and UE simulators, "
     "and the Kubernetes node that hosts the application. **Test shown:** one UE floods the application for 3 minutes.", 0, 0, 24, 3)
live("CPU per container (cores)", "rate(lab_cpu_seconds_total[1m])", "{{name}}{{container}}", "short", 0, 3, 12, 10)
live("Memory per container", "lab_memory_bytes", "{{name}}{{container}}", "bytes", 12, 3, 12, 10)
live("Offered load (requests/s)", "lab_requested_rps", "requests/s", "reqps", 0, 13, 8, 8)
live("Response time, p95", "lab_p95_ms", "p95", "ms", 8, 13, 8, 8)
live("Anomaly detected (1 = yes)", "max by (reason) (lab_anomaly)", "{{reason}}", "short", 16, 13, 8, 8)

panels[-1]["fieldConfig"]["defaults"].update(min=0, max=3)
panels[-1]["fieldConfig"]["defaults"]["custom"].update(stacking={"mode": "normal"}, fillOpacity=40)
prom_input = {"name": "DS_PROM", "label": "Prometheus", "type": "datasource", "pluginId": "prometheus"}
json.dump(board("lab-live", "5G lab: live containers and anomalies", [prom_input], panels,
                {"from": "now-15m", "to": "now"}, "5s"), open("docs/live.json", "w"))
print(f"saved docs/story.json ({len(story)} panels) and docs/live.json ({len(panels)} panels)")
