# vep_pipeline.py
#  Description: Shared pathogenicity prediction pipeline for the AI Ready Workshop.
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt
#  Details: The same steps are used interactively in JupyterLab (Module 2) and instrumented with MLflow (Module 3),
#  then orchestrated by Airflow (Module 4). The dataset contains evolutionary, structural and chemical
#  features for Usher Syndrome type II missense variants. Reference: Choudhary et al. https://doi.org/10.64898/2026.04.23.720479


import logging
import os
import pickle
import sys
import tempfile

import matplotlib
import matplotlib.pyplot as plt
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
import shap
from sklearn.calibration import CalibratedClassifierCV, CalibrationDisplay
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectKBest, mutual_info_classif
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    RocCurveDisplay,
    confusion_matrix,
    make_scorer,
    matthews_corrcoef,
    precision_score,
    recall_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

matplotlib.use("Agg")

RANDOM_SEED = 42
EXPERIMENT_NAME = "pathogenicity-prediction"
REGISTERED_MODEL_NAME = "pathogenicity-vep"

DATASET_PATH = os.path.join(os.path.dirname(__file__), "..", "datasets", "training_dataset.csv")
PREDICT_PATH = os.path.join(os.path.dirname(__file__), "..", "datasets", "inference_dataset.csv")


# ---------------------------------------------------------------------------
# Pipeline steps
# ---------------------------------------------------------------------------

def ingest_data(path: str | None = None) -> pd.DataFrame:
    """Load the variant dataset, set the index and drop non-feature columns."""
    path = path or DATASET_PATH
    df = pd.read_csv(path)
    df = df.drop(columns=["Position"])
    df = df.set_index("Variant")
    df["Significance"] = df["Significance"].map({"pathogenic": 1, "benign": 0})
    df = df.dropna()
    return df


def preprocess(
    df_train: pd.DataFrame,
    df_test: pd.DataFrame,
    n_features: int = 10,
):
    """Scale features and select the top-k by mutual information.

    Returns
    -------
    train_topk, test_topk : np.ndarray
        Transformed feature matrices.
    significance_train, significance_test : pd.Series
        Target labels.
    topk_features : list[str]
        Names of the selected features.
    scaler : StandardScaler
    selector : SelectKBest
    """
    feature_only_train = df_train.drop(columns=["Significance"])
    feature_only_test = df_test.drop(columns=["Significance"])
    significance_train = df_train["Significance"]
    significance_test = df_test["Significance"]

    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(feature_only_train)
    test_scaled = scaler.transform(feature_only_test)

    selector = SelectKBest(score_func=mutual_info_classif, k=n_features)
    train_topk = selector.fit_transform(train_scaled, significance_train)
    test_topk = selector.transform(test_scaled)

    topk_features = list(feature_only_train.columns[selector.get_support()])

    return (
        train_topk,
        test_topk,
        significance_train,
        significance_test,
        topk_features,
        scaler,
        selector,
    )


def train_and_evaluate(
    train_topk: np.ndarray,
    test_topk: np.ndarray,
    significance_train: pd.Series,
    significance_test: pd.Series,
    topk_features: list[str],
):
    """Train three classifiers with cross-validated grid search.

    Returns
    -------
    best_models : dict[str, estimator]
    cv_results_df : pd.DataFrame
    test_results_df : pd.DataFrame
    best_model_name : str
    """
    mcc_scorer = make_scorer(matthews_corrcoef)

    model_configs = {
        "Logistic Regression": {
            "model": LogisticRegression(max_iter=1000),
            "grid": {"C": [0.1, 1, 10]},
        },
        "SVC": {
            "model": CalibratedClassifierCV(SVC(), ensemble=False),
            "grid": {"estimator__C": [0.1, 1, 10], "estimator__kernel": ["linear", "rbf"]},
        },
        "Random Forest": {
            "model": RandomForestClassifier(random_state=RANDOM_SEED),
            "grid": {"n_estimators": [50, 100], "max_depth": [None, 5, 10]},
        },
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_SEED)
    cv_results = []
    best_models = {}

    for model_name, config in model_configs.items():
        mccs, precisions, sensitivities, specificities = [], [], [], []

        for train_idx, val_idx in cv.split(train_topk, significance_train):
            X_tr, X_val = train_topk[train_idx], train_topk[val_idx]
            y_tr, y_val = significance_train.iloc[train_idx], significance_train.iloc[val_idx]

            gs = GridSearchCV(config["model"], config["grid"], scoring=mcc_scorer, cv=3, n_jobs=-1)
            gs.fit(X_tr, y_tr)
            y_pred = gs.best_estimator_.predict(X_val)

            mccs.append(matthews_corrcoef(y_val, y_pred))
            precisions.append(precision_score(y_val, y_pred, zero_division=0))
            sensitivities.append(recall_score(y_val, y_pred, zero_division=0))
            tn, fp, fn, tp = confusion_matrix(y_val, y_pred).ravel()
            specificities.append(tn / (tn + fp) if (tn + fp) > 0 else 0)

        cv_results.append({
            "Model": model_name,
            "CV MCC": np.mean(mccs),
            "CV Precision": np.mean(precisions),
            "CV Sensitivity": np.mean(sensitivities),
            "CV Specificity": np.mean(specificities),
        })

        final_gs = GridSearchCV(config["model"], config["grid"], scoring=mcc_scorer, cv=3, n_jobs=-1)
        final_gs.fit(train_topk, significance_train)
        best_models[model_name] = final_gs.best_estimator_

    # evaluate on test set
    test_results = []
    for model_name, model in best_models.items():
        y_pred = model.predict(test_topk)
        tn, fp, fn, tp = confusion_matrix(significance_test, y_pred).ravel()
        test_results.append({
            "Model": model_name,
            "Test MCC": matthews_corrcoef(significance_test, y_pred),
            "Test Precision": precision_score(significance_test, y_pred, zero_division=0),
            "Test Sensitivity": recall_score(significance_test, y_pred, zero_division=0),
            "Test Specificity": tn / (tn + fp) if (tn + fp) > 0 else 0,
        })

    cv_results_df = pd.DataFrame(cv_results)
    test_results_df = pd.DataFrame(test_results)

    # pick the model with the highest test MCC
    best_model_name = test_results_df.loc[test_results_df["Test MCC"].idxmax(), "Model"]

    return best_models, cv_results_df, test_results_df, best_model_name


