"""
Threat Trend Analysis — attack frequency, normal vs malicious split,
attack category breakdown, and feature-level class comparisons.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from analytics.profiler import detect_columns

_NORMAL_TOKENS = {"normal", "0", "0.0", "benign", "normal."}


def _is_normal_series(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin(_NORMAL_TOKENS)


def analyze_threat_trends(
    df: pd.DataFrame,
    target_column: Optional[str] = None,
    predicted_classes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Analyze attack vs normal frequencies, categories, and feature shifts."""
    label_col, attack_cat_col = detect_columns(df, target_column)
    total = int(len(df))

    if predicted_classes is not None and len(predicted_classes) == total:
        eval_series = pd.Series(predicted_classes, index=df.index)
        normal_mask = _is_normal_series(eval_series)
        source_col = "model_predictions"
    elif label_col and label_col in df.columns:
        normal_mask = _is_normal_series(df[label_col])
        source_col = label_col
    else:
        return {
            "total_records": total,
            "normal_count": total,
            "attack_count": 0,
            "attack_percentage": 0.0,
            "label_source": None,
            "attack_category_distribution": {},
            "feature_trends": [],
            "distribution_comparisons": [],
        }

    normal_count = int(normal_mask.sum())
    attack_count = int(total - normal_count)
    attack_pct = round((attack_count / total * 100.0), 2) if total > 0 else 0.0

    attack_cat_dist: Dict[str, int] = {}
    if attack_cat_col and attack_cat_col in df.columns:
        vc = df[attack_cat_col].fillna("Unknown").astype(str).value_counts()
        attack_cat_dist = {str(k): int(v) for k, v in vc.items()}
    elif predicted_classes is not None:
        vc = pd.Series(predicted_classes).value_counts()
        attack_cat_dist = {str(k): int(v) for k, v in vc.items()}

    # Feature-level trends across normal vs attack
    numeric_cols = [
        c for c in df.select_dtypes(include=[np.number]).columns
        if c not in {label_col, attack_cat_col, "id", "label"}
    ]
    feature_trends: List[Dict[str, Any]] = []
    distribution_comparisons: List[Dict[str, Any]] = []

    if normal_count > 0 and attack_count > 0:
        df_norm = df.loc[normal_mask]
        df_atk = df.loc[~normal_mask]

        for col in numeric_cols[:30]:
            s_norm = pd.to_numeric(df_norm[col], errors="coerce").dropna()
            s_atk = pd.to_numeric(df_atk[col], errors="coerce").dropna()
            if s_norm.empty or s_atk.empty:
                continue
            n_mean = float(s_norm.mean())
            a_mean = float(s_atk.mean())
            denom = abs(n_mean) if abs(n_mean) > 1e-6 else 1.0
            rel_shift_pct = round(((a_mean - n_mean) / denom) * 100.0, 2)
            feature_trends.append({
                "feature": str(col),
                "normal_mean": round(n_mean, 4),
                "attack_mean": round(a_mean, 4),
                "normal_median": round(float(s_norm.median()), 4),
                "attack_median": round(float(s_atk.median()), 4),
                "relative_shift_pct": rel_shift_pct,
                "abs_diff": round(abs(a_mean - n_mean), 4),
            })

        feature_trends.sort(key=lambda x: abs(x["relative_shift_pct"]), reverse=True)

        # Distribution comparisons (binned or quantiles) for top 6 shifting features
        for ft in feature_trends[:6]:
            col = ft["feature"]
            s_norm = pd.to_numeric(df_norm[col], errors="coerce").dropna()
            s_atk = pd.to_numeric(df_atk[col], errors="coerce").dropna()
            distribution_comparisons.append({
                "feature": col,
                "normal_quantiles": {
                    "q10": round(float(s_norm.quantile(0.10)), 4),
                    "q25": round(float(s_norm.quantile(0.25)), 4),
                    "q50": round(float(s_norm.quantile(0.50)), 4),
                    "q75": round(float(s_norm.quantile(0.75)), 4),
                    "q90": round(float(s_norm.quantile(0.90)), 4),
                },
                "attack_quantiles": {
                    "q10": round(float(s_atk.quantile(0.10)), 4),
                    "q25": round(float(s_atk.quantile(0.25)), 4),
                    "q50": round(float(s_atk.quantile(0.50)), 4),
                    "q75": round(float(s_atk.quantile(0.75)), 4),
                    "q90": round(float(s_atk.quantile(0.90)), 4),
                },
            })

    return {
        "total_records": total,
        "normal_count": normal_count,
        "attack_count": attack_count,
        "attack_percentage": attack_pct,
        "label_source": source_col,
        "attack_category_distribution": attack_cat_dist,
        "feature_trends": feature_trends[:20],
        "distribution_comparisons": distribution_comparisons,
    }
