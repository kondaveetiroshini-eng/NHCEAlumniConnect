"""Model B - mentor match: will this alumnus accept this student's request? Tracked in MLflow.

    python -m ml.train_mentor

Trained on past connection requests, split by time (older requests train, newer ones test)
because in real use the model always predicts the future from the past. The probability of
acceptance is the "match %" used to rank alumni for a student.
"""

import argparse
import math
import time

import matplotlib.pyplot as plt
import mlflow
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, classification_report, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import TimeSeriesSplit, cross_val_score
from sklearn.pipeline import Pipeline

from ml import tracking
from ml.data import collect_connections, print_report
from ml.features import FEATURE_SETS, feature_names, mentor_features, mentor_preprocessor
from ml.reporting import confusion_figure, importance_figure, log_figures, log_model, roc_figure
from ml.synth import RAW_DIR

EXPERIMENT = "mentor-match"
MODEL_NAME = "mentor-match-model"
SEED = 42
SELECTION_METRIC = "test_roc_auc"
TEST_SHARE = 0.2

ALGORITHMS = {
    "LogisticRegression": lambda: LogisticRegression(max_iter=2000),
    "RandomForest": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=5, random_state=SEED,
                                                   n_jobs=-1),
    "GradientBoosting": lambda: GradientBoostingClassifier(n_estimators=150, max_depth=3, learning_rate=0.05,
                                                           random_state=SEED),
}


def build_pipeline(feature_set, algorithm):
    return Pipeline([("features", mentor_preprocessor(feature_set)), ("model", ALGORITHMS[algorithm]())])


def precision_at_top(y_true, scores, share=0.2):
    """Of the requests the model ranks in its top 20%, how many were really accepted?"""
    count = max(1, math.ceil(len(scores) * share))
    top = scores.argsort()[::-1][:count]
    return float(y_true.to_numpy()[top].mean())


def evaluate(pipeline, X_test, y_test):
    scores = pipeline.predict_proba(X_test)[:, 1]
    predicted = (scores >= 0.5).astype(int)
    return predicted, scores, {
        "test_roc_auc": roc_auc_score(y_test, scores),
        "test_average_precision": average_precision_score(y_test, scores),
        "test_accuracy": accuracy_score(y_test, predicted),
        "test_precision": precision_score(y_test, predicted, zero_division=0),
        "test_recall": recall_score(y_test, predicted, zero_division=0),
        "test_f1": f1_score(y_test, predicted, zero_division=0),
        "test_precision_at_top20pct": precision_at_top(y_test, scores),
    }


def time_split(pairs):
    cut = int(len(pairs) * (1 - TEST_SHARE))
    return pairs.iloc[:cut], pairs.iloc[cut:]


def prepare_data(include_app=True, include_drift=False, data_folder=RAW_DIR, verbose=True):
    """Collect real + synthetic requests and split by time (older train, newer test)."""
    pairs, report = collect_connections(data_folder, include_drift=include_drift, include_app=include_app)
    if verbose:
        print_report("Preprocessing", report)
    train_pairs, test_pairs = time_split(pairs)
    return (mentor_features(train_pairs), mentor_features(test_pairs), train_pairs["accepted"],
            test_pairs["accepted"], report, train_pairs, test_pairs)


def train(algorithms=None, folds=5, tracking_uri=None, data_folder=RAW_DIR, include_app=True, include_drift=False,
          register=True):
    """Run the comparison and return the list of results (one per run).

    register=False leaves promotion to ml.retrain, which compares challenger and champion on the same data.
    """
    plt.switch_backend("Agg")
    X_train, X_test, y_train, y_test, report, train_pairs, test_pairs = prepare_data(
        include_app, include_drift, data_folder)
    cv = TimeSeriesSplit(n_splits=folds)
    period = {"train_until": str(train_pairs["created_at"].max().date()),
              "test_from": str(test_pairs["created_at"].min().date()),
              "includes_new_batch": str(include_drift)}

    tracking.use_experiment(EXPERIMENT, tracking_uri)
    session = time.strftime("%Y%m%d-%H%M%S")
    results = []
    for feature_set in FEATURE_SETS:
        for algorithm in algorithms or ALGORITHMS:
            with mlflow.start_run(run_name=f"{algorithm}-{feature_set}") as run:
                pipeline = build_pipeline(feature_set, algorithm)
                started = time.perf_counter()
                cv_scores = cross_val_score(pipeline, X_train, y_train, cv=cv, scoring="roc_auc")
                pipeline.fit(X_train, y_train)
                seconds = time.perf_counter() - started
                predicted, scores, metrics = evaluate(pipeline, X_test, y_test)
                metrics |= {"cv_roc_auc_mean": cv_scores.mean(), "cv_roc_auc_std": cv_scores.std(),
                            "train_seconds": seconds}

                mlflow.set_tags({"model": "mentor-match", "session": session, **period})
                mlflow.log_params({"algorithm": algorithm, "feature_set": feature_set, "cv": f"time-series x{folds}",
                                   "train_rows": len(X_train), "test_rows": len(X_test),
                                   "n_features": len(feature_names(pipeline.named_steps["features"])),
                                   **{f"model__{key}": value for key, value
                                      in pipeline.named_steps["model"].get_params().items()
                                      if key in ("n_estimators", "max_depth", "learning_rate", "C",
                                                 "min_samples_leaf")}})
                mlflow.log_metrics(metrics)
                mlflow.log_dict(report, "data_report.json")
                mlflow.log_text(classification_report(y_test, predicted, target_names=["declined", "accepted"],
                                                      zero_division=0), "classification_report.txt")
                log_figures({"confusion_matrix.png": confusion_figure(y_test, predicted),
                             "roc_curve.png": roc_figure(y_test, scores),
                             "feature_importance.png": importance_figure(pipeline)})
                model_info = log_model(pipeline, X_train)
                results.append({"run_id": run.info.run_id, "model_uri": model_info.model_uri,
                                "algorithm": algorithm, "feature_set": feature_set, **metrics})
                print(f"  {algorithm:18} {feature_set:10} ROC-AUC {metrics['test_roc_auc']:.3f}  "
                      f"F1 {metrics['test_f1']:.3f}  top-20% precision {metrics['test_precision_at_top20pct']:.3f}"
                      f"  ({seconds:.1f}s)")

    best = max(results, key=lambda result: result[SELECTION_METRIC])
    if not register:
        return results
    current, current_metrics = tracking.champion(MODEL_NAME)
    promote = current is None or best[SELECTION_METRIC] > current_metrics.get(SELECTION_METRIC, -1)
    version = tracking.register(best["model_uri"], MODEL_NAME, promote)
    print(f"Best: {best['algorithm']} ({best['feature_set']}) ROC-AUC {best[SELECTION_METRIC]:.3f} "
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
