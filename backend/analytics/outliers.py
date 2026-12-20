"""
IQR Outlier Detection — computes Q1, Q3, IQR, lower/upper bounds,
and outlier counts & percentages per numerical feature.
"""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd


def detect_iqr_outliers(
    df: pd.DataFrame,
    iqr_multiplier: float = 1.5,
) -> Dict[str, Any]:
    """Perform IQR-based outlier detection across all numerical features."""
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    features_report: List[Dict[str, Any]] = []
    total_outliers = 0

    for col in numeric_cols:
        s = pd.to_numeric(df[col], errors="coerce").replace([np.inf, -np.inf], np.nan).dropna()
        n = len(s)
        if n == 0:
            continue
        q1 = float(s.quantile(0.25))
        q3 = float(s.quantile(0.75))
        iqr = q3 - q1
        lower = q1 - iqr_multiplier * iqr
        upper = q3 + iqr_multiplier * iqr
        outlier_mask = (s < lower) | (s > upper)
        count = int(outlier_mask.sum())
        pct = round((count / n) * 100.0, 2)
        total_outliers += count

        features_report.append({
            "feature": str(col),
            "q1": round(q1, 4),
            "q3": round(q3, 4),
            "iqr": round(iqr, 4),
            "lower_bound": round(lower, 4),
            "upper_bound": round(upper, 4),
            "outlier_count": count,
            "outlier_pct": pct,
            "sample_count": n,
        })

    features_report.sort(key=lambda x: (x["outlier_pct"], x["outlier_count"]), reverse=True)
    top_outlier_features = [f for f in features_report if f["outlier_count"] > 0][:15]

    return {
        "iqr_multiplier": iqr_multiplier,
        "features_analyzed": len(features_report),
        "features_with_outliers": sum(1 for f in features_report if f["outlier_count"] > 0),
        "total_outlier_cells": total_outliers,
        "features": features_report,
        "top_outlier_features": top_outlier_features,
    }
