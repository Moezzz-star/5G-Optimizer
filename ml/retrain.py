"""Retrain the forecast model on run 2 plus the multi-UE scenario recordings."""
import glob
import json
import os
import pandas as pd
from xgboost import XGBRegressor
from features import features, H

USE = {"normal", "surge", "flash", "mixed"}   # flood and failure are anomalies, not demand


def series(path, column):
    d = pd.read_csv(path)
    step = ((d["timestamp"] - d["timestamp"].iloc[0]) / 5).round().astype(int)
    s = pd.Series(d[column].values, index=step)
    s = s[~s.index.duplicated()]
    return s.reindex(range(s.index[-1] + 1))  # keep gaps as holes


def table(rate):
    X = features(rate)
    y = rate.shift(-H) - rate                 # the change to come
    keep = X.notna().all(axis=1) & y.notna()
    return X[keep], y[keep]


def fit(parts):
    X = pd.concat([p[0] for p in parts])
    y = pd.concat([p[1] for p in parts])
    return XGBRegressor(n_estimators=300, max_depth=4, learning_rate=0.03,
                        subsample=0.8, random_state=42).fit(X, y)


base = table(series("data/run2/data.csv", "requested_rps"))
scen = {}
for path in sorted(glob.glob("data/scenarios/*.csv")):
    name = pd.read_csv(path)["scenario"].iloc[0]
    if name in USE:
        scen[path] = (name, table(series(path, "rps")))
if not scen:
    raise SystemExit("no usable files in data/scenarios")

old = XGBRegressor()
old.load_model("build/model.json" if os.path.exists("build/model.json") else "model.json")

print("Average error 30 s ahead, req/s (lower is better).")
print("'new' is always tested on a file it did NOT train on.\n")
print(f"{'scenario':10}{'rows':>6}{'same as now':>13}{'old model':>11}{'new model':>11}")
for path, (name, (X, y)) in scen.items():
    others = [t for p, (_, t) in scen.items() if p != path]
    new = fit([base] + others)
    print(f"{name:10}{len(y):>6}{y.abs().mean():>13.2f}"
          f"{(y - old.predict(X)).abs().mean():>11.2f}{(y - new.predict(X)).abs().mean():>11.2f}")

fit([base] + [t for _, t in scen.values()]).save_model("model.json")
if not os.path.exists("model_info.json"):
    raise SystemExit("model_info.json is missing: run ml/train.py first")
info = json.load(open("model_info.json"))     # the CPU cost per request is unchanged
print(f"\nsaved model.json (cost per request kept: {info['cost'] * 1000:.1f} ms)")
