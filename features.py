import pandas as pd

H = 6  # 6 steps of 5 s = 30 s

def features(rate):
    X = pd.DataFrame({"rate": rate})
    for lag in (1, 3, 6, 12, 24):
        X[f"lag{lag}"] = rate.shift(lag)
    X["mean1m"] = rate.rolling(12).mean()
    X["trend30s"] = rate - rate.shift(6)
    return X