def plot_model_performance(
    best_models: dict,
    test_topk: np.ndarray,
    significance_test: pd.Series,
) -> str:
    """Generate ROC, confusion matrix and calibration plots for all models.

    Returns the path to the saved figure.
    """
    n_models = len(best_models)
    fig, axes = plt.subplots(nrows=n_models, ncols=3, figsize=(18, 5 * n_models))
    if n_models == 1:
        axes = axes[np.newaxis, :]
    plt.subplots_adjust(hspace=0.4, wspace=0.3)

    for idx, (name, model) in enumerate(best_models.items()):
        RocCurveDisplay.from_estimator(model, test_topk, significance_test, ax=axes[idx, 0])
        axes[idx, 0].set_title(f"{name}\nTest ROC Curve")
        axes[idx, 0].grid(True)

        ConfusionMatrixDisplay.from_estimator(model, test_topk, significance_test, ax=axes[idx, 1], cmap="Blues")
        axes[idx, 1].set_title(f"{name}\nTest Confusion Matrix")

        CalibrationDisplay.from_estimator(model, test_topk, significance_test, n_bins=5, ax=axes[idx, 2])
        axes[idx, 2].set_title(f"{name}\nTest Calibration Plot")
        axes[idx, 2].grid(True)

    plt.tight_layout()
    plot_path = os.path.join(tempfile.gettempdir(), "vep_model_performance.png")
    fig.savefig(plot_path, bbox_inches="tight", dpi=150)
    plt.close(fig)
    return plot_path


def plot_feature_importance(
    model,
    test_topk: np.ndarray,
    topk_features: list[str],
) -> str:
    """Generate model-specific and SHAP feature importance plots.

    Returns the path to the saved figure.
    """
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(18, 6))

    # model-specific feature importance
    if hasattr(model, "feature_importances_"):
        importances = model.feature_importances_
        order = np.argsort(importances)
        ax1.barh(np.array(topk_features)[order], importances[order], color="skyblue", edgecolor="black")
        ax1.set_xlabel("Importance (Gini)")
        ax1.set_title("Random Forest Feature Importance")
        ax1.grid(axis="x", linestyle="--", alpha=0.7)
    elif hasattr(model, "coef_"):
        importances = np.abs(model.coef_[0])
        order = np.argsort(importances)
        ax1.barh(np.array(topk_features)[order], importances[order], color="skyblue", edgecolor="black")
        ax1.set_xlabel("Absolute Coefficient Value")
        ax1.set_title("Model-Specific Feature Importance")
        ax1.grid(axis="x", linestyle="--", alpha=0.7)

    # SHAP
    explainer = shap.Explainer(model.predict, test_topk)
    shap_values = explainer(test_topk)
    ax2.set_title("SHAP Summary (Test Set)")
    shap.summary_plot(shap_values, test_topk, feature_names=topk_features, show=False)

    plt.tight_layout()
    plot_path = os.path.join(tempfile.gettempdir(), "vep_feature_importance.png")
    fig.savefig(plot_path, bbox_inches="tight", dpi=150)
    plt.close(fig)
    return plot_path


def predict_new_variants(
    model,
    scaler: StandardScaler,
    selector: SelectKBest,
    path: str | None = None,
    confidence_threshold: float = 0.5,
) -> pd.DataFrame:
    """Load unseen variants, apply saved preprocessing and return predictions.

    Parameters
    ----------
    confidence_threshold : float
        Probability threshold above which a variant is classified as
        pathogenic (positive).  Default 0.5 mirrors sklearn's built-in
        decision boundary.
    """
    path = path or PREDICT_PATH
    df_main = pd.read_csv(path)
    df_new = df_main.set_index("Variant")
    features = df_new.drop(columns=["Significance", "Position"], errors="ignore")

    scaled = scaler.transform(features)
    topk = selector.transform(scaled)

    probabilities = model.predict_proba(topk)[:, 1]
    predictions = (probabilities >= confidence_threshold).astype(int)

    return pd.DataFrame({
        "Variant": df_main["Variant"],
        "Predicted_Significance": predictions,
        "Confidence_Probability": probabilities,
    })


