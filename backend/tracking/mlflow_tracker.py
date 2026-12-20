"""
MLflow Experiment Tracker — logs parameters, evaluation metrics, model artifacts,
and preprocessing artifacts to persistent MLflow tracking storage (PostgreSQL / FileStore).
"""
from __future__ import annotations

import json
import os
import pickle
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import get_settings
from core.logger import get_logger

logger = get_logger("mlflow_tracker")


def _resolve_tracking_uri_and_artifacts() -> tuple[str, Optional[str]]:
    uri = (get_settings().mlflow_tracking_uri or "./mlruns").strip()
    if uri.startswith(("http://", "https://", "postgresql://", "postgresql+psycopg2://")):
        return uri, None
    if uri.startswith("file://"):
        os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
        return uri, None

    os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
    p = Path(uri).resolve()
    p.mkdir(parents=True, exist_ok=True)
    artifacts = p / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    return p.as_uri(), artifacts.as_uri()


def _configure_mlflow() -> tuple[Any, str]:
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    import mlflow

    uri, artifact_loc = _resolve_tracking_uri_and_artifacts()
    exp_name = get_settings().mlflow_experiment_name or "SENTINELX-NIDS"
    mlflow.set_tracking_uri(uri)

    client = mlflow.tracking.MlflowClient(tracking_uri=uri)
    existing = client.get_experiment_by_name(exp_name)
    if existing is None:
        if artifact_loc:
            client.create_experiment(exp_name, artifact_location=artifact_loc)
        else:
            client.create_experiment(exp_name)
    mlflow.set_experiment(exp_name)
    return mlflow, exp_name


def log_training_run(
    run_record: Dict[str, Any],
    model_bundle: Dict[str, Any],
    eval_result: Dict[str, Any],
    model_id: str,
) -> Optional[str]:
    """Log a SENTINELX training run, metrics, hyperparameters, and artifacts to MLflow."""
    try:
        mlflow, exp_name = _configure_mlflow()
    except Exception as exc:
        logger.warning("MLflow initialization failed, falling back to local file store", extra={"error": str(exc)})
        try:
            import mlflow
            os.environ["MLFLOW_ALLOW_FILE_STORE"] = "true"
            local_p = Path("./mlruns").resolve()
            local_p.mkdir(parents=True, exist_ok=True)
            artifacts = local_p / "artifacts"
            artifacts.mkdir(parents=True, exist_ok=True)
            uri = local_p.as_uri()
            mlflow.set_tracking_uri(uri)
            exp_name = get_settings().mlflow_experiment_name or "SENTINELX-NIDS"
            client = mlflow.tracking.MlflowClient(tracking_uri=uri)
            if client.get_experiment_by_name(exp_name) is None:
                client.create_experiment(exp_name, artifact_location=artifacts.as_uri())
            mlflow.set_experiment(exp_name)
        except Exception as inner_exc:
            logger.error("MLflow fallback failed", extra={"error": str(inner_exc)})
            return None

    run_name = f"{run_record.get('model_type', 'model')}_{model_id[:18]}"
    try:
        with mlflow.start_run(run_name=run_name) as active_run:
            mlflow.set_tags({
                "sentinelx_run_id": str(run_record.get("run_id", "")),
                "model_id": model_id,
                "model_type": str(run_record.get("model_type", "")),
                "dataset_name": str(run_record.get("dataset_filename", "")),
                "mode": str(run_record.get("mode", "binary")),
                "target_column": str(run_record.get("target_column", "label")),
            })

            params: Dict[str, Any] = {
                "model_type": run_record.get("model_type"),
                "dataset_filename": run_record.get("dataset_filename"),
                "dataset_row_count": run_record.get("dataset_row_count"),
                "mode": run_record.get("mode", "binary"),
                "feature_count": len(run_record.get("feature_names", [])),
            }
            for k, v in (run_record.get("hyperparameters") or {}).items():
                params[f"hp_{k}"] = str(v) if not isinstance(v, (int, float, bool, str)) else v
            for k, v in (run_record.get("training_config") or {}).items():
                if k != "pipeline_config":
                    params[f"cfg_{k}"] = str(v) if not isinstance(v, (int, float, bool, str)) else v

            clean_params = {k: str(v)[:240] for k, v in params.items() if v is not None}
            mlflow.log_params(clean_params)

            metrics_to_log: Dict[str, float] = {}
            for mkey in (
                "accuracy", "precision", "recall", "f1_score",
                "roc_auc", "false_positive_rate", "training_duration_seconds",
            ):
                val = run_record.get(mkey)
                if val is not None:
                    try:
                        metrics_to_log[mkey] = float(val)
                    except (TypeError, ValueError):
                        pass
            if metrics_to_log:
                mlflow.log_metrics(metrics_to_log)

            with tempfile.TemporaryDirectory() as tmpdir:
                tmp = Path(tmpdir)

                cm = eval_result.get("confusion_matrix")
                if cm is not None:
                    cm_path = tmp / "confusion_matrix.json"
                    cm_path.write_text(
                        json.dumps({"confusion_matrix": cm, "class_names": model_bundle.get("class_names", [])}, indent=2),
                        encoding="utf-8",
                    )
                    mlflow.log_artifact(str(cm_path), artifact_path="evaluation")

                report = eval_result.get("classification_report")
                if report is not None:
                    rep_path = tmp / "classification_report.json"
                    rep_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
                    mlflow.log_artifact(str(rep_path), artifact_path="evaluation")

                prep_artifacts = {
                    "feature_names": model_bundle.get("feature_names", []),
                    "original_columns": model_bundle.get("original_columns", []),
                    "class_names": model_bundle.get("class_names", []),
                    "scaler": model_bundle.get("scaler"),
                    "selector": model_bundle.get("selector"),
                    "le_dict": model_bundle.get("le_dict", {}),
                    "label_encoder": model_bundle.get("label_encoder"),
                }
                prep_path = tmp / "preprocessing_artifacts.pkl"
                with open(prep_path, "wb") as pf:
                    pickle.dump(prep_artifacts, pf, protocol=pickle.HIGHEST_PROTOCOL)
                mlflow.log_artifact(str(prep_path), artifact_path="preprocessing")

                model_path = tmp / f"{model_id}.pkl"
                with open(model_path, "wb") as mf:
                    pickle.dump(model_bundle.get("model"), mf, protocol=pickle.HIGHEST_PROTOCOL)
                mlflow.log_artifact(str(model_path), artifact_path="model")

                rec_path = tmp / "run_record.json"
                rec_path.write_text(json.dumps(run_record, indent=2, default=str), encoding="utf-8")
                mlflow.log_artifact(str(rec_path), artifact_path="metadata")

            return active_run.info.run_id
    except Exception as exc:
        logger.warning("Failed to log run to MLflow", extra={"error": str(exc)})
        return None


