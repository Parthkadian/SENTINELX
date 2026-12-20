"""
Integration tests for SENTINELX FastAPI endpoints and Groq LLaMA 3.1 validation & fallback.
Uses real trained ML models + SHAP/LIME, and controlled mocks only for external Groq API calls.
"""
from __future__ import annotations

import io
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd
import pytest

from core.config import get_settings
from services.groq_service import GroqIntelligenceService


def _seed_unsw_trained_model() -> tuple[str, list[str]]:
    import sys
    from pathlib import Path
    app_dir = str(Path(__file__).resolve().parent.parent / "app")
    if app_dir not in sys.path:
        sys.path.insert(0, app_dir)

    from preprocessing import preprocess_train_test
    from evaluation import evaluate_model
    from services.model_registry import save_model
    from xgboost import XGBClassifier

    rng = np.random.default_rng(7)
    n = 140
    df = pd.DataFrame({
        "dur": np.concatenate([rng.uniform(0.01, 0.2, 70), rng.uniform(1.5, 8.0, 70)]),
        "proto": rng.choice(["tcp", "udp"], size=n),
        "service": rng.choice(["http", "dns"], size=n),
        "state": rng.choice(["FIN", "CON"], size=n),
        "spkts": np.concatenate([rng.integers(2, 15, 70), rng.integers(50, 150, 70)]),
        "dpkts": np.concatenate([rng.integers(2, 15, 70), rng.integers(1, 10, 70)]),
        "sbytes": np.concatenate([rng.integers(100, 900, 70), rng.integers(4000, 20000, 70)]),
        "dbytes": np.concatenate([rng.integers(100, 1800, 70), rng.integers(0, 400, 70)]),
        "rate": np.concatenate([rng.uniform(5, 80, 70), rng.uniform(400, 4000, 70)]),
        "sttl": np.concatenate([rng.choice([62, 64], 70), rng.choice([252, 254], 70)]),
        "label": np.concatenate([np.zeros(70, dtype=int), np.ones(70, dtype=int)]),
    })

    prep = preprocess_train_test(df, target_column="label", mode="binary", test_size=0.2, random_state=7, max_rfe_features=8)
    clf = XGBClassifier(n_estimators=15, max_depth=3, random_state=7, eval_metric="logloss")
    clf.fit(prep["X_train"], prep["y_train"])
    eval_res = evaluate_model(clf, prep["X_test"], prep["y_test"], class_names=prep["class_names"])

    bundle = {
        "model": clf,
        "feature_names": prep["feature_names"],
        "selected_features": prep["selected_features"],
        "class_names": prep["class_names"],
        "mode": "binary",
        "target_column": "label",
        "label_encoder": None,
        "scaler": prep["scaler"],
        "selector": prep["selector"],
        "le_dict": prep["le_dict"],
        "original_columns": prep["original_columns"],
        "model_type": "xgboost",
        "X_train_sample": prep["X_train"].values[:60],
    }
    model_id = save_model(
        bundle,
        "xgboost",
        "aegis-test-run",
        {
            "dataset_filename": "unsw_test.csv",
            "target_column": "label",
            "mode": "binary",
            "accuracy": eval_res["metrics"]["accuracy"],
            "f1_score": eval_res["metrics"]["f1_score"],
            "precision": eval_res["metrics"]["precision"],
            "recall": eval_res["metrics"]["recall"],
            "roc_auc": eval_res["metrics"]["roc_auc"],
            "false_positive_rate": eval_res["metrics"]["false_positive_rate"],
            "hyperparameters": {"n_estimators": 15, "max_depth": 3},
            "feature_names": prep["feature_names"],
            "feature_count": len(prep["feature_names"]),
            "full_metrics": eval_res,
        },
    )
    return model_id, prep["original_columns"]