# ---------------------------------------------------------------------------
# MLflow-instrumented full run
# ---------------------------------------------------------------------------

def run_pipeline(
    test_size: float = 0.2,
    n_features: int = 10,
    register_model: bool = True,
) -> dict:
    """Run the full pipeline and log everything to MLflow.

    Returns a dict with the best model name and its test metrics.
    """
    import warnings as _warnings
    _warnings.filterwarnings("ignore")

    # Suppress MLflow/shap stderr noise (internal URLs, progress bars) that
    # Airflow's Task SDK would otherwise capture as ERROR-level lines.
    _real_stderr = sys.stderr
    sys.stderr = open(os.devnull, "w")

    # Silence noisy third-party loggers that clutter Airflow task logs.
    for _name in ("mlflow", "shap", "requests", "urllib3"):
        logging.getLogger(_name).setLevel(logging.WARNING)

    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run() as run:
        df = ingest_data()
        df_train, df_test = train_test_split(
            df, test_size=test_size, stratify=df["Significance"], random_state=RANDOM_SEED,
        )

        (
            train_topk, test_topk,
            significance_train, significance_test,
            topk_features, scaler, selector,
        ) = preprocess(df_train, df_test, n_features=n_features)

        best_models, cv_results_df, test_results_df, best_model_name = train_and_evaluate(
            train_topk, test_topk, significance_train, significance_test, topk_features,
        )

        best_model = best_models[best_model_name]
        best_row = test_results_df[test_results_df["Model"] == best_model_name].iloc[0]

        # log parameters
        mlflow.log_param("test_size", test_size)
        mlflow.log_param("n_features", n_features)
        mlflow.log_param("random_seed", RANDOM_SEED)
        mlflow.log_param("best_model", best_model_name)
        mlflow.log_param("selected_features", topk_features)

        # log metrics
        mlflow.log_metric("test_mcc", best_row["Test MCC"])
        mlflow.log_metric("test_precision", best_row["Test Precision"])
        mlflow.log_metric("test_sensitivity", best_row["Test Sensitivity"])
        mlflow.log_metric("test_specificity", best_row["Test Specificity"])

        # log artifacts
        perf_plot = plot_model_performance(best_models, test_topk, significance_test)
        mlflow.log_artifact(perf_plot)

        importance_plot = plot_feature_importance(best_model, test_topk, topk_features)
        mlflow.log_artifact(importance_plot)

        # log a standalone confusion matrix visible in the MLflow UI
        y_pred = best_model.predict(test_topk)
        cm_fig, cm_ax = plt.subplots(figsize=(6, 5))
        ConfusionMatrixDisplay.from_predictions(
            significance_test, y_pred,
            display_labels=["benign", "pathogenic"],
            cmap="Blues", ax=cm_ax,
        )
        cm_ax.set_title(f"{best_model_name} – Test Confusion Matrix")
        cm_fig.tight_layout()
        mlflow.log_figure(cm_fig, "confusion_matrix.png")
        plt.close(cm_fig)

        # save and log preprocessing objects
        for name, obj in [("scaler", scaler), ("selector", selector)]:
            pkl_path = os.path.join(tempfile.gettempdir(), f"{name}.pkl")
            with open(pkl_path, "wb") as f:
                pickle.dump(obj, f)
            mlflow.log_artifact(pkl_path)

        # log the model
        mlflow.sklearn.log_model(
            best_model,
            name="model",
            registered_model_name=REGISTERED_MODEL_NAME if register_model else None,
            skops_trusted_types=[
                "sklearn.calibration._CalibratedClassifier",
                "sklearn.calibration._SigmoidCalibration",
                # skops >= 0.16 also flags tree node storage (tree-based models).
                # Safe here: the model was trained in this same run.
                "sklearn.tree._tree.Tree",
            ],
        )

    sys.stderr = _real_stderr

    # Log a clickable run URL using the external address when available.
    _ext = os.environ.get("MLFLOW_EXTERNAL_URL", mlflow.get_tracking_uri())
    _exp_id = run.info.experiment_id
    _run_id = run.info.run_id
    log = logging.getLogger(__name__)
    log.info("🏃 View run at: %s/#/experiments/%s/runs/%s", _ext, _exp_id, _run_id)
    log.info("🧪 View experiment at: %s/#/experiments/%s", _ext, _exp_id)

    return {
        "best_model": best_model_name,
        "test_mcc": float(best_row["Test MCC"]),
        "test_precision": float(best_row["Test Precision"]),
        "test_sensitivity": float(best_row["Test Sensitivity"]),
        "test_specificity": float(best_row["Test Specificity"]),
    }


if __name__ == "__main__":
    print(run_pipeline())
