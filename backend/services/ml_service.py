"""
ML service — orchestrates dataset loading, training, evaluation via the active plugin.
This is a thin orchestrator; all ML logic lives in the plugin.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import numpy as np

from core.config import get_settings
from core.logger import get_logger
from services.dataset_service import _load_dataframe, get_dataset_meta
from services.experiment_tracker import save_run
from services.model_registry import save_model
from services.training_manager import TrainingManager

logger = get_logger("ml_service")


async def run_training_job(
    dataset_id: str,
    target_column: str,
    model_type: str,
    hyperparameters: Dict[str, Any],
    test_size: float,
    random_state: int,
    manager: TrainingManager,
    task_id: str,
    pipeline_config: Any = None,
    use_optuna: bool = True,
) -> None:
    """Background task — run in executor to avoid blocking event loop."""
    loop = asyncio.get_running_loop()
    try:
        await loop.run_in_executor(
            None,
            _blocking_train,
            dataset_id, target_column, model_type, hyperparameters,
            test_size, random_state, manager, task_id, pipeline_config, use_optuna,
        )
    except Exception as exc:
        logger.error("Training job failed", extra={"task_id": task_id, "error": str(exc)})
        manager.release_lock(failed=True, error=str(exc))
        await manager.broadcast({
            "event": "error",
            "data": {
                "error_type": type(exc).__name__,
                "message": str(exc),
                "traceback_safe": repr(exc),
            },
        })


def _blocking_train(
    dataset_id: str,
    target_column: str,
    model_type: str,
    hyperparameters: Dict[str, Any],
    test_size: float,
    random_state: int,
    manager: TrainingManager,
    task_id: str,
    pipeline_config: Any = None,
    use_optuna: bool = True,
) -> None:
    from plugins import get_plugin

    settings = get_settings()
    plugin = get_plugin(settings.default_plugin)
    run_id = str(uuid.uuid4())

    def progress_callback(step_name: str, step_number: int, total_steps: int, metrics: dict) -> None:
        manager.update_progress(step_name, step_number, total_steps, metrics)
        manager.emit_log("INFO", f"[{step_name}] step {step_number}/{total_steps}")

    loop = asyncio.new_event_loop()

    def emit(payload: dict) -> None:
        main_loop = manager._main_loop
        if main_loop and main_loop.is_running():
            asyncio.run_coroutine_threadsafe(manager.broadcast(payload), main_loop)

    try:
        loop.run_until_complete(
            manager.broadcast({"event": "started", "data": {"task_id": task_id, "model_type": model_type, "dataset_id": dataset_id}})
        )
    except Exception:
        pass

    meta = get_dataset_meta(dataset_id)
    df = _load_dataframe(dataset_id)

    # Save df temporarily for plugin
    import tempfile, pandas as pd
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
        df.to_csv(tmp.name, index=False)
        tmp_path = tmp.name

    try:
        if pipeline_config is not None:
            # ── Custom Train path ─────────────────────────────────────────────
            manager.update_progress("Custom pipeline: loading data", 1, 6, {})
            from services.custom_preprocessor import preprocess_with_config
            prep = preprocess_with_config(
                df=df,
                target_column=target_column,
                config=pipeline_config,
                model_type=model_type,
                random_state=random_state,
                progress_callback=progress_callback,
            )
            X_train       = prep["X_train"]
            X_test        = prep["X_test"]
            y_train       = prep["y_train"]
            y_test        = prep["y_test"]
            feature_names = prep["feature_names"]
            label_encoder = prep["label_encoder"]
            cv_results    = prep.get("cv_results")
            class_weight  = prep.get("class_weight")
            class_names   = prep.get("class_names", ["Normal", "Attack"])

            # Broadcast cv results if available
            if cv_results:
                emit({"event": "cv_results", "data": cv_results})

            manager.update_progress("Training model", 3, 6, {})
            num_classes = int(pd.Series(y_train).nunique())
            resolved_mode = prep.get("mode") or ("multiclass" if num_classes > 2 else "binary")
            if not use_optuna and hyperparameters:
                from plugins.xai_ids_plugin import _build_model
                trained_model = _build_model(model_type, hyperparameters, random_state, num_classes=num_classes)
                if class_weight and hasattr(trained_model, "class_weight"):
                    trained_model.set_params(class_weight=class_weight)
                trained_model.fit(X_train, y_train)
                train_meta = {
                    "best_params": hyperparameters,
                    "duration": 0.0,
                    "class_names": class_names,
                    "mode": resolved_mode,
                    "scaler": prep.get("scaler"),
                    "selector": prep.get("selector"),
                    "le_dict": prep.get("le_dict", {}),
                    "original_columns": prep.get("original_columns", feature_names),
                    "label_encoder": label_encoder,
                    "target_column": target_column,
                }
            else:
                manager.update_progress("Running Optuna on custom-preprocessed data", 3, 6, {})
                from app.training import train_model  # type: ignore
                trained_model, best_params, duration = train_model(X_train, y_train, model_type=model_type, mode=resolved_mode)
                train_meta = {
                    "best_params": best_params,
                    "duration": duration,
                    "class_names": class_names,
                    "mode": resolved_mode,
                    "scaler": prep.get("scaler"),
                    "selector": prep.get("selector"),
                    "le_dict": prep.get("le_dict", {}),
                    "original_columns": prep.get("original_columns", feature_names),
                    "label_encoder": label_encoder,
                    "target_column": target_column,
                }
        else:
            # ── Quick Train path (leakage-free) ───────────────────────────────
            manager.update_progress("Loading and splitting data", 1, 6, {})
            import inspect
            sig = inspect.signature(plugin.load_data)
            if "test_size" in sig.parameters:
                X_train, X_test, y_train, y_test, feature_names, label_encoder = plugin.load_data(
                    tmp_path, target_column, test_size=test_size, random_state=random_state
                )
            else:
                X_train, X_test, y_train, y_test, feature_names, label_encoder = plugin.load_data(
                    tmp_path, target_column
                )
            cv_results = None
            class_weight = None
            manager.update_progress("Preprocessing complete", 2, 6, {})

            manager.update_progress("Training model", 3, 6, {})
            trained_model, train_meta = plugin.train(
                X_train, y_train, model_type, hyperparameters, progress_callback
            )
            class_names = train_meta.get("class_names", ["Normal", "Attack"])

        manager.update_progress("Evaluating on held-out test split", 4, 6, {})
        import inspect as _inspect
        eval_sig = _inspect.signature(plugin.evaluate)
        if "class_names" in eval_sig.parameters:
            eval_result = plugin.evaluate(trained_model, X_test, y_test, feature_names, class_names=class_names)
        else:
            eval_result = plugin.evaluate(trained_model, X_test, y_test, feature_names)
        manager.update_progress("Saving model and tracking run", 5, 6, {})

        bundle = {
            "model":            trained_model,
            "feature_names":    list(feature_names),
            "selected_features": list(feature_names),
            "class_names":      train_meta.get("class_names", class_names),
            "mode":             train_meta.get("mode", "binary"),
            "target_column":    train_meta.get("target_column", target_column),
            "label_encoder":    train_meta.get("label_encoder", label_encoder),
            "scaler":           train_meta.get("scaler"),
            "selector":         train_meta.get("selector"),
            "le_dict":          train_meta.get("le_dict", {}),
            "original_columns": train_meta.get("original_columns", list(feature_names)),
            "model_type":       model_type,
            "X_train_sample":   X_train.values[:500] if hasattr(X_train, "values") else np.array(X_train)[:500],
        }

        metrics = eval_result.get("metrics", {})
        resolved_hparams = hyperparameters or train_meta.get("best_params", {})
        model_metadata = {
            "dataset_id":       dataset_id,
            "dataset_filename": meta["filename"],
            "target_column":    target_column,
            "mode":             bundle["mode"],
            "class_names":      bundle["class_names"],
            "accuracy":         metrics.get("accuracy"),
            "f1_score":         metrics.get("f1_score"),
            "precision":        metrics.get("precision"),
            "recall":           metrics.get("recall"),
            "roc_auc":          metrics.get("roc_auc"),
            "false_positive_rate": metrics.get("false_positive_rate"),
            "hyperparameters":  resolved_hparams,
            "feature_names":    list(feature_names),
            "feature_count":    len(feature_names),
            "full_metrics":     eval_result,
            "pipeline_config":  pipeline_config.model_dump() if pipeline_config else None,
            "cv_results":       cv_results,
            "training_mode":    "custom" if pipeline_config else "quick",
        }
        saved_model_id = save_model(bundle, model_type, run_id, model_metadata)

        run_record = {
            "run_id": run_id,
            "model_id": saved_model_id,
            "timestamp": datetime.now(tz=timezone.utc).isoformat(),
            "model_type": model_type,
            "mode": bundle["mode"],
            "target_column": target_column,
            "dataset_id": dataset_id,
            "dataset_filename": meta["filename"],
            "dataset_row_count": meta["rows"],
            "hyperparameters": resolved_hparams,
            "accuracy": metrics.get("accuracy", 0.0),
            "f1_score": metrics.get("f1_score", 0.0),
            "precision": metrics.get("precision", 0.0),
            "recall": metrics.get("recall", 0.0),
            "false_positive_rate": metrics.get("false_positive_rate"),
            "training_duration_seconds": train_meta.get("duration", 0.0),
            "roc_auc": metrics.get("roc_auc"),
            "confusion_matrix": eval_result.get("confusion_matrix"),
            "classification_report": eval_result.get("classification_report"),
            "feature_names": list(feature_names),
            "training_config": {
                "test_size": test_size,
                "random_state": random_state,
                "use_optuna": use_optuna,
                "training_mode": "custom" if pipeline_config else "quick",
                "pipeline_config": pipeline_config.model_dump() if pipeline_config else None,
            },
        }
        save_run(run_record)
        try:
            from tracking.mlflow_tracker import log_training_run
            from tracking.json_tracker import save_json_experiment
            mlflow_run_id = log_training_run(
                run_record=run_record,
                model_bundle=bundle,
                eval_result=eval_result,
                model_id=saved_model_id,
            )
            if mlflow_run_id:
                run_record["mlflow_run_id"] = mlflow_run_id
            save_json_experiment(run_record)
        except Exception as track_exc:
            logger.warning("Experiment tracking extension warning", extra={"error": str(track_exc)})
        manager.update_progress("Complete", 6, 6, metrics)
        # Pass model_id and run_id so the complete broadcast includes them
        manager.release_lock(failed=False, model_id=saved_model_id, run_id=run_id)

    finally:
        Path(tmp_path).unlink(missing_ok=True)
        loop.close()
