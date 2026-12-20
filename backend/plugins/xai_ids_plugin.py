"""
XAI-IDS Plugin — implements BaseMLPlugin using xai-nids/backend/app/ logic.
Supports UNSW-NB15 binary and multiclass classification without target leakage.
"""
from __future__ import annotations

import os
import sys
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from core.logger import get_logger
from plugins.base_plugin import BaseMLPlugin

logger = get_logger("xai_ids_plugin")

_APP_PATH = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "app"))
if _APP_PATH not in sys.path:
    sys.path.insert(0, _APP_PATH)

_ML_CORE = os.getenv("ML_CORE_PATH", "")
if _ML_CORE and _ML_CORE not in sys.path:
    sys.path.insert(0, os.path.normpath(_ML_CORE))

try:
    from preprocessing import preprocess_train_test, preprocess_input  # type: ignore
    from training import train_model  # type: ignore
    from evaluation import evaluate_model  # type: ignore
    import shap as _shap  # type: ignore
    import lime.lime_tabular as _lime_tab  # type: ignore
    _IMPORTS_OK = True
except ImportError as _import_err:
    _IMPORTS_OK = False
    logger.error("Plugin import failed", extra={"error": str(_import_err)})


class XAIIDSPlugin(BaseMLPlugin):
    plugin_name = "xai_ids"
    plugin_version = "3.0.0"
    supported_models = ["random_forest", "xgboost"]

    def __init__(self) -> None:
        if not _IMPORTS_OK:
            raise RuntimeError(
                "XAIIDSPlugin failed to import dependencies. "
                "Ensure backend/app/ is accessible."
            )
        self._last_prep_artifacts: Dict[str, Any] = {}

    def get_model_config(self, model_type: str) -> Dict[str, Any]:
        configs: Dict[str, Dict[str, Any]] = {
            "random_forest": {
                "n_estimators": {"type": "int", "default": 100, "min": 10, "max": 500, "description": "Number of trees"},
                "max_depth": {"type": "int", "default": 10, "min": 2, "max": 30, "description": "Max tree depth"},
                "min_samples_split": {"type": "int", "default": 2, "min": 2, "max": 20, "description": "Min samples to split node"},
                "min_samples_leaf": {"type": "int", "default": 1, "min": 1, "max": 10, "description": "Min samples in leaf"},
                "max_features": {"type": "categorical", "default": "sqrt", "options": ["sqrt", "log2"], "description": "Features per split"},
            },
            "xgboost": {
                "n_estimators": {"type": "int", "default": 100, "min": 10, "max": 500, "description": "Number of boosting rounds"},
                "max_depth": {"type": "int", "default": 6, "min": 2, "max": 15, "description": "Max tree depth"},
                "learning_rate": {"type": "float", "default": 0.1, "min": 0.01, "max": 0.3, "description": "Learning rate (eta)"},
                "subsample": {"type": "float", "default": 0.8, "min": 0.5, "max": 1.0, "description": "Row subsampling ratio"},
                "colsample_bytree": {"type": "float", "default": 0.8, "min": 0.5, "max": 1.0, "description": "Column subsampling ratio"},
            },
        }
        if model_type not in configs:
            raise ValueError(f"Unknown model type: {model_type}. Supported: {self.supported_models}")
        return configs[model_type]

    def load_data(
        self, filepath: str, target_column: str, test_size: Optional[float] = None, random_state: Optional[int] = None, mode: Optional[str] = None
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, List[str], Optional[Any]]:
        from core.config import get_settings
        settings = get_settings()

        df = pd.read_csv(filepath)
        if target_column not in df.columns:
            raise ValueError(f"Target column '{target_column}' not found in dataset columns: {df.columns.tolist()}")

        resolved_mode = mode
        if resolved_mode is None:
            if target_column.lower() in ("attack_cat", "attack_category") and df[target_column].nunique() > 2:
                resolved_mode = "multiclass"
            elif df[target_column].nunique() > 2:
                resolved_mode = "multiclass"
            else:
                resolved_mode = "binary"

        prep = preprocess_train_test(
            df,
            target_column=target_column,
            mode=resolved_mode,
            test_size=test_size if test_size is not None else settings.test_size,
            random_state=random_state if random_state is not None else settings.random_state,
            max_rfe_features=30,
        )
        self._last_prep_artifacts = {
            "scaler": prep.get("scaler"),
            "selector": prep.get("selector"),
            "le_dict": prep.get("le_dict", {}),
            "original_columns": prep.get("original_columns", prep["feature_names"]),
            "class_names": prep.get("class_names", ["Normal", "Attack"]),
            "label_encoder": prep.get("label_encoder"),
            "mode": prep.get("mode", resolved_mode),
            "target_column": prep.get("target_column", target_column),
        }
        return (
            prep["X_train"],
            prep["X_test"],
            prep["y_train"],
            prep["y_test"],
            prep["feature_names"],
            prep.get("label_encoder"),
        )

    def preprocess(
        self, X_train: pd.DataFrame, X_test: pd.DataFrame
    ) -> Tuple[pd.DataFrame, pd.DataFrame, Any]:
        return X_train, X_test, None

    def train(
        self,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        model_type: str,
        hyperparameters: Dict[str, Any],
        progress_callback: Callable[[str, int, int, dict], None],
    ) -> Tuple[Any, Dict[str, Any]]:
        from config import RANDOM_STATE  # type: ignore

        num_classes = int(pd.Series(y_train).nunique())
        mode = self._last_prep_artifacts.get("mode") or ("multiclass" if num_classes > 2 else "binary")
        class_names = self._last_prep_artifacts.get("class_names") or (
            ["Normal", "Attack"] if num_classes <= 2 else [str(c) for c in sorted(pd.Series(y_train).unique())]
        )

        progress_callback("Initializing training pipeline", 1, 3, {})
        start = time.time()
        if hyperparameters:
            progress_callback("Training with provided hyperparameters", 2, 3, {})
            model = _build_model(model_type, hyperparameters, RANDOM_STATE, num_classes=num_classes)
            model.fit(X_train, y_train)
            best_params = hyperparameters
        else:
            progress_callback("Running Optuna hyperparameter search", 2, 3, {})
            model, best_params, _ = train_model(X_train, y_train, model_type=model_type, mode=mode)

        duration = round(time.time() - start, 2)
        progress_callback("Training complete", 3, 3, {})

        return model, {
            "best_params": best_params,
            "duration": duration,
            "class_names": class_names,
            "mode": mode,
            "scaler": self._last_prep_artifacts.get("scaler"),
            "selector": self._last_prep_artifacts.get("selector"),
            "le_dict": self._last_prep_artifacts.get("le_dict", {}),
            "original_columns": self._last_prep_artifacts.get("original_columns", list(X_train.columns)),
            "label_encoder": self._last_prep_artifacts.get("label_encoder"),
            "target_column": self._last_prep_artifacts.get("target_column"),
        }

    def evaluate(
        self,
        model: Any,
        X_test: pd.DataFrame,
        y_test: pd.Series,
        feature_names: List[str],
        class_names: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        resolved_classes = class_names or self._last_prep_artifacts.get("class_names") or ["Normal", "Attack"]
        result = evaluate_model(model, X_test, y_test, class_names=resolved_classes)

        feat_imp: List[Dict[str, Any]] = []
        if hasattr(model, "feature_importances_"):
            importances = model.feature_importances_
            feat_imp = sorted(
                [
                    {"feature": feature_names[i], "importance": round(float(importances[i]), 6)}
                    for i in range(min(len(feature_names), len(importances)))
                ],
                key=lambda x: x["importance"],
                reverse=True,
            )

        return {
            "metrics": result["metrics"],
            "confusion_matrix": result["confusion_matrix"],
            "classification_report": result["classification_report"],
            "roc_curve": result.get("roc_curve"),
            "precision_recall_curve": result.get("precision_recall_curve"),
            "feature_importance": feat_imp,
            "class_names": resolved_classes,
        }

    def predict(
        self,
        model: Any,
        input_rows: List[Dict[str, Any]],
        feature_names: List[str],
        class_names: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        c_names = class_names or ["Normal", "Attack"]
        df = pd.DataFrame(input_rows)
        for f in feature_names:
            if f not in df.columns:
                df[f] = 0
        df = df[feature_names]
        df = df.apply(pd.to_numeric, errors="coerce").fillna(0)

        preds = model.predict(df)
        proba = model.predict_proba(df) if hasattr(model, "predict_proba") else None

        results = []
        for i in range(len(preds)):
            idx = int(preds[i])
            label = c_names[idx] if idx < len(c_names) else str(idx)
            conf = None
            prob_dict: Dict[str, float] = {}
            if proba is not None:
                conf = round(float(np.max(proba[i])), 4)
                for j, cn in enumerate(c_names):
                    if j < proba.shape[1]:
                        prob_dict[cn] = round(float(proba[i][j]), 4)
            results.append({
                "input": input_rows[i],
                "prediction": label,
                "confidence": conf,
                "class_probabilities": prob_dict,
            })
        return results

    def explain(
        self,
        model: Any,
        input_row: Dict[str, Any],
        X_background: pd.DataFrame,
        feature_names: List[str],
        method: str,
        max_display: int,
        shap_max_rows: int,
    ) -> Dict[str, Any]:
        from services.explainability_service import _compute_shap, _compute_lime

        df_row = pd.DataFrame([input_row])
        for f in feature_names:
            if f not in df_row.columns:
                df_row[f] = 0
        df_row = df_row[feature_names]
        df_row = df_row.apply(pd.to_numeric, errors="coerce").fillna(0)

        result: Dict[str, Any] = {"method_used": method}
        class_names = ["Normal", "Attack"]

        if method in ("shap", "both"):
            shap_result, sampled = _compute_shap(model, df_row, X_background, feature_names, class_names, max_display, shap_max_rows)
            shap_result["sampled_for_performance"] = sampled
            result["shap"] = shap_result

        if method in ("lime", "both"):
            result["lime"] = _compute_lime(model, df_row, X_background, feature_names, class_names, max_display)

        return result


def _build_model(model_type: str, params: Dict[str, Any], random_state: int, num_classes: int = 2) -> Any:
    if model_type == "random_forest":
        from sklearn.ensemble import RandomForestClassifier
        p = {**params, "random_state": random_state, "n_jobs": -1}
        return RandomForestClassifier(**p)
    elif model_type == "xgboost":
        from xgboost import XGBClassifier
        p = {**params, "random_state": random_state, "n_jobs": -1}
        if num_classes > 2:
            p.setdefault("objective", "multi:softprob")
            p.setdefault("num_class", num_classes)
            p.setdefault("eval_metric", "mlogloss")
        else:
            p.setdefault("objective", "binary:logistic")
            p.setdefault("eval_metric", "logloss")
        return XGBClassifier(**p)
    raise ValueError(f"Unknown model type: {model_type}")
