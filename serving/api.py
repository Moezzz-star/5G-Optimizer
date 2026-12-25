import os
import pandas as pd
import xgboost as xgb
from fastapi import FastAPI
from pydantic import BaseModel, Field
from features import features

FOLDER = os.environ.get("MODEL_DIR", "/model")
booster = xgb.Booster(model_file=f"{FOLDER}/model.json")
version = open(f"{FOLDER}/version").read().strip()
app = FastAPI(title="Demand forecast")

class History(BaseModel):
    rates: list[float] = Field(min_length=25, max_length=25)   # one value every 5 s

@app.get("/health")
def health():
    return {"status": "ok", "model_version": version}

@app.post("/predict")
def predict(history: History):
    row = features(pd.Series(history.rates, dtype=float)).iloc[[-1]]
    change = float(booster.predict(xgb.DMatrix(row))[0])
    return {"predicted_rps": max(0.0, history.rates[-1] + change), "model_version": version}
