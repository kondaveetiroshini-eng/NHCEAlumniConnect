"""MLflow setup shared by training, retraining and the prediction service.

Runs are stored locally: ml/mlflow.db (metadata) and ml/mlartifacts/ (models, charts).
View them with:  mlflow ui --backend-store-uri sqlite:///ml/mlflow.db --port 5001
"""

import os
from pathlib import Path

import mlflow
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient
from dotenv import load_dotenv

ML_DIR = Path(__file__).resolve().parent
DEFAULT_TRACKING_URI = f"sqlite:///{(ML_DIR / 'mlflow.db').as_posix()}"
ARTIFACT_ROOT = ML_DIR / "mlartifacts"
CHAMPION = "champion"


def tracking_uri():
    load_dotenv(ML_DIR.parent / ".env", override=False)
    return os.environ.get("MLFLOW_TRACKING_URI", DEFAULT_TRACKING_URI)


def use_experiment(name, uri=None):
    mlflow.set_tracking_uri(uri or tracking_uri())
    if mlflow.get_experiment_by_name(name) is None:
        mlflow.create_experiment(name, artifact_location=(ARTIFACT_ROOT / name).as_uri())
    mlflow.set_experiment(name)


def champion(model_name):
    """(model version, run metrics) of the current champion, or (None, {}) if there is none yet."""
    client = MlflowClient()
    try:
        version = client.get_model_version_by_alias(model_name, CHAMPION)
    except MlflowException:
        return None, {}
    return version, client.get_run(version.run_id).data.metrics


def register(model_uri, model_name, promote):
    version = mlflow.register_model(model_uri, model_name)
    if promote:
        MlflowClient().set_registered_model_alias(model_name, CHAMPION, version.version)
    return version