def list_mlflow_runs(max_results: int = 100) -> Dict[str, Any]:
    """Query MLflow experiments & runs for the dashboard and API."""
    try:
        mlflow, exp_name = _configure_mlflow()
        client = mlflow.tracking.MlflowClient()
        exp = client.get_experiment_by_name(exp_name)
        if exp is None:
            return {"experiment_name": exp_name, "tracking_uri": mlflow.get_tracking_uri(), "runs": []}

        runs = client.search_runs(
            experiment_ids=[exp.experiment_id],
            order_by=["attributes.start_time DESC"],
            max_results=max_results,
        )
        items: List[Dict[str, Any]] = []
        for r in runs:
            artifacts = []
            try:
                artifacts = [a.path for a in client.list_artifacts(r.info.run_id)]
            except Exception:
                pass
            items.append({
                "mlflow_run_id": r.info.run_id,
                "run_name": r.info.run_name,
                "status": r.info.status,
                "start_time": r.info.start_time,
                "end_time": r.info.end_time,
                "artifact_uri": r.info.artifact_uri,
                "artifacts": artifacts,
                "tags": dict(r.data.tags),
                "params": dict(r.data.params),
                "metrics": dict(r.data.metrics),
            })
        return {
            "experiment_id": exp.experiment_id,
            "experiment_name": exp_name,
            "tracking_uri": mlflow.get_tracking_uri(),
            "runs": items,
        }
    except Exception as exc:
        logger.warning("Could not query MLflow runs", extra={"error": str(exc)})
        return {
            "experiment_name": get_settings().mlflow_experiment_name,
            "tracking_uri": get_settings().mlflow_tracking_uri,
            "runs": [],
            "error": str(exc),
        }


def get_mlflow_info() -> Dict[str, Any]:
    settings = get_settings()
    uri, _ = _resolve_tracking_uri_and_artifacts()
    return {
        "experiment_name": settings.mlflow_experiment_name,
        "tracking_uri": uri,
    }
