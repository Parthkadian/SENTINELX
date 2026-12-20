"""Pydantic v2 schemas for SENTINELX API endpoints, Groq intelligence reports, and analytics."""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


RiskLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]


class AegisRootResponse(BaseModel):
    application_name: str
    version: str
    api_status: str
    available_services: List[str]
    active_model_id: Optional[str] = None
    groq_configured: bool = False
    database_backend: str = "postgresql"
    database_connected: bool = False


class AegisPredictRequest(BaseModel):
    record: Optional[Dict[str, Any]] = None
    records: Optional[List[Dict[str, Any]]] = None
    model_id: Optional[str] = None


class AegisSinglePrediction(BaseModel):
    predicted_class: str
    attack_probability: float
    confidence: float
    risk_level: RiskLevel
    class_probabilities: Dict[str, float] = Field(default_factory=dict)
    model_identifier: str
    prediction_timestamp: str


class AegisPredictResponse(BaseModel):
    predicted_class: str
    attack_probability: float
    risk_level: RiskLevel
    model_identifier: str
    prediction_timestamp: str
    confidence: float
    class_probabilities: Dict[str, float] = Field(default_factory=dict)
    predictions: List[AegisSinglePrediction] = Field(default_factory=list)


class ShapFeatureContribution(BaseModel):
    feature: str
    value: float
    shap_value: float
    pct_contribution: float
    direction: str


class LimeConditionContribution(BaseModel):
    condition: str
    feature_name: str
    actual_value: Optional[float] = None
    weight: float
    direction: str


class ThreatIntelligenceReport(BaseModel):
    executive_summary: str
    detected_threat: str
    risk_level: RiskLevel
    prediction_confidence: str
    important_network_features: List[str]
    shap_based_explanation: str
    possible_security_impact: str
    recommended_mitigation_actions: List[str]
    analyst_investigation_notes: str
    source: Literal["groq_llm", "deterministic_fallback"] = "deterministic_fallback"
    model_used: str = "deterministic-evidence-engine"
    disclaimer: str = (
        "ML model findings determine the threat prediction and probability. "
        "AI-generated narrative interprets the supplied model evidence and does not independently confirm an attack."
    )
    fallback_reason: Optional[str] = None


class BusinessIntelligenceReport(BaseModel):
    executive_overview: str
    dataset_health: str
    dominant_attack_categories: List[str]
    important_trends: List[str]
    unusual_observations: List[str]
    outlier_findings: str
    potential_security_implications: str
    recommended_analyst_actions: List[str]
    source: Literal["groq_llm", "deterministic_fallback"] = "deterministic_fallback"
    model_used: str = "deterministic-analytics-engine"
    disclaimer: str = (
        "Statistics and outlier metrics are computed deterministically on the dataset. "
        "AI narrative summarizes aggregated statistics only."
    )
    fallback_reason: Optional[str] = None


class AegisAnalyzeRequest(BaseModel):
    record: Dict[str, Any]
    model_id: Optional[str] = None
    include_lime: bool = True
    max_display_features: int = Field(default=10, ge=3, le=30)


class AegisAnalyzeResponse(BaseModel):
    analysis_id: str
    timestamp: str
    model_identifier: str
    model_type: str
    prediction: AegisSinglePrediction
    input_features: Dict[str, Any]
    shap_explanation: Dict[str, Any]
    lime_explanation: Optional[Dict[str, Any]] = None
    intelligence_report: ThreatIntelligenceReport
    report_path: Optional[str] = None


class RepresentativeRecordExplanation(BaseModel):
    row_index: int
    predicted_class: str
    attack_probability: float
    risk_level: RiskLevel
    top_shap_features: List[ShapFeatureContribution]
    shap_waterfall_base64: Optional[str] = None


class BatchCsvRecordPrediction(BaseModel):
    row_index: int
    predicted_class: str
    attack_probability: float
    confidence: float
    risk_level: RiskLevel
    true_label: Optional[str] = None


class AegisAnalyzeCsvResponse(BaseModel):
    analysis_id: str
    timestamp: str
    filename: str
    model_identifier: str
    model_type: str
    total_records: int
    normal_count: int
    attack_count: int
    attack_rate_pct: float
    risk_distribution: Dict[str, int]
    attack_category_distribution: Dict[str, int]
    evaluation_metrics: Optional[Dict[str, Any]] = None
    representative_explanations: List[RepresentativeRecordExplanation]
    predictions: List[BatchCsvRecordPrediction]
    intelligence_report: BusinessIntelligenceReport
    report_path: Optional[str] = None


class BatchProfileRequest(BaseModel):
    dataset_id: Optional[str] = None
    target_column: Optional[str] = None
    include_ai_summary: bool = True
    iqr_multiplier: float = Field(default=1.5, ge=1.0, le=5.0)
