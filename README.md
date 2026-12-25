# 5G-Optimizer

Predictive autoscaling for an application behind a simulated 5G network
(Open5GS + UERANSIM, Docker, k3d, Prometheus, XGBoost).

    load generator -> UE -> gNB -> UPF -> app on Kubernetes <- scaler

## Multi-UE scenarios: three scaling approaches

10 simulated UEs, two traffic scenarios, one 10-minute run per row.

| Scenario | Approach | Failed requests | Mean replicas | Worst p95 |
|---|---|--:|--:|--:|
| Gradual surge | Kubernetes HPA (CPU) | 408 | 1.93 | 2956 ms |
| Gradual surge | Request-rate scaler | 45 | 1.61 | 3040 ms |
| Gradual surge | Predictive scaler (XGBoost) | 0 | 1.62 | 234 ms |
| Flash crowd | Kubernetes HPA (CPU) | 2479 | 2.29 | 2804 ms |
| Flash crowd | Request-rate scaler | 110 | 2.57 | 2515 ms |
| Flash crowd | Predictive scaler (XGBoost) | 0 | 2.58 | 1743 ms |

Read this with care:
- These are single runs, so differences can be chance.
- Offline, the forecast was **not** more accurate than assuming traffic stays the same.
  In these runs it added replicas a few seconds earlier. A fixed safety margin was not tested.
- Until 2 minutes of history exist, the scaler gives the model a flat history.

Run it with `bash scripts/compare.sh`, then `python3 scripts/story_dashboard.py`
and import `docs/story.json` and `docs/live.json` into Grafana.

## Model serving

The forecast model is registered in MLflow and served by FastAPI on Kubernetes
(`ml/register.py`, `serving/`, `k8s/forecast.yaml`).

## Anomaly detection and alerting

One UE floods the application: the detector flags it and Grafana raises an alert.

![Live view of a flood](docs/alert_live.png)
![Alert history](docs/alert_history.png)

| Method | Precision | Recall | F1 | False alarms |
|---|--:|--:|--:|--:|
| Thresholds learned from healthy traffic (deployed) | 0.78 | 0.96 | 0.86 | 6.8% |
| Local Outlier Factor | 0.69 | 0.96 | 0.80 | 11.0% |
| Isolation Forest | 0.35 | 0.79 | 0.49 | 36.6% |

Small test: 3 injected incidents (traffic flood and service outage).

## Layout

| Folder | Content |
|---|---|
| `5g/` | Changes to [docker_open5gs](https://github.com/herlesupreeth/docker_open5gs) |
| `app/`, `load/` | Demo service and load generator |
| `monitoring/` | Container metrics exporter |
| `ml/` | Features and training |
| `scaling/`, `k8s/` | Scaler and Kubernetes manifests |
| `scripts/` | Data export, experiments, summary |
| `docs/` | Results |

## Run an experiment

With the 5G network and the k3d cluster running:

    ./scripts/experiment.sh forecast 42 60     # reactive | fixed2 | current | forecast
    .venv/bin/python scripts/summary.py

## First results (one hour, seed 42)

| Strategy | Failed requests | Slow 10 s intervals | Average copies |
|---|---|---|---|
| HPA on CPU | 3557 | 24 | 1.77 |
| Scaler on current request rate | 317 | 9 | 1.91 |
| Scaler on forecast request rate | 77 | 6 | 1.95 |

These are preliminary: one run each, and results vary between runs.
Most of the gain comes from faster reaction.
Two fixed copies has not been compared yet.

## Limitations

One UE, no real radio layer, random bursts that cannot be predicted, and the
scaler reads the requested rate from the load generator, not from the app.

## Roadmap

Repeat over several seeds, multiple UEs and scenarios, anomaly detection,
model registry and serving, 5G Core on Kubernetes.

## Architecture

```mermaid
flowchart LR
  subgraph net[5G network - Docker Compose]
    UE[UE + load generator] --> gNB --> UPF
    Core[5G Core: AMF, SMF and others] -.control.- gNB
    Core -.control.- UPF
  end
  subgraph k8s[Kubernetes - k3d]
    App[App, 1 to 4 copies]
  end
  UPF --> App
  Exporter[Exporter] --> Prom[Prometheus] --> Graf[Grafana]
  Prom --> CSV[CSV dataset] --> Train[XGBoost training]
  Train --> Scaler
  UE -.request rate.-> Scaler
  Scaler -->|sets copies| App
```

## Added value of the model

Compare "Fast scaler + model" with "Fast scaler (no model)" for the model itself,
and with "HPA" for the whole solution.

![Comparison of scaling strategies](docs/comparison_seed42.png)

## With and without the model

![Comparison of scaling strategies](docs/grafana_compare.png)

Replayed in Grafana from recorded experiment files (seed 42, one run each),
with all runs aligned to the same start time.

- The fast scaler cut failures sharply compared with the HPA.
- The model avoided one further overload (around minute 11) by keeping a second copy.
- Most of the difference between 317 and 77 failures happened before the model was
  active (it needs about 2 minutes of history), so it is not evidence for the model.
- More runs are needed to confirm the model's added value.
