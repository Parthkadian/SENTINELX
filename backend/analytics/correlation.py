"""
Correlation Analysis — numerical correlation matrix and strongly correlated pairs.
"""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd


def analyze_correlations(
    df: pd.DataFrame,
    max_features: int = 25,
    strong_threshold: float = 0.70,
) -> Dict[str, Any]:
    """Compute correlation matrix and identify strongly correlated feature pairs."""
    numeric = df.select_dtypes(include=[np.number]).replace([np.inf, -np.inf], np.nan)
    # Drop constant columns (std == 0)
    valid_cols = [c for c in numeric.columns if numeric[c].nunique(dropna=True) > 1]
    if len(valid_cols) < 2:
        return {
            "features": valid_cols,
            "matrix": [],
            "strong_correlations": [],
            "threshold": strong_threshold,
        }

    # Select top features by variance to keep heatmap readable and fast
    if len(valid_cols) > max_features:
        variances = numeric[valid_cols].var().sort_values(ascending=False)
        selected = variances.head(max_features).index.tolist()
    else:
        selected = valid_cols

    corr_df = numeric[selected].corr().fillna(0.0)
    features = [str(c) for c in corr_df.columns]
    matrix = [[round(float(v), 4) for v in row] for row in corr_df.values]

    strong_pairs: List[Dict[str, Any]] = []
    for i in range(len(features)):
        for j in range(i + 1, len(features)):
            r = float(corr_df.iloc[i, j])
            if abs(r) >= strong_threshold:
                strong_pairs.append({
                    "feature_a": features[i],
                    "feature_b": features[j],
                    "correlation": round(r, 4),
                    "abs_correlation": round(abs(r), 4),
                    "direction": "positive" if r >= 0 else "negative",
                })

    strong_pairs.sort(key=lambda x: x["abs_correlation"], reverse=True)

    return {
        "features": features,
        "matrix": matrix,
        "strong_correlations": strong_pairs[:30],
        "threshold": strong_threshold,
    }
