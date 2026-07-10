# pathogenicity_training_dag.py
#  Description: Pathogenicity prediction TRAINING DAG for the AI Ready Workshop (Module 4).
#  Author: Glen Charlton
#  AI Assistance: This file was developed with the assistance of Claude Opus 4.7 through Junie by Jetbrains.
#  Created: July 2026
#  Source: https://github.com/IntersectAustralia/ai-ready-containers
#  License: See License.txt
#  Details: Mirrors the JupyterLab notebook `02_pathogenicity_prediction_mlflow.ipynb` by reusing the same steps
#  from `vep_pipeline.py`, showing how interactive notebook work migrates to a scheduled, retried Airflow workflow.
#  Hyperparameters are read from Airflow Variables so they can be updated from the UI (Admin > Variables)
#  without touching code:
#    - ``vep_test_size``   – train/test split ratio (default 0.2)
#    - ``vep_n_features``  – top-k features to select (default 10)
#    - ``vep_mcc_threshold`` – minimum acceptable test MCC (default 0.7)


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
DEFAULT_TEST_SIZE = 0.2
DEFAULT_N_FEATURES = 10
DEFAULT_MCC_THRESHOLD = 0.6


@dag(
    dag_id="pathogenicity_training",
    schedule=None,
    start_date=pendulum.datetime(2026, 7, 1, tz="Australia/Sydney"),
    catchup=False,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
    },
    tags=["workshop", "mlflow", "vep", "training"],
)
def pathogenicity_training():
    @task
    def ingest() -> int:
        """Load the variant dataset and report how many rows are available."""
        try:
            warnings.filterwarnings("ignore")
            import vep_pipeline

            log.info("Starting ingest from %s", vep_pipeline.DATASET_PATH)
            df = vep_pipeline.ingest_data()
            if df.empty:
                raise ValueError("Variant dataset is empty")
            log.info(
                "Ingested %d rows  |  class balance: %s",
                len(df),
                df["Significance"].value_counts().to_dict(),
            )
            return len(df)
        except Exception:
            log.exception("ingest task failed")
            traceback.print_exc()
            raise

    @task
    def train(row_count: int) -> dict:
        """Train, evaluate and log the run to MLflow.

        Reads hyperparameters from Airflow Variables so they can be
        changed from the Airflow UI (Admin > Variables) without editing code.
        """
        try:
            warnings.filterwarnings("ignore")
            from airflow.models import Variable

            import vep_pipeline

            test_size = float(Variable.get("vep_test_size", default_var=DEFAULT_TEST_SIZE))
            n_features = int(Variable.get("vep_n_features", default_var=DEFAULT_N_FEATURES))
            log.info(
                "Training on %d rows  |  test_size=%s  n_features=%s",
                row_count, test_size, n_features,
            )

            metrics = vep_pipeline.run_pipeline(
                test_size=test_size,
                n_features=n_features,
            )
            log.info("Pipeline complete  |  metrics=%s", metrics)
            return metrics
        except Exception:
            log.exception("train task failed")
            traceback.print_exc()
            raise

    @task
    def check_quality(metrics: dict) -> None:
        """Fail the run (and trigger retries/alerts) if the model underperforms."""
        try:
            warnings.filterwarnings("ignore")
            from airflow.models import Variable

            mcc_threshold = float(
                Variable.get("vep_mcc_threshold", default_var=DEFAULT_MCC_THRESHOLD)
            )
            log.info(
                "Quality gate  |  test_mcc=%.3f  threshold=%.3f",
                metrics["test_mcc"], mcc_threshold,
            )
            if metrics["test_mcc"] < mcc_threshold:
                raise ValueError(
                    f"test_mcc {metrics['test_mcc']:.3f} below threshold {mcc_threshold}"
                )
            log.info("Quality gate passed")
        except Exception:
            log.exception("check_quality task failed")
            traceback.print_exc()
            raise

    check_quality(train(ingest()))


pathogenicity_training()
