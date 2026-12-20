"""SENTINELX Advanced Analytics Engine."""
from analytics.profiler import profile_dataset
from analytics.trends import analyze_threat_trends
from analytics.correlation import analyze_correlations
from analytics.outliers import detect_iqr_outliers
from analytics.business_intelligence import run_batch_analytics_profile

__all__ = [
    "profile_dataset",
    "analyze_threat_trends",
    "analyze_correlations",
    "detect_iqr_outliers",
    "run_batch_analytics_profile",
]
