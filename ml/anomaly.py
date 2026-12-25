"""Train on healthy scenarios, test on flood and failure."""
import joblib, pathlib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

def load(name):
    d = pd.read_csv(f"data/scenarios/{name}.csv")
    new_failures = d["failed"].diff().clip(lower=0).fillna(0)
    X = pd.DataFrame({"max_ue_rps": d["max_ue_rps"],
                      "log_p95": np.log1p(d["p95_ms"]),
                      "log_failed": np.log1p(new_failures)})
    return X, d["anomaly"].to_numpy()

train = pd.concat([load(s)[0].iloc[3:] for s in ("normal", "surge", "flash", "mixed")])   # skip start-up
train = train[(train["log_failed"] == 0) & (train["log_p95"] < np.log1p(500))]   # healthy only
limits = train.max() * 1.5
limits["log_p95"] = np.log1p(3 * np.expm1(train["log_p95"].quantile(0.99)))
limits["log_failed"] = max(limits["log_failed"], 0.5)          # any new failure

models = {
    "isolation_forest": make_pipeline(StandardScaler(), IsolationForest(n_estimators=200, random_state=42)),
    "local_outlier_factor": make_pipeline(StandardScaler(), LocalOutlierFactor(n_neighbors=35, novelty=True)),
}
for m in models.values():
    m.fit(train)

def predict(name, X):
    if name == "thresholds":
        return (X > limits).any(axis=1).to_numpy()
    return models[name].predict(X) == -1

def episodes(y):
    starts = np.flatnonzero(np.diff(np.r_[0, y]) == 1)
    ends = np.flatnonzero(np.diff(np.r_[y, 0]) == -1)
    return list(zip(starts, ends + 1))

print(f"{'method':22s} {'precision':>9s} {'recall':>7s} {'F1':>5s} {'false+':>7s} {'events':>7s} {'delay':>6s}")
for name in ["thresholds", *models]:
    tp = fp = fn = tn = found = total = 0
    delays = []
    for s in ("flood", "failure"):
        X, y = load(s)
        p = predict(name, X)
        tp += int((p & (y == 1)).sum()); fp += int((p & (y == 0)).sum())
        fn += int((~p & (y == 1)).sum()); tn += int((~p & (y == 0)).sum())
        for a, b in episodes(y):
            total += 1
            hit = np.flatnonzero(p[a:b])
            if len(hit):
                found += 1
                delays.append(hit[0] * 5)
    precision, recall = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
    f1 = 2 * precision * recall / max(precision + recall, 1e-9)
    delay = f"{np.mean(delays):.0f}s" if delays else "-"
    print(f"{name:22s} {precision:9.2f} {recall:7.2f} {f1:5.2f} {fp / max(fp + tn, 1):7.1%} {found:3d}/{total:<3d} {delay:>6s}")

pathlib.Path("build").mkdir(exist_ok=True)
joblib.dump({"models": models, "limits": limits}, "build/anomaly.joblib")
