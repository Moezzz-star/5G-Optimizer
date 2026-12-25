"""Compare forecasting options; each is tested on a scenario file it did not train on."""
import glob
import os
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from xgboost import XGBRegressor
from features import features, H

USE = {"normal", "surge", "flash", "mixed"}


def table(path, column):
    d = pd.read_csv(path)
    step = ((d["timestamp"] - d["timestamp"].iloc[0]) / 5).round().astype(int)
    s = pd.Series(d[column].values, index=step)
    s = s[~s.index.duplicated()]
    rate = s.reindex(range(s.index[-1] + 1))
    X = features(rate)
    y = rate.shift(-H) - rate
    keep = X.notna().all(axis=1) & y.notna()
    return X[keep], y[keep]


def join(parts):
    return pd.concat([p[0] for p in parts]), pd.concat([p[1] for p in parts])


def xgb():
    return XGBRegressor(n_estimators=300, max_depth=4, learning_rate=0.03, subsample=0.8, random_state=42)


base = table("data/run2/data.csv", "requested_rps")
scen = [table(p, "rps") for p in sorted(glob.glob("data/scenarios/*.csv"))
        if pd.read_csv(p)["scenario"].iloc[0] in USE]
old = XGBRegressor()
old.load_model("build/model.json" if os.path.exists("build/model.json") else "model.json")


def weighted(others, X):
    Xt, yt = join([base] + others)
    w = np.r_[np.ones(len(base[1])), np.full(len(yt) - len(base[1]), 15.0)]
    return xgb().fit(Xt, yt, sample_weight=w).predict(X)


methods = {
    "same as now":             lambda o, X: np.zeros(len(X)),
    "half of last trend":      lambda o, X: 0.5 * X["trend30s"].values,
    "old model":               lambda o, X: old.predict(X),
    "xgboost, scenarios only": lambda o, X: xgb().fit(*join(o)).predict(X),
    "xgboost, scenarios x15":  weighted,
    "linear, all data":        lambda o, X: Ridge(alpha=10).fit(*join([base] + o)).predict(X),
    "linear, scenarios only":  lambda o, X: Ridge(alpha=10).fit(*join(o)).predict(X),
}

print(f"{len(scen)} scenario files. All numbers in req/s, lower is better.\n")
print(f"{'method':26}{'error':>8}{'shortfall':>11}{'excess':>9}")
for name, predict in methods.items():
    err, short, extra = [], [], []
    for i, (X, y) in enumerate(scen):
        p = np.asarray(predict(scen[:i] + scen[i + 1:], X))
        now = X["rate"].values
        future = now + y.values
        asked = np.maximum(now, now + p)          # what the scaler uses
        err.append(np.abs(y.values - p).mean())
        short.append(np.maximum(future - asked, 0).mean())
        extra.append(np.maximum(asked - future, 0).mean())
    print(f"{name:26}{np.mean(err):>8.2f}{np.mean(short):>11.2f}{np.mean(extra):>9.2f}")
