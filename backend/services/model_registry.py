"""
Model registry — scan MODEL_SAVE_DIR on every list call, load/save artifacts.
Naming: {model_type}_{YYYYMMDD_HHMMSS}_{run_id[:8]}.pkl
"""
from __future__ import annotations

import json
import pickle
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from core.config import get_settings
from core.exceptions import ModelNotFoundError
from core.logger import get_logger

logger = get_logger("model_registry")

# In-memory cache: model_id -> loaded bundle
_loaded_models: Dict[str, Any] = {}
_active_model_id: Optional[str] = None


def _active_model_file() -> Path:
    return _model_dir() / ".active_model"


def get_active_model_id() -> Optional[str]:
    global _active_model_id
    if _active_model_id and _pkl_path(_active_model_id).exists():
        return _active_model_id
    af = _active_model_file()
    if af.exists():
        candidate = af.read_text(encoding="utf-8").strip()
        if candidate and _pkl_path(candidate).exists():
            _active_model_id = candidate
            return candidate
    # Fallback: prefer latest model if any exist
    pkls = sorted(_model_dir().glob("*.pkl"), key=lambda p: p.stat().st_mtime, reverse=True)
    if pkls:
        _active_model_id = pkls[0].stem
        return _active_model_id
    return None


def set_active_model(model_id: str) -> dict:
    global _active_model_id
    bundle = load_model(model_id)
    _active_model_id = model_id
    try:
        _active_model_file().write_text(model_id, encoding="utf-8")
    except Exception as exc:
        logger.warning("Could not persist active model pointer", extra={"error": str(exc)})
    return bundle


