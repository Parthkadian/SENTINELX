"""
Reusable SENTINELX prediction & risk-scoring service.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from core.exceptions import ModelNotFoundError
from core.logger import get_logger
from schemas.aegis import AegisSinglePrediction, RiskLevel
from services.model_registry import get_active_model_id, get_model_meta, load_model

logger = get_logger("prediction_service")


def classify_risk_level(attack_probability: float, predicted_class: str) -> RiskLevel:
    """Map model attack probability & class into SOC severity levels."""
    is_normal = str(predicted_class).strip().lower() in ("normal", "0", "benign")
    if is_normal and attack_probability < 0.35:
        return "LOW"
    if attack_probability >= 0.85:
        return "CRITICAL"
    if attack_probability >= 0.65:
        return "HIGH"
    if attack_probability >= 0.40 or not is_normal:
        return "MEDIUM"
    return "LOW"


def resolve_model(model_id: Optional[str] = None) -> Tuple[str, dict, dict]:
    """Resolve and load either the requested model_id or the active/latest model."""
    resolved_id = model_id or get_active_model_id()
    if not resolved_id:
        raise ModelNotFoundError(
            "No trained model is available. Train or select a model first.",
            model_id="none",
        )
    bundle = load_model(resolved_id)
    meta = get_model_meta(resolved_id)
    return resolved_id, bundle, meta


def _prepare_dataframe_for_model(df_raw: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    """Apply the model's exact preprocessing pipeline, or pass already-selected numeric features."""
    feature_names: List[str] = bundle.get("feature_names", [])
    original_columns: List[str] = bundle.get("original_columns", feature_names)
    scaler = bundle.get("scaler")

    raw_cols = set(df_raw.columns)
    already_selected = (
        scaler is not None
        and set(feature_names).issubset(raw_cols)
        and set(feature_names) != set(original_columns)
        and not any(c in raw_cols for c in original_columns if c not in feature_names)
        and all(pd.api.types.is_numeric_dtype(df_raw[f]) for f in feature_names)
    )
    if already_selected:
        return df_raw[feature_names].apply(pd.to_numeric, errors="coerce").fillna(0)

    from app.preprocessing import preprocess_input  # type: ignore
    return preprocess_input(df_raw, bundle)


def compute_attack_probability(
    proba_row: Optional[np.ndarray],
    pred_idx: int,
    class_names: List[str],
) -> Tuple[float, float, Dict[str, float]]:
    """Compute attack probability, top-class confidence, and class probability map."""
    prob_dict: Dict[str, float] = {}
    if proba_row is None or len(proba_row) == 0:
        pred_label = class_names[pred_idx] if pred_idx < len(class_names) else str(pred_idx)
        is_normal = str(pred_label).strip().lower() in ("normal", "0", "benign")
        atk_p = 0.0 if is_normal else 1.0
        return atk_p, 1.0, {pred_label: 1.0}

    proba_arr = np.asarray(proba_row, dtype=float)
    row_sum = float(np.sum(proba_arr))
    if row_sum > 0:
        proba_arr = proba_arr / row_sum

    for j, cn in enumerate(class_names):
        if j < len(proba_arr):
            prob_dict[str(cn)] = round(float(proba_arr[j]), 4)

    confidence = round(float(np.max(proba_arr)), 4)

    if len(class_names) <= 2:
        # Binary: index 1 is Attack unless Normal is explicitly at index 1
        normal_idx = next((i for i, c in enumerate(class_names) if str(c).lower() in ("normal", "0", "benign")), 0)
        if len(proba_arr) > 1:
            attack_prob = float(1.0 - proba_arr[normal_idx])
        else:
            attack_prob = float(proba_arr[0])
    else:
        normal_idx = next((i for i, c in enumerate(class_names) if str(c).lower() in ("normal", "0", "benign")), None)
        if normal_idx is not None and normal_idx < len(proba_arr):
            attack_prob = float(1.0 - proba_arr[normal_idx])
        else:
            attack_prob = float(np.max(proba_arr))

    attack_prob = round(min(max(attack_prob, 0.0), 1.0), 4)
    return attack_prob, confidence, prob_dict


def predict_records(
    records: List[Dict[str, Any]],
    model_id: Optional[str] = None,
) -> Tuple[str, dict, pd.DataFrame, List[AegisSinglePrediction]]:
    """Run prediction on one or more raw or preprocessed traffic records."""
    resolved_id, bundle, meta = resolve_model(model_id)
    model = bundle["model"]
    class_names: List[str] = [str(c) for c in bundle.get("class_names", ["Normal", "Attack"])]

    df_raw = pd.DataFrame(records)
    X_proc = _prepare_dataframe_for_model(df_raw, bundle)

    raw_preds = model.predict(X_proc)
    proba = model.predict_proba(X_proc) if hasattr(model, "predict_proba") else None
    ts = datetime.now(tz=timezone.utc).isoformat()

    results: List[AegisSinglePrediction] = []
    for i in range(len(raw_preds)):
        idx = int(raw_preds[i])
        pred_label = class_names[idx] if idx < len(class_names) else str(idx)
        proba_row = proba[i] if proba is not None else None
        atk_prob, conf, prob_dict = compute_attack_probability(proba_row, idx, class_names)
        risk = classify_risk_level(atk_prob, pred_label)
        results.append(
            AegisSinglePrediction(
                predicted_class=pred_label,
                attack_probability=atk_prob,
                confidence=conf,
                risk_level=risk,
                class_probabilities=prob_dict,
                model_identifier=resolved_id,
                prediction_timestamp=ts,
            )
        )

    return resolved_id, bundle, X_proc, results
