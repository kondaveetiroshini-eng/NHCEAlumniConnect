"""Retraining: rebuild the models on all data collected so far, and promote only if better.

    python -m ml.retrain                  both models
    python -m ml.retrain --model career   one model

Steps (in plain words: re-run the build, test old and new side by side, keep the winner):
  1. Export live app data to CSV (ml.export_app_data) so real users' data is included.
  2. Train every algorithm again on synthetic + newer batch + app data -> best one is the "challenger".
  3. Score challenger AND current champion on the SAME held-out test data (a fair contest).
  4. Challenger better -> register and promote it to champion; otherwise keep the champion.
     Either way the decision is recorded (MLflow tags + ml/reports/retrain_history.json).
  5. Ask the ML service to /reload so the website uses the new champion immediately.
"""

import argparse
import json
import os
import urllib.request

import mlflow
from mlflow.tracking import MlflowClient

from ml import status, tracking, train_career, train_mentor
from ml.synth import RAW_DIR

MODULES = {"career": train_career, "mentor": train_mentor}
DEFAULT_SERVICE_URL = "http://127.0.0.1:8100"


def score(model_key, model, X_test, y_test):
    module = MODULES[model_key]
    metrics = module.evaluate(model, X_test, y_test)[-1]
    return float(metrics[module.SELECTION_METRIC])


def retrain_one(model_key, reason, include_app=True, include_drift=True, data_folder=RAW_DIR, tracking_uri=None):
    module = MODULES[model_key]
    print(f"\n=== Retraining {module.MODEL_NAME} ===")
    data = module.prepare_data(include_app=include_app, include_drift=include_drift, data_folder=data_folder,
                               verbose=False)
    X_test, y_test = data[1], data[3]
    results = module.train(include_app=include_app, include_drift=include_drift, data_folder=data_folder,
                           tracking_uri=tracking_uri, register=False)

    best = max(results, key=lambda result: result[module.SELECTION_METRIC])
    challenger_score = score(model_key, mlflow.sklearn.load_model(best["model_uri"]), X_test, y_test)
    champion_version, _ = tracking.champion(module.MODEL_NAME)
    champion_score = None
    if champion_version is not None:
        champion = mlflow.sklearn.load_model(f"models:/{module.MODEL_NAME}@{tracking.CHAMPION}")
        champion_score = score(model_key, champion, X_test, y_test)

    promote = champion_score is None or challenger_score > champion_score
    version = tracking.register(best["model_uri"], module.MODEL_NAME, promote)
    decision = "promoted" if promote else "rejected"
    client = MlflowClient()
    for key, value in {"retrain_decision": decision, "retrain_reason": reason,
                       "challenger_score": f"{challenger_score:.4f}",
                       "champion_score": "none" if champion_score is None else f"{champion_score:.4f}"}.items():
        client.set_model_version_tag(module.MODEL_NAME, version.version, key, value)

    entry = {"time": status.now_text(), "time_utc": status.utc_now().isoformat(timespec="seconds"),
             "model": module.MODEL_NAME, "reason": reason,
             "metric": module.SELECTION_METRIC, "algorithm": best["algorithm"],
             "previous_version": str(champion_version.version) if champion_version else None,
             "challenger_version": str(version.version), "champion_score": champion_score,
             "challenger_score": round(challenger_score, 4), "decision": decision,
             "train_rows": len(data[0]), "test_rows": len(X_test)}
    status.append_history(entry)
    old = "none" if champion_score is None else f"v{champion_version.version} {champion_score:.3f}"
    print(f"{module.SELECTION_METRIC}: champion {old} vs challenger v{version.version} {challenger_score:.3f} "
          f"-> {decision.upper()}")
    return entry


def reload_service():
    """Tell the running ML service to load the new champions. Returns a short note."""
    url = os.environ.get("ML_SERVICE_URL", DEFAULT_SERVICE_URL).rstrip("/") + "/reload"
    headers = {"X-API-Key": os.environ["ML_SERVICE_API_KEY"]} if os.environ.get("ML_SERVICE_API_KEY") else {}
    try:
        request = urllib.request.Request(url, data=b"", headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=60) as response:  # nosec B310 - local service URL
            models = json.load(response)
        return "ML service reloaded: " + ", ".join(f"{name} v{info['version']}" for name, info in models.items())
    except Exception as error:
        return f"ML service not reloaded ({type(error).__name__}); restart it to use the new model."


def run(models=("career", "mentor"), reason="manual", include_app=True, include_drift=True, data_folder=RAW_DIR,
        tracking_uri=None, reload=True):
    if include_app:
        try:
            from ml.export_app_data import export
            counts = export()
            print("Exported live app data:", ", ".join(f"{name} {count}" for name, count in counts.items()))
        except Exception as error:
            print(f"App data export skipped ({type(error).__name__}); using existing CSV files.")
    entries = [retrain_one(key, reason, include_app, include_drift, data_folder, tracking_uri) for key in models]
    if reload and any(entry["decision"] == "promoted" for entry in entries):
        print(reload_service())
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", choices=["career", "mentor", "all"], default="all")
    parser.add_argument("--reason", default="manual")
    args = parser.parse_args()
    models = ("career", "mentor") if args.model == "all" else (args.model,)
    with status.job_lock("retraining"):
        run(models, reason=args.reason)


if __name__ == "__main__":
    main()
