"""
Business Intelligence Orchestrator — combines local dataset analytics
with Groq LLaMA 3.1 aggregated executive summarization.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from analytics.correlation import analyze_correlations
from analytics.outliers import detect_iqr_outliers
from analytics.profiler import profile_dataset
from analytics.trends import analyze_threat_trends
from services.groq_service import get_groq_service


def run_batch_analytics_profile(
    df: pd.DataFrame,
    target_column: Optional[str] = None,
    predicted_classes: Optional[List[str]] = None,
    include_ai_summary: bool = True,
    iqr_multiplier: float = 1.5,
) -> Dict[str, Any]:
    """Run profiling, trend analysis, correlation matrix, IQR outliers, and optional Groq BI."""
    profile = profile_dataset(df, target_column=target_column)
    trends = analyze_threat_trends(df, target_column=target_column, predicted_classes=predicted_classes)
    correlation = analyze_correlations(df)
    outliers = detect_iqr_outliers(df, iqr_multiplier=iqr_multiplier)

    result: Dict[str, Any] = {
        "generated_at": datetime.now(tz=timezone.utc).isoformat(),
        "profile": profile,
        "trends": trends,
        "correlation": correlation,
        "outliers": outliers,
        "business_intelligence": None,
    }

    if include_ai_summary:
        groq = get_groq_service()
        bi_report = groq.generate_business_intelligence(result)
        result["business_intelligence"] = bi_report.model_dump()

    return result
