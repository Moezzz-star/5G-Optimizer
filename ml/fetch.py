"""Copy the champion model out of the registry into build/."""
import pathlib, shutil
import mlflow
from mlflow import MlflowClient

mlflow.set_tracking_uri("sqlite:///mlflow.db")
version = MlflowClient().get_model_version_by_alias("demand-forecast", "champion").version
folder = pathlib.Path(mlflow.artifacts.download_artifacts("models:/demand-forecast@champion"))
pathlib.Path("build").mkdir(exist_ok=True)
shutil.copy(next(folder.rglob("model.json")), "build/model.json")
pathlib.Path("build/version").write_text(str(version))
print("fetched champion version", version)
