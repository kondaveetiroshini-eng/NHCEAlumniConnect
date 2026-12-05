"""Charts and model logging shared by both training scripts."""

import matplotlib.pyplot as plt
import mlflow
import numpy as np
from mlflow.models import infer_signature
from sklearn.metrics import ConfusionMatrixDisplay, RocCurveDisplay

from ml.features import feature_names

# Types skops may load from our own saved models (skops refuses anything not listed).
TRUSTED_TYPES = ["numpy.dtype", "ml.features.split_skills", "sklearn.tree._tree.Tree"]


def importance_figure(pipeline):
    model = pipeline.named_steps["model"]
    names = np.array(feature_names(pipeline.named_steps["features"]))
    if hasattr(model, "feature_importances_"):
        scores = model.feature_importances_
    else:
        scores = np.abs(model.coef_).mean(axis=0)
    top = np.argsort(scores)[-15:]
    figure, axis = plt.subplots(figsize=(8, 6))
    axis.barh(names[top], scores[top], color="#2e75b6")
    axis.set_title(f"Top {len(top)} features")
    figure.tight_layout()
    return figure


def confusion_figure(y_test, predicted):
    figure, axis = plt.subplots(figsize=(10, 9))
    ConfusionMatrixDisplay.from_predictions(y_test, predicted, normalize="true", values_format=".2f",
                                            xticks_rotation=60, ax=axis, colorbar=False)
    axis.set_title("Confusion matrix (share of each true class)")
    figure.tight_layout()
    return figure


def roc_figure(y_test, scores):
    figure, axis = plt.subplots(figsize=(6, 6))
    RocCurveDisplay.from_predictions(y_test, scores, ax=axis)
    axis.plot([0, 1], [0, 1], linestyle="--", color="grey")
    axis.set_title("ROC curve")
    figure.tight_layout()
    return figure


def log_figures(figures):
    for name, figure in figures.items():
        mlflow.log_figure(figure, name)
        plt.close(figure)


def log_model(pipeline, X_example):
    example = X_example.head(3)
    return mlflow.sklearn.log_model(pipeline, name="model", input_example=example,
                                    signature=infer_signature(example, pipeline.predict(example)),
                                    skops_trusted_types=TRUSTED_TYPES)
