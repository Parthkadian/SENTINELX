"""Model list, metrics, load, delete endpoints."""
from __future__ import annotations

import math
from typing import Any

from fastapi import APIRouter

from schemas.metrics import LoadModelResponse, DeleteModelResponse
from services import model_registry

router = APIRouter()


def _sanitize(obj: Any) -> Any:
    """Recursively replace NaN/Inf floats with None so JSON serialization won't fail."""
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    if isinstance(obj, dict):
        return {k: _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize(v) for v in obj]
    return obj


@router.get("/models/list")
async def list_models():
    from plugins import list_plugins, get_all_supported_models
    models = model_registry.list_models()
    return {
        "models": models,
        "total": len(models),
        "available_model_types": get_all_supported_models(),
        "plugins": list_plugins(),
    }


@router.get("/models/{model_id}/metrics")
async def get_metrics(model_id: str):
    bundle = model_registry.load_model(model_id)
    # Try to get full metrics from meta file first
    from pathlib import Path
    import json
    from core.config import get_settings
    meta_path = Path(get_settings().model_save_dir) / f"{model_id}_meta.json"
    full_metrics: dict = {}
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            full_metrics = meta.get("full_metrics", {})
        except Exception:
            pass

    metrics = full_metrics.get("metrics", bundle.get("metrics", {}))
    cm = full_metrics.get("confusion_matrix", [])
    feat_imp = full_metrics.get("feature_importance") or full_metrics.get("feature_importances") or []
    if not feat_imp:
        model_obj = bundle.get("model")
        fnames = bundle.get("feature_names") or []
        if model_obj is not None and hasattr(model_obj, "feature_importances_"):
            try:
                imps = model_obj.feature_importances_
                feat_imp = sorted(
                    [
                        {"feature": str(fnames[i]) if i < len(fnames) else f"f{i}", "importance": round(float(imps[i]), 6)}
                        for i in range(len(imps))
                    ],
                    key=lambda x: x["importance"],
                    reverse=True,
                )
            except Exception:
                feat_imp = []
    roc_curve = full_metrics.get("roc_curve")
    pr_curve = full_metrics.get("precision_recall_curve")

    return _sanitize({
        "model_id": model_id,
        "accuracy": metrics.get("accuracy"),
        "f1_score": metrics.get("f1_score"),
        "precision": metrics.get("precision"),
        "recall": metrics.get("recall"),
        "roc_auc": metrics.get("roc_auc"),
        "false_positive_rate": metrics.get("false_positive_rate"),
        "confusion_matrix": cm,
        "roc_curve": roc_curve,
        "precision_recall_curve": pr_curve,
        "classification_report": full_metrics.get("classification_report"),
        "feature_importance": feat_imp,
        "class_names": bundle.get("class_names", []),
    })


@router.post("/models/{model_id}/load", response_model=LoadModelResponse)
async def load_model(model_id: str):
    model_registry.load_model(model_id)  # loads into cache
    return LoadModelResponse(loaded=True, model_id=model_id)


@router.post("/models/{model_id}/activate", response_model=LoadModelResponse)
async def activate_model(model_id: str):
    model_registry.set_active_model(model_id)
    return LoadModelResponse(loaded=True, model_id=model_id)


@router.delete("/models/{model_id}", response_model=DeleteModelResponse)
async def delete_model(model_id: str):
    model_registry.delete_model(model_id)
    return DeleteModelResponse(deleted=True, model_id=model_id)
