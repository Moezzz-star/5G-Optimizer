# AI-driven 5G lab: monitoring, forecasting and orchestration

A software-only 5G Standalone lab on Windows (WSL 2 + Docker Desktop), used to study
predictive autoscaling.

## Status

- [x] 5G Core (Open5GS) and simulated gNB/UE (UERANSIM)
- [x] Prometheus and Grafana, with a custom per-container exporter
- [x] Load generator sending requests through the UE tunnel
- [x] First dataset and forecasting experiments (MLflow)
- [ ] Run 2 with requested request rate
- [ ] App on Kubernetes (k3d) with reactive HPA baseline
- [ ] Predictive scaling and comparison
- [ ] Multiple UEs, scenarios, anomaly detection, CI/CD

## Architecture

    loadgen -> UE tunnel -> gNB -> UPF -> app (1 CPU limit)
    exporter (Docker stats) -> Prometheus -> Grafana / CSV export -> notebooks

## Setup notes

The 5G network comes from https://github.com/herlesupreeth/docker_open5gs,
cloned separately. Changes made to it:

1. `.env`: set `DOCKER_HOST_IP` to the WSL IP address.
2. `ueransim/ueransim-ue.yaml`: `opType` changed from `OP` to `OPC`, to match how
   `open5gs-dbctl` stores the key.
3. `metrics/prometheus.yml`: added scrape jobs `containers` (`exporter:9200`) and
   `loadgen` (`nr_ue:9300`).

## Files

| File | Role |
|---|---|
| `exporter.py`, `Dockerfile` | CPU, memory and network metrics per container |
| `app.py` | Demo service with a fixed CPU cost per request |
| `load.py` | Randomized load (waves and bursts) from one UE |
| `export.py` | Prometheus to CSV |

## Known limitations

- The Open5GS UPF GTP packet counter stayed at zero, so traffic is measured from
  container network statistics.
- One UE only so far.
- UPF traffic reflects requests served, not requests wanted.
- No real radio layer: results are valid for comparisons inside this testbed only.

## Run 1 results

About 5 hours, 5 s steps, 3,717 rows, no gaps. Target: app CPU ahead of time.
Split by time: 60% train, 20% validation, 20% test.

| 30 s horizon, test set | MAE | RMSE | Early warning rate | False alarms |
|---|---|---|---|---|
| Baseline (CPU stays the same) | 0.146 | 0.221 | 0% | 55 |
| XGBoost, short history | 0.115 | 0.169 | 45% | 46 |

MAE and RMSE are in CPU cores. Early warning rate: share of rows where CPU is at or
below 0.8 now and above 0.8 after the horizon, that the model flagged.

- A 30 s horizon gives smaller errors than 60 s, partly because it is an easier task.
- A longer history did not help.
- XGBoost and Random Forest are effectively tied.
- Burst starts are random, so they cannot be predicted.
