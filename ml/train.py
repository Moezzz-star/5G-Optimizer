"""Train a model that predicts the request rate 30 s ahead, from run 2."""
import json
import pandas as pd
from xgboost import XGBRegressor
from features import features, H

d = pd.read_csv("data/run2/data.csv").set_index("timestamp")
d = d.reindex(range(int(d.index[0]), int(d.index[-1]) + 5, 5))   # keep gaps as holes
X = features(d["requested_rps"])
y = d["requested_rps"].shift(-H) - d["requested_rps"]            # the change to come
keep = X.notna().all(axis=1) & y.notna()
X, y = X[keep], y[keep]

def fit(X, y):
    return XGBRegressor(n_estimators=300, max_depth=4, learning_rate=0.03, subsample=0.8, random_state=42).fit(X, y)

cut = int(len(X) * 0.8)
error = y.iloc[cut:] - fit(X.iloc[:cut - H], y.iloc[:cut - H]).predict(X.iloc[cut:])
print(f"MAE, same as now: {y.iloc[cut:].abs().mean():.2f} req/s")
print(f"MAE, model      : {error.abs().mean():.2f} req/s")

normal = d[d["app_cpu"] < 0.8]                                   # not capped by the CPU limit
cost = float(normal["app_cpu"].sum() / normal["requested_rps"].sum())
print(f"CPU cost per request: {cost * 1000:.1f} ms")

fit(X, y).save_model("model.json")
json.dump({"cost": cost}, open("model_info.json", "w"))