def _model_dir() -> Path:
    p = Path(get_settings().model_save_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _pkl_path(model_id: str) -> Path:
    return _model_dir() / f"{model_id}.pkl"


def _meta_path(model_id: str) -> Path:
    return _model_dir() / f"{model_id}_meta.json"


def list_models() -> list[dict]:
    """Scan MODEL_SAVE_DIR every call — never stale."""
    result = []
    for pkl in sorted(_model_dir().glob("*.pkl")):
        model_id = pkl.stem
        meta_p = _meta_path(model_id)
        meta: dict = {}
        if meta_p.exists():
            try:
                meta = json.loads(meta_p.read_text(encoding="utf-8"))
            except Exception:
                pass

        # Backfill feature_names from bundle if missing in meta (one-time migration)
        if not meta.get("feature_names"):
            try:
                import pickle as _pickle
                with open(pkl, "rb") as f:
                    bundle = _pickle.load(f)
                fn = bundle.get("feature_names", [])
                if fn:
                    meta["feature_names"] = list(fn)
                    meta["feature_count"] = len(fn)
                    if meta_p.exists():
                        meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
            except Exception:
                pass

        active_id = get_active_model_id()
        result.append({
            "model_id": model_id,
            "model_type": meta.get("model_type", "unknown"),
            "run_id": meta.get("run_id", model_id),
            "created_at": meta.get("created_at", ""),
            "dataset_id": meta.get("dataset_id"),
            "dataset_filename": meta.get("dataset_filename"),
            "target_column": meta.get("target_column"),
            "mode": meta.get("mode", "binary"),
            "class_names": meta.get("class_names", ["Normal", "Attack"]),
            "accuracy": meta.get("accuracy"),
            "f1_score": meta.get("f1_score"),
            "precision": meta.get("precision") or (meta.get("full_metrics", {}).get("metrics", {}) or {}).get("precision"),
            "recall": meta.get("recall") or (meta.get("full_metrics", {}).get("metrics", {}) or {}).get("recall"),
            "roc_auc": meta.get("roc_auc") or (meta.get("full_metrics", {}).get("metrics", {}) or {}).get("roc_auc"),
            "false_positive_rate": meta.get("false_positive_rate") or (meta.get("full_metrics", {}).get("metrics", {}) or {}).get("false_positive_rate"),
            "hyperparameters": meta.get("hyperparameters"),
            "feature_names": meta.get("feature_names", []),
            "feature_count": meta.get("feature_count"),
            "is_loaded": model_id in _loaded_models,
            "is_active": model_id == active_id,
        })
    return result


def save_model(bundle: dict, model_type: str, run_id: str, metadata: dict) -> str:
    ts = datetime.now(tz=timezone.utc).strftime("%Y%m%d_%H%M%S")
    model_id = f"{model_type}_{ts}_{run_id[:8]}"

    pkl_p = _pkl_path(model_id)
    with open(pkl_p, "wb") as f:
        pickle.dump(bundle, f, protocol=pickle.HIGHEST_PROTOCOL)

    meta = {
        "model_id": model_id,
        "model_type": model_type,
        "run_id": run_id,
        "created_at": datetime.now(tz=timezone.utc).isoformat(),
        **metadata,
    }
    _meta_path(model_id).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    _loaded_models[model_id] = bundle
    set_active_model(model_id)
    logger.info("Model saved", extra={"model_id": model_id})
    return model_id


def _patch_sklearn_compat(bundle: dict) -> dict:
    """Backfill attributes added in newer scikit-learn (1.4–1.8) for 1.3.x pickled models."""
    def _patch_estimator(est: Any) -> None:
        if est is None:
            return
        if not hasattr(est, "monotonic_cst") and (
            hasattr(est, "tree_") or hasattr(est, "estimators_") or "Classifier" in type(est).__name__
        ):
            try:
                est.monotonic_cst = None
            except Exception:
                pass
        if hasattr(est, "estimators_") and isinstance(est.estimators_, (list, tuple)):
            for child in est.estimators_:
                _patch_estimator(child)

    _patch_estimator(bundle.get("model"))
    _patch_estimator(bundle.get("selector"))
    return bundle


def load_model(model_id: str) -> dict:
    if model_id in _loaded_models:
        return _loaded_models[model_id]
    p = _pkl_path(model_id)
    if not p.exists():
        raise ModelNotFoundError(f"Model {model_id} not found", model_id=model_id)
    with open(p, "rb") as f:
        bundle = pickle.load(f)
    bundle = _patch_sklearn_compat(bundle)
    _loaded_models[model_id] = bundle
    logger.info("Model loaded", extra={"model_id": model_id})
    return bundle


def get_model_meta(model_id: str) -> dict:
    """Return the metadata dict stored alongside the model pickle.

    Raises ``ModelNotFoundError`` if neither the pickle nor the metadata
    file exists for this ``model_id``.
    """
    pkl_p  = _pkl_path(model_id)
    meta_p = _meta_path(model_id)

    if not pkl_p.exists() and not meta_p.exists():
        raise ModelNotFoundError(f"Model {model_id} not found", model_id=model_id)

    if meta_p.exists():
        try:
            return json.loads(meta_p.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Could not read meta for %s: %s", model_id, exc)

    # Fallback: return a minimal dict so callers don't crash
    return {"model_id": model_id}


def get_loaded_model(model_id: str) -> Optional[dict]:
    return _loaded_models.get(model_id)


def unload_model(model_id: str) -> None:
    _loaded_models.pop(model_id, None)


def delete_model(model_id: str) -> None:
    global _active_model_id
    p = _pkl_path(model_id)
    if not p.exists():
        raise ModelNotFoundError(f"Model {model_id} not found", model_id=model_id)
    p.unlink(missing_ok=True)
    _meta_path(model_id).unlink(missing_ok=True)
    _loaded_models.pop(model_id, None)
    if _active_model_id == model_id:
        _active_model_id = None
        af = _active_model_file()
        if af.exists() and af.read_text(encoding="utf-8").strip() == model_id:
            af.unlink(missing_ok=True)
    logger.info("Model deleted", extra={"model_id": model_id})


def get_model_metrics(model_id: str) -> dict:
    meta_p = _meta_path(model_id)
    if not meta_p.exists():
        _pkl_path(model_id)  # existence check
        raise ModelNotFoundError(f"Metrics not found for {model_id}", model_id=model_id)
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    return meta.get("full_metrics", {})
