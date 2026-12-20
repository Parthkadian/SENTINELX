"""
Dataset Profiler — structural, statistical, and class/attack_cat profiling
for UNSW-NB15 and arbitrary network traffic CSVs.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def _clean_float(val: Any) -> Optional[float]:
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, 4)
    except Exception:
        return None


def detect_columns(df: pd.DataFrame, target_column: Optional[str] = None) -> tuple[Optional[str], Optional[str]]:
    """Detect binary label column and attack_cat column."""
    label_col = target_column if (target_column and target_column in df.columns) else None
    if label_col is None:
        for c in ("label", "Label", "class", "Class", "target"):
            if c in df.columns:
                label_col = c
                break

    attack_cat_col = None
    for c in ("attack_cat", "attack_category", "Attack_cat"):
        if c in df.columns:
            attack_cat_col = c
            break

    if label_col is None:
        label_col = attack_cat_col
    return label_col, attack_cat_col


def profile_dataset(df: pd.DataFrame, target_column: Optional[str] = None) -> Dict[str, Any]:
    """Compute comprehensive dataset profile without modifying df."""
    row_count = int(df.shape[0])
    column_count = int(df.shape[1])
    duplicate_rows = int(df.duplicated().sum())

    dtypes = {str(col): str(df[col].dtype) for col in df.columns}
    missing_per_col: Dict[str, Dict[str, Any]] = {}
    total_missing = 0
    for col in df.columns:
        miss = int(df[col].isna().sum())
        total_missing += miss
        missing_per_col[str(col)] = {
            "missing_count": miss,
            "missing_pct": round((miss / row_count * 100.0), 2) if row_count > 0 else 0.0,
        }

    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    numerical_stats: List[Dict[str, Any]] = []
    for col in numeric_cols:
        s = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
        if s.empty:
            continue
        numerical_stats.append({
            "feature": str(col),
            "count": int(s.count()),
            "mean": _clean_float(s.mean()),
            "std": _clean_float(s.std()),
            "min": _clean_float(s.min()),
            "q25": _clean_float(s.quantile(0.25)),
            "median": _clean_float(s.median()),
            "q75": _clean_float(s.quantile(0.75)),
            "max": _clean_float(s.max()),
            "skewness": _clean_float(s.skew()),
        })

    cat_cols = df.select_dtypes(include=["object", "category", "string"]).columns.tolist()
    categorical_distributions: Dict[str, Dict[str, Any]] = {}
    for col in cat_cols:
        vc = df[col].fillna("MISSING").astype(str).value_counts()
        categorical_distributions[str(col)] = {
            "unique_count": int(df[col].nunique(dropna=True)),
            "top_values": {str(k): int(v) for k, v in vc.head(15).items()},
        }

    label_col, attack_cat_col = detect_columns(df, target_column)
    class_distribution: Dict[str, int] = {}
    if label_col and label_col in df.columns:
        vc = df[label_col].fillna("MISSING").astype(str).value_counts()
        class_distribution = {str(k): int(v) for k, v in vc.items()}

    attack_category_distribution: Dict[str, int] = {}
    if attack_cat_col and attack_cat_col in df.columns:
        vc = df[attack_cat_col].fillna("Unknown").astype(str).value_counts()
        attack_category_distribution = {str(k): int(v) for k, v in vc.items()}

    return {
        "row_count": row_count,
        "column_count": column_count,
        "dtypes": dtypes,
        "total_missing_values": total_missing,
        "missing_values": missing_per_col,
        "duplicate_rows": duplicate_rows,
        "duplicate_pct": round((duplicate_rows / row_count * 100.0), 2) if row_count > 0 else 0.0,
        "numeric_feature_count": len(numeric_cols),
        "categorical_feature_count": len(cat_cols),
        "numerical_statistics": numerical_stats,
        "categorical_distributions": categorical_distributions,
        "detected_label_column": label_col,
        "detected_attack_cat_column": attack_cat_col,
        "class_distribution": class_distribution,
        "attack_category_distribution": attack_category_distribution,
    }
