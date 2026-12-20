"""
Experiment tracker backed by PostgreSQL via SQLAlchemy.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import delete, desc, select

from core.database import experiments_table, get_engine
from core.exceptions import ExperimentNotFoundError
from core.logger import get_logger

logger = get_logger("experiment_tracker")


def save_run(record: Dict[str, Any]) -> str:
    run_id = record.get("run_id") or str(uuid.uuid4())
    values = {
        "run_id": run_id,
        "timestamp": record.get("timestamp", datetime.now(tz=timezone.utc).isoformat()),
        "model_type": record["model_type"],
        "dataset_filename": record["dataset_filename"],
        "dataset_row_count": int(record["dataset_row_count"]),
        "hyperparameters": json.dumps(record.get("hyperparameters", {})),
        "accuracy": float(record["accuracy"]),
        "f1_score": float(record["f1_score"]),
        "precision_score": float(record["precision"]),
        "recall_score": float(record["recall"]),
        "training_duration_seconds": float(record["training_duration_seconds"]),
        "roc_auc": float(record["roc_auc"]) if record.get("roc_auc") is not None else None,
        "confusion_matrix": json.dumps(record["confusion_matrix"]) if record.get("confusion_matrix") else None,
    }
    try:
        engine = get_engine()
        with engine.begin() as conn:
            existing = conn.execute(
                select(experiments_table.c.run_id).where(experiments_table.c.run_id == run_id)
            ).first()
            if existing is not None:
                conn.execute(
                    experiments_table.update()
                    .where(experiments_table.c.run_id == run_id)
                    .values(**values)
                )
            else:
                conn.execute(experiments_table.insert().values(**values))
    except Exception as exc:
        logger.error("Failed to save experiment run", extra={"error": str(exc), "run_id": run_id})
    return run_id


def _row_to_dict(row: Any) -> dict:
    d = dict(row._mapping)
    d["hyperparameters"] = json.loads(d["hyperparameters"])
    if d.get("confusion_matrix"):
        d["confusion_matrix"] = json.loads(d["confusion_matrix"])
    d["precision"] = d.pop("precision_score")
    d["recall"] = d.pop("recall_score")
    return d


def get_all_runs() -> List[dict]:
    engine = get_engine()
    with engine.connect() as conn:
        rows = conn.execute(
            select(experiments_table).order_by(desc(experiments_table.c.timestamp))
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_run(run_id: str) -> dict:
    engine = get_engine()
    with engine.connect() as conn:
        row = conn.execute(
            select(experiments_table).where(experiments_table.c.run_id == run_id)
        ).fetchone()
    if row is None:
        raise ExperimentNotFoundError(f"Experiment {run_id} not found", run_id=run_id)
    return _row_to_dict(row)


def delete_run(run_id: str) -> None:
    engine = get_engine()
    with engine.begin() as conn:
        result = conn.execute(
            delete(experiments_table).where(experiments_table.c.run_id == run_id)
        )
    if result.rowcount == 0:
        raise ExperimentNotFoundError(f"Experiment {run_id} not found", run_id=run_id)
