"""
Threat Analysis Orchestrator for SENTINELX.

Combines ML predictions, SHAP + LIME explainability, Groq LLaMA 3.1
structured intelligence generation, batch CSV risk analysis, and report persistence.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from analytics.business_intelligence import run_batch_analytics_profile
from core.logger import get_logger
from schemas.aegis import (
    AegisAnalyzeCsvResponse,
    AegisAnalyzeResponse,
    BatchCsvRecordPrediction,
    RepresentativeRecordExplanation,
    ShapFeatureContribution,
)
from services.explainability_service import _build_background, _compute_shap, run_explanation
from services.groq_service import get_groq_service
from services.prediction_service import (
    _prepare_dataframe_for_model,
    classify_risk_level,
    compute_attack_probability,
    predict_records,
    resolve_model,
)
from services.report_service import save_report

logger = get_logger("threat_analysis_service")


def analyze_single_record(
    record: Dict[str, Any],
    model_id: Optional[str] = None,
    include_lime: bool = True,
    max_display_features: int = 10,
    save_to_disk: bool = True,
) -> AegisAnalyzeResponse:
    """Run ML prediction + SHAP (+ optional LIME) + Groq intelligence report for one record."""
    resolved_id, bundle, _X_proc, preds = predict_records([record], model_id=model_id)
    pred = preds[0]
    model_type = str(bundle.get("model_type", "unknown"))

    method = "both" if include_lime else "shap"
    xai = run_explanation(
        model_id=resolved_id,
        input_row=record,
        method=method,
        max_display=max_display_features,
    )
    shap_data = xai.get("shap", {})
    lime_data = xai.get("lime")

    shap_values = shap_data.get("values", [])
    lime_details = lime_data.get("feature_details", []) if lime_data else None

    groq = get_groq_service()
    intel_report = groq.generate_threat_report(
        predicted_class=pred.predicted_class,
        attack_probability=pred.attack_probability,
        risk_level=pred.risk_level,
        input_features=record,
        shap_contributions=shap_values,
        lime_summary=lime_details,
    )

    analysis_id = str(uuid.uuid4())
    ts = datetime.now(tz=timezone.utc).isoformat()

    resp = AegisAnalyzeResponse(
        analysis_id=analysis_id,
        timestamp=ts,
        model_identifier=resolved_id,
        model_type=model_type,
        prediction=pred,
        input_features=record,
        shap_explanation=shap_data,
        lime_explanation=lime_data,
        intelligence_report=intel_report,
        report_path=None,
    )

    if save_to_disk:
        saved = save_report("threat_analysis", resp.model_dump(), report_id=analysis_id)
        resp.report_path = saved["path"]

    return resp


def analyze_csv_batch(
    df_raw: pd.DataFrame,
    filename: str,
    model_id: Optional[str] = None,
    max_rows: int = 10_000,
    top_shap_records: int = 3,
    save_to_disk: bool = True,
) -> AegisAnalyzeCsvResponse:
    """Validate, preprocess, batch-predict, explain representative records, and summarize CSV."""
    df_work = df_raw.head(max_rows).copy()
    resolved_id, bundle, _ = resolve_model(model_id)
    model = bundle["model"]
    model_type = str(bundle.get("model_type", "unknown"))
    feature_names: List[str] = bundle.get("feature_names", [])
    class_names: List[str] = [str(c) for c in bundle.get("class_names", ["Normal", "Attack"])]

    # Detect optional ground-truth columns before dropping them in preprocessing
    label_col = next((c for c in ("label", "Label", "class", "Class", "target") if c in df_work.columns), None)
    attack_cat_col = next((c for c in ("attack_cat", "attack_category", "Attack_cat") if c in df_work.columns), None)

    X_proc = _prepare_dataframe_for_model(df_work, bundle)
    raw_preds = model.predict(X_proc)
    proba = model.predict_proba(X_proc) if hasattr(model, "predict_proba") else None

    predictions: List[BatchCsvRecordPrediction] = []
    predicted_classes: List[str] = []
    attack_probs: List[float] = []
    risk_dist: Dict[str, int] = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    cat_dist: Dict[str, int] = {}

    normal_count = 0
    attack_count = 0

    for i in range(len(raw_preds)):
        idx = int(raw_preds[i])
        pred_label = class_names[idx] if idx < len(class_names) else str(idx)
        proba_row = proba[i] if proba is not None else None
        atk_prob, conf, _ = compute_attack_probability(proba_row, idx, class_names)
        risk = classify_risk_level(atk_prob, pred_label)

        is_normal = pred_label.strip().lower() in ("normal", "0", "benign")
        if is_normal:
            normal_count += 1
        else:
            attack_count += 1

        risk_dist[risk] = risk_dist.get(risk, 0) + 1
        cat_key = str(df_work[attack_cat_col].iloc[i]) if attack_cat_col else pred_label
        if attack_cat_col and is_normal and cat_key.lower() in ("normal", "0", "nan", "none"):
            cat_key = "Normal"
        elif not attack_cat_col:
            cat_key = pred_label
        cat_dist[cat_key] = cat_dist.get(cat_key, 0) + 1

        true_lbl = None
        if attack_cat_col:
            true_lbl = str(df_work[attack_cat_col].iloc[i])
        elif label_col:
            true_lbl = str(df_work[label_col].iloc[i])

        predicted_classes.append(pred_label)
        attack_probs.append(atk_prob)
        predictions.append(
            BatchCsvRecordPrediction(
                row_index=i,
                predicted_class=pred_label,
                attack_probability=atk_prob,
                confidence=conf,
                risk_level=risk,
                true_label=true_lbl,
            )
        )

    total = len(predictions)
    attack_rate = round((attack_count / total * 100.0), 2) if total > 0 else 0.0

    # Evaluation metrics if ground-truth labels exist in uploaded CSV
    eval_metrics: Optional[Dict[str, Any]] = None
    gt_col = attack_cat_col if (bundle.get("mode") == "multiclass" and attack_cat_col) else label_col
    if gt_col and gt_col in df_work.columns:
        try:
            from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
            if bundle.get("mode") == "multiclass" and bundle.get("label_encoder") is not None:
                le = bundle["label_encoder"]
                mapping = {str(c): idx for idx, c in enumerate(le.classes_)}
                y_true = df_work[gt_col].astype(str).str.strip().map(mapping).fillna(-1).astype(int).values
                valid_mask = y_true >= 0
                if valid_mask.any():
                    yt = y_true[valid_mask]
                    yp = raw_preds[valid_mask].astype(int)
                    eval_metrics = {
                        "accuracy": round(float(accuracy_score(yt, yp)), 4),
                        "precision": round(float(precision_score(yt, yp, average="weighted", zero_division=0)), 4),
                        "recall": round(float(recall_score(yt, yp, average="weighted", zero_division=0)), 4),
                        "f1_score": round(float(f1_score(yt, yp, average="weighted", zero_division=0)), 4),
                        "evaluated_rows": int(valid_mask.sum()),
                    }
            else:
                normal_tokens = {"normal", "0", "0.0", "benign"}
                y_true = df_work[gt_col].astype(str).str.strip().str.lower().map(lambda v: 0 if v in normal_tokens else 1).values
                y_pred_bin = np.array([0 if pc.strip().lower() in normal_tokens else 1 for pc in predicted_classes])
                eval_metrics = {
                    "accuracy": round(float(accuracy_score(y_true, y_pred_bin)), 4),
                    "precision": round(float(precision_score(y_true, y_pred_bin, zero_division=0)), 4),
                    "recall": round(float(recall_score(y_true, y_pred_bin, zero_division=0)), 4),
                    "f1_score": round(float(f1_score(y_true, y_pred_bin, zero_division=0)), 4),
                    "evaluated_rows": len(y_true),
                }
        except Exception as exc:
            logger.warning("Optional ground-truth evaluation skipped", extra={"error": str(exc)})

    # Select representative records for SHAP (highest-risk attack rows + 1 lowest-risk baseline)
    selected_indices: List[int] = []
    if total > 0:
        order_desc = np.argsort(attack_probs)[::-1]
        for idx in order_desc[: max(1, top_shap_records - 1)]:
            selected_indices.append(int(idx))
        lowest_idx = int(np.argmin(attack_probs))
        if lowest_idx not in selected_indices and len(selected_indices) < top_shap_records:
            selected_indices.append(lowest_idx)

    X_bg = _build_background(feature_names, min(200, max(20, len(X_proc))), bundle)
    rep_explanations: List[RepresentativeRecordExplanation] = []
    for ridx in selected_indices:
        try:
            shap_res, _ = _compute_shap(
                model=model,
                input_row=X_proc.iloc[[ridx]],
                X_bg=X_bg,
                feature_names=feature_names,
                class_names=class_names,
                max_display=8,
                shap_max_rows=200,
            )
            top_feats = [
                ShapFeatureContribution(
                    feature=v["feature"],
                    value=v["value"],
                    shap_value=v["shap_value"],
                    pct_contribution=v.get("pct_contribution", 0.0),
                    direction=v.get("direction", "increases_attack_probability"),
                )
                for v in shap_res.get("values", [])[:8]
            ]
            rep_explanations.append(
                RepresentativeRecordExplanation(
                    row_index=ridx,
                    predicted_class=predictions[ridx].predicted_class,
                    attack_probability=predictions[ridx].attack_probability,
                    risk_level=predictions[ridx].risk_level,
                    top_shap_features=top_feats,
                    shap_waterfall_base64=shap_res.get("force_plot_base64"),
                )
            )
        except Exception as exc:
            logger.warning("Representative SHAP skipped for row", extra={"row_index": ridx, "error": str(exc)})

    # Compute local batch analytics & Groq BI report (without sending raw CSV rows)
    analytics_bundle = run_batch_analytics_profile(
        df=df_work,
        target_column=label_col,
        predicted_classes=predicted_classes,
        include_ai_summary=True,
    )
    from schemas.aegis import BusinessIntelligenceReport
    bi_dict = analytics_bundle.get("business_intelligence") or {}
    intel_report = BusinessIntelligenceReport.model_validate(bi_dict)

    analysis_id = str(uuid.uuid4())
    ts = datetime.now(tz=timezone.utc).isoformat()

    resp = AegisAnalyzeCsvResponse(
        analysis_id=analysis_id,
        timestamp=ts,
        filename=filename,
        model_identifier=resolved_id,
        model_type=model_type,
        total_records=total,
        normal_count=normal_count,
        attack_count=attack_count,
        attack_rate_pct=attack_rate,
        risk_distribution=risk_dist,
        attack_category_distribution=cat_dist,
        evaluation_metrics=eval_metrics,
        representative_explanations=rep_explanations,
        predictions=predictions,
        intelligence_report=intel_report,
        report_path=None,
    )

    if save_to_disk:
        # Store compact prediction rows (up to 2000 rows) + summary in saved report
        report_payload = resp.model_dump()
        saved = save_report("batch_csv", report_payload, report_id=analysis_id)
        resp.report_path = saved["path"]

    return resp