def test_groq_threat_report_fallback_without_key(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    get_settings.cache_clear()

    svc = GroqIntelligenceService(api_key="", model="llama-3.1-8b-instant")
    report = svc.generate_threat_report(
        predicted_class="Attack",
        attack_probability=0.91,
        risk_level="CRITICAL",
        input_features={"sbytes": 15000, "sttl": 254, "rate": 2100.0},
        shap_contributions=[
            {"feature": "sbytes", "value": 0.92, "shap_value": 1.45, "pct_contribution": 55.0},
            {"feature": "sttl", "value": 1.0, "shap_value": 0.85, "pct_contribution": 32.0},
        ],
    )
    assert report.source == "deterministic_fallback"
    assert report.detected_threat == "Attack"
    assert report.risk_level == "CRITICAL"
    assert len(report.recommended_mitigation_actions) >= 1
    assert "sbytes" in report.shap_based_explanation


def test_groq_structured_response_with_mocked_client():
    mock_json = {
        "executive_summary": "XGBoost flagged elevated attack likelihood based on anomalous byte volume and TTL.",
        "detected_threat": "Attack",
        "risk_level": "CRITICAL",
        "prediction_confidence": "94.00% attack probability",
        "important_network_features": ["sbytes=18000", "sttl=254"],
        "shap_based_explanation": "sbytes and sttl contributed positively toward the Attack class.",
        "possible_security_impact": "Potential exploitation or DoS burst against target service.",
        "recommended_mitigation_actions": ["Block or rate-limit source IP", "Capture PCAP for verification"],
        "analyst_investigation_notes": "Corroborate with firewall logs before escalation.",
    }
    mock_resp = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(mock_json)))]
    )
    mock_client_inst = MagicMock()
    mock_client_inst.chat.completions.create.return_value = mock_resp

    with patch("groq.Groq", return_value=mock_client_inst):
        svc = GroqIntelligenceService(api_key="gsk_test_mock_key_12345", model="llama-3.1-8b-instant")
        report = svc.generate_threat_report(
            predicted_class="Attack",
            attack_probability=0.94,
            risk_level="CRITICAL",
            input_features={"sbytes": 18000, "sttl": 254},
            shap_contributions=[{"feature": "sbytes", "value": 0.9, "shap_value": 1.2, "pct_contribution": 70.0}],
        )

    assert report.source == "groq_llm"
    assert report.model_used == "llama-3.1-8b-instant"
    assert report.detected_threat == "Attack"
    assert report.risk_level == "CRITICAL"


def test_groq_error_falls_back_cleanly_without_exposing_key():
    mock_client_inst = MagicMock()
    mock_client_inst.chat.completions.create.side_effect = TimeoutError("Simulated Groq timeout")

    secret_key = "gsk_super_secret_should_never_leak"
    with patch("groq.Groq", return_value=mock_client_inst):
        svc = GroqIntelligenceService(api_key=secret_key, model="llama-3.1-8b-instant")
        report = svc.generate_threat_report(
            predicted_class="Attack",
            attack_probability=0.88,
            risk_level="CRITICAL",
            input_features={"rate": 3200.0},
            shap_contributions=[],
        )

    assert report.source == "deterministic_fallback"
    assert "TimeoutError" in (report.fallback_reason or "")
    assert secret_key not in json.dumps(report.model_dump())


