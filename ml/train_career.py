"""Model A - career path: train, evaluate and compare models, tracked in MLflow.

    python -m ml.train_career            synthetic + real app alumni
    python -m ml.train_career --no-app   synthetic data only

Every algorithm is trained on two feature sets (basic vs engineered) so the effect of
feature engineering is visible. The best run is registered as career-path-model and
becomes the champion if it beats the current one.
"""

import argparse
import time

import matplotlib.pyplot as plt
import mlflow
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score, top_k_accuracy_score
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline

from ml import tracking
from ml.data import clean_alumni, collect_alumni, print_report
from ml.features import FEATURE_SETS, career_features, career_preprocessor, feature_names
from ml.reporting import confusion_figure, importance_figure, log_figures, log_model

EXPERIMENT = "career-path"
MODEL_NAME = "career-path-model"
SEED = 42
SELECTION_METRIC = "test_macro_f1"

ALGORITHMS = {
    "LogisticRegression": lambda: LogisticRegression(max_iter=3000, class_weight="balanced"),
    "RandomForest": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced",
                                                   random_state=SEED, n_jobs=-1),
    "GradientBoosting": lambda: GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.1,
                                                           random_state=SEED),
}


def build_pipeline(feature_set, algorithm):
    return Pipeline([("features", career_preprocessor(feature_set)), ("model", ALGORITHMS[algorithm]())])


def evaluate(pipeline, X_test, y_test):
    predicted = pipeline.predict(X_test)
    probabilities = pipeline.predict_proba(X_test)
    return predicted, {
        "test_accuracy": accuracy_score(y_test, predicted),
        "test_macro_f1": f1_score(y_test, predicted, average="macro"),
        "test_top3_accuracy": top_k_accuracy_score(y_test, probabilities, k=3, labels=pipeline.classes_),
    }


def prepare_data(include_app=True, include_drift=False, data_folder=None, verbose=True):
    """Collect, clean and split. Same arguments always give the same split (fixed seed)."""
    collect_args = {"include_app": include_app, "include_drift": include_drift} | (
        {"folder": data_folder} if data_folder else {})
    raw, app_note = collect_alumni(**collect_args)
    alumni, report = clean_alumni(raw)
    if verbose:
        print_report("Preprocessing", report)
        print(f"Data collection: {len(raw)} rows ({app_note})")
    X, y = career_features(alumni), alumni["role"]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)
    return X_train, X_test, y_train, y_test, report, app_note


def train(include_app=True, algorithms=None, folds=5, tracking_uri=None, data_folder=None, include_drift=False,
          register=True):
    """Run the comparison and return the list of results (one per run).

    register=False leaves promotion to ml.retrain, which compares challenger and champion on the same data.
    """
    plt.switch_backend("Agg")
    X_train, X_test, y_train, y_test, report, app_note = prepare_data(include_app, include_drift, data_folder)
    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=SEED)

    tracking.use_experiment(EXPERIMENT, tracking_uri)
    session = time.strftime("%Y%m%d-%H%M%S")
    results = []
    for feature_set in FEATURE_SETS:
        for algorithm in algorithms or ALGORITHMS:
            with mlflow.start_run(run_name=f"{algorithm}-{feature_set}") as run:
                pipeline = build_pipeline(feature_set, algorithm)
                started = time.perf_counter()
                cv_scores = cross_val_score(pipeline, X_train, y_train, cv=cv, scoring="f1_macro")
                pipeline.fit(X_train, y_train)
                seconds = time.perf_counter() - started
                predicted, metrics = evaluate(pipeline, X_test, y_test)
                metrics |= {"cv_macro_f1_mean": cv_scores.mean(), "cv_macro_f1_std": cv_scores.std(),
                            "train_seconds": seconds}

                mlflow.set_tags({"model": "career-path", "session": session, "data": app_note,
                                 "includes_new_batch": str(include_drift)})
                mlflow.log_params({"algorithm": algorithm, "feature_set": feature_set, "cv_folds": folds,
                                   "train_rows": len(X_train), "test_rows": len(X_test),
                                   "n_features": len(feature_names(pipeline.named_steps["features"])),
                                   **{f"model__{key}": value for key, value
                                      in pipeline.named_steps["model"].get_params().items()
                                      if key in ("n_estimators", "max_depth", "learning_rate", "C",
                                                 "class_weight", "min_samples_leaf")}})
                mlflow.log_metrics(metrics)
                mlflow.log_dict(report, "data_report.json")
                mlflow.log_text(classification_report(y_test, predicted, zero_division=0), "classification_report.txt")
                log_figures({"confusion_matrix.png": confusion_figure(y_test, predicted),
                             "feature_importance.png": importance_figure(pipeline)})
                model_info = log_model(pipeline, X_train)
                results.append({"run_id": run.info.run_id, "model_uri": model_info.model_uri,
                                "algorithm": algorithm, "feature_set": feature_set, **metrics})
                print(f"  {algorithm:18} {feature_set:10} macro F1 {metrics['test_macro_f1']:.3f}  "
                      f"top-3 {metrics['test_top3_accuracy']:.3f}  ({seconds:.1f}s)")

    best = max(results, key=lambda result: result[SELECTION_METRIC])
    if not register:
        return results
    current, current_metrics = tracking.champion(MODEL_NAME)
    promote = current is None or best[SELECTION_METRIC] > current_metrics.get(SELECTION_METRIC, -1)
    version = tracking.register(best["model_uri"], MODEL_NAME, promote)
    print(f"Best: {best['algorithm']} ({best['feature_set']}) macro F1 {best[SELECTION_METRIC]:.3f} "
          f"-> {MODEL_NAME} v{version.version}" + (" promoted to champion" if promote else
                                                    f" (champion v{current.version} kept)"))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--no-app", action="store_true", help="use only the synthetic CSV data")
    args = parser.parse_args()
    train(include_app=not args.no_app)


if __name__ == "__main__":
    main()
