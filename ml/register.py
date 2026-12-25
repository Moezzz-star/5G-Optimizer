"""Register model.json in the MLflow registry and mark it as champion."""
import mlflow
from mlflow import MlflowClient
from xgboost import XGBRegressor

mlflow.set_tracking_uri("sqlite:///mlflow.db")
model = XGBRegressor()
model.load_model("model.json")
with mlflow.start_run(run_name="demand-forecast"):
    mlflow.log_params({"data": "run2", "horizon_s": 30})
    info = mlflow.xgboost.log_model(model, name="model", model_format="json",
                                    registered_model_name="demand-forecast")
version = str(info.registered_model_version)
MlflowClient().set_registered_model_alias("demand-forecast", "champion", version)
print("registered version", version, "as champion")