def test_aegis_all_five_endpoints_end_to_end(client, tmp_path, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("REPORT_DIR", str(tmp_path / "reports"))
    get_settings.cache_clear()

    model_id, _ = _seed_unsw_trained_model()

    # 1. GET /
    r_root = client.get("/")
    assert r_root.status_code == 200
    root_data = r_root.json()
    assert "SENTINELX" in root_data["application_name"]
    assert root_data["api_status"] == "operational"
    assert "ml_prediction" in root_data["available_services"]

    # 2. POST /predict (JSON)
    sample_flow = {
        "dur": 4.2, "proto": "tcp", "service": "http", "state": "FIN",
        "spkts": 110, "dpkts": 4, "sbytes": 14500, "dbytes": 120,
        "rate": 2500.0, "sttl": 254,
    }
    r_pred = client.post("/predict", json={"record": sample_flow, "model_id": model_id})
    assert r_pred.status_code == 200
    p_data = r_pred.json()
    assert p_data["predicted_class"] in ("Normal", "Attack")
    assert 0.0 <= p_data["attack_probability"] <= 1.0
    assert p_data["risk_level"] in ("CRITICAL", "HIGH", "MEDIUM", "LOW")
    assert p_data["model_identifier"] == model_id
    assert "prediction_timestamp" in p_data

    # 3. POST /analyze
    r_analyze = client.post("/analyze", json={"record": sample_flow, "model_id": model_id, "include_lime": True})
    assert r_analyze.status_code == 200
    a_data = r_analyze.json()
    assert a_data["prediction"]["model_identifier"] == model_id
    assert len(a_data["shap_explanation"]["values"]) > 0
    assert a_data["lime_explanation"] is not None
    assert a_data["intelligence_report"]["detected_threat"] == a_data["prediction"]["predicted_class"]
    assert a_data["intelligence_report"]["source"] == "deterministic_fallback"

    # Build a small CSV for /analyze-csv and /analytics/batch-profile
    csv_df = pd.DataFrame([
        {"dur": 0.05, "proto": "tcp", "service": "http", "state": "FIN", "spkts": 6, "dpkts": 6, "sbytes": 420, "dbytes": 900, "rate": 25.0, "sttl": 64, "label": 0, "attack_cat": "Normal"},
        {"dur": 5.10, "proto": "tcp", "service": "http", "state": "CON", "spkts": 120, "dpkts": 3, "sbytes": 18000, "dbytes": 100, "rate": 3200.0, "sttl": 254, "label": 1, "attack_cat": "Exploits"},
        {"dur": 3.40, "proto": "udp", "service": "dns", "state": "INT", "spkts": 90, "dpkts": 2, "sbytes": 12000, "dbytes": 80, "rate": 2100.0, "sttl": 252, "label": 1, "attack_cat": "DoS"},
        {"dur": 0.08, "proto": "udp", "service": "dns", "state": "CON", "spkts": 4, "dpkts": 4, "sbytes": 240, "dbytes": 320, "rate": 18.0, "sttl": 62, "label": 0, "attack_cat": "Normal"},
    ])
    buf = io.BytesIO()
    csv_df.to_csv(buf, index=False)
    csv_bytes = buf.getvalue()

    # 4. POST /analyze-csv
    r_csv = client.post(
        "/analyze-csv",
        files={"file": ("traffic_batch.csv", csv_bytes, "text/csv")},
        data={"model_id": model_id},
    )
    assert r_csv.status_code == 200
    c_data = r_csv.json()
    assert c_data["total_records"] == 4
    assert c_data["normal_count"] + c_data["attack_count"] == 4
    assert len(c_data["representative_explanations"]) >= 1
    assert c_data["evaluation_metrics"] is not None
    assert "intelligence_report" in c_data

    # 5. POST /analytics/batch-profile
    r_prof = client.post(
        "/analytics/batch-profile",
        files={"file": ("traffic_batch.csv", csv_bytes, "text/csv")},
        data={"include_ai_summary": "true"},
    )
    assert r_prof.status_code == 200
    prof_data = r_prof.json()
    assert prof_data["profile"]["row_count"] == 4
    assert prof_data["outliers"]["features_analyzed"] > 0
    assert prof_data["correlation"]["features"]
    assert prof_data["business_intelligence"] is not None

    # Verify Reports & Export (JSON, CSV, PDF) & SOC Overview
    r_reps = client.get("/reports")
    assert r_reps.status_code == 200
    reports_list = r_reps.json()["reports"]
    assert len(reports_list) >= 3
    rep_id = reports_list[0]["report_id"]

    assert client.get(f"/reports/{rep_id}/export?format=json").status_code == 200
    assert client.get(f"/reports/{rep_id}/export?format=csv").status_code == 200
    r_pdf = client.get(f"/reports/{rep_id}/export?format=pdf")
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")

    r_soc = client.get("/soc/overview")
    assert r_soc.status_code == 200
    assert r_soc.json()["total_analyzed_traffic"] >= 5

    # Verify top-level convenience routes
    assert client.get("/models").status_code == 200
    assert client.get("/metrics").status_code == 200
    assert client.get("/health").status_code == 200
    assert client.post("/explain/shap", json={"input_row": sample_flow, "model_id": model_id}).status_code == 200
    assert client.post("/explain/lime", json={"input_row": sample_flow, "model_id": model_id}).status_code == 200
    get_settings.cache_clear()
