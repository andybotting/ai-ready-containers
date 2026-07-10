#  pathogenicity_inference_dag.py
#  Description: Pathogenicity prediction INFERENCE DAG for the AI Ready Workshop (Module 4).
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt
#  Details: Loads the production model (``@prod`` alias) from MLflow and runs inference
#  on new (unseen) variants from ``inference_dataset.csv``.
#  Configurable via Airflow Variables (Admin > Variables):

import logging
import traceback
import warnings
from datetime import timedelta

import pendulum
from airflow.sdk import dag, task

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Defaults – used when the corresponding Airflow Variable is not set
# ---------------------------------------------------------------------------
DEFAULT_CONFIDENCE_THRESHOLD = 0.5


@dag(
    dag_id="pathogenicity_inference",
    schedule=None,
    start_date=pendulum.datetime(2026, 7, 1, tz="Australia/Sydney"),
    catchup=False,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
    },
    tags=["workshop", "mlflow", "vep", "inference"],
)
def pathogenicity_inference():
    @task
    def load_model() -> str:
        """Load the production model and its preprocessing artifacts.

        Returns the MLflow run_id so downstream tasks can fetch artifacts.
        """
        try:
            warnings.filterwarnings("ignore")
            import mlflow
            import mlflow.sklearn

            import vep_pipeline

            model_uri = f"models:/{vep_pipeline.REGISTERED_MODEL_NAME}@prod"
            log.info("Loading model from %s", model_uri)
            mlflow.sklearn.load_model(model_uri)
            log.info("Model verified at %s", model_uri)

            # retrieve the run_id that produced the prod model version
            client = mlflow.MlflowClient()
            mv = client.get_model_version_by_alias(
                vep_pipeline.REGISTERED_MODEL_NAME, "prod",
            )
            run_id = mv.run_id
            log.info("Using run_id %s", run_id)
            return run_id
        except Exception:
            log.exception("load_model task failed")
            traceback.print_exc()
            raise

    @task
    def predict(model_run_id: str) -> int:
        """Run inference on unseen variants using the registered model.

        The confidence threshold is read from the Airflow Variable
        ``vep_confidence_threshold`` so it can be tuned from the UI.
        """
        try:
            warnings.filterwarnings("ignore")
            import os
            import pickle

            import mlflow
            import mlflow.sklearn
            from airflow.models import Variable

            import vep_pipeline

            confidence_threshold = float(
                Variable.get(
                    "vep_confidence_threshold",
                    default_var=DEFAULT_CONFIDENCE_THRESHOLD,
                )
            )
            log.info("Confidence threshold: %s", confidence_threshold)

            # load model
            model_uri = f"models:/{vep_pipeline.REGISTERED_MODEL_NAME}@prod"
            log.info("Loading model from %s", model_uri)
            model = mlflow.sklearn.load_model(model_uri)

            # load preprocessing artifacts from the training run
            log.info("Downloading artifacts for run %s", model_run_id)
            client = mlflow.MlflowClient()
            artifact_dir = client.download_artifacts(model_run_id, "")
            with open(os.path.join(artifact_dir, "scaler.pkl"), "rb") as f:
                scaler = pickle.load(f)
            with open(os.path.join(artifact_dir, "selector.pkl"), "rb") as f:
                selector = pickle.load(f)
            log.info("Preprocessing artifacts loaded")

            predictions_df = vep_pipeline.predict_new_variants(
                model, scaler, selector,
                confidence_threshold=confidence_threshold,
            )

            output_path = os.path.join(
                os.path.dirname(vep_pipeline.PREDICT_PATH),
                "variants_predictions_output.csv",
            )
            predictions_df.to_csv(output_path, index=False)

            n_positive = int((predictions_df["Predicted_Significance"] == 1).sum())
            log.info(
                "Saved %d predictions to %s  |  threshold=%s  pathogenic=%d",
                len(predictions_df), output_path, confidence_threshold, n_positive,
            )
            return len(predictions_df)
        except Exception:
            log.exception("predict task failed")
            traceback.print_exc()
            raise

    predict(load_model())


pathogenicity_inference()
