"""
Comprehensive unit & integration tests for SENTINELX ML pipeline, UNSW-NB15 preprocessing,
evaluation metrics, analytics engine, IQR outlier detection, correlation analysis, and MLflow tracking.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_APP_DIR = str(Path(__file__).resolve().parent.parent / "app")
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)


def _make_unsw_dataframe(n_rows: int = 160) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    n_norm = n_rows // 2
    n_atk = n_rows - n_norm
    attack_cats = rng.choice(["Exploits", "Generic", "Fuzzers", "DoS"], size=n_atk)

    df = pd.DataFrame({
        "id": np.arange(1, n_rows + 1),
        "dur": np.concatenate([rng.uniform(0.01, 0.5, n_norm), rng.uniform(1.0, 10.0, n_atk)]),
        "proto": rng.choice(["tcp", "udp", "icmp"], size=n_rows),
        "service": rng.choice(["http", "dns", "ssh", "-"], size=n_rows),
        "state": rng.choice(["FIN", "CON", "INT"], size=n_rows),
        "spkts": np.concatenate([rng.integers(2, 20, n_norm), rng.integers(50, 200, n_atk)]),
        "dpkts": np.concatenate([rng.integers(2, 20, n_norm), rng.integers(1, 15, n_atk)]),
        "sbytes": np.concatenate([rng.integers(100, 1200, n_norm), rng.integers(5000, 25000, n_atk)]),
        "dbytes": np.concatenate([rng.integers(100, 2400, n_norm), rng.integers(0, 500, n_atk)]),
        "rate": np.concatenate([rng.uniform(5, 100, n_norm), rng.uniform(500, 5000, n_atk)]),
        "sttl": np.concatenate([rng.choice([62, 64], n_norm), rng.choice([252, 254], n_atk)]),
        "dttl": np.concatenate([rng.choice([62, 252], n_norm), rng.choice([0, 29], n_atk)]),
        "attack_cat": np.concatenate([np.array(["Normal"] * n_norm), attack_cats]),
        "label": np.concatenate([np.zeros(n_norm, dtype=int), np.ones(n_atk, dtype=int)]),
    })
    # Inject a few missing values and deterministic outliers
    df.loc[0, "dur"] = np.nan
    df.loc[5, "sbytes"] = 500_000  # clear outlier
    return df


def test_unsw_preprocessing_prevents_target_and_id_leakage():
    from preprocessing import preprocess_train_test

    df = _make_unsw_dataframe(160)
    prep = preprocess_train_test(df, target_column="label", mode="binary", test_size=0.25, random_state=42, max_rfe_features=8)

    assert "id" not in prep["original_columns"]
    assert "label" not in prep["original_columns"]
    assert "attack_cat" not in prep["original_columns"]
    assert len(prep["X_test"]) == 40
    assert len(prep["X_train"]) >= 120
    assert prep["class_names"] == ["Normal", "Attack"]
    # Held-out test split remains untouched by SMOTE (balanced classes shouldn't force test size changes)
    assert len(prep["y_test"]) == 40


def test_unsw_multiclass_preprocessing_and_inference_consistency():
    from preprocessing import preprocess_train_test, preprocess_input
    from sklearn.ensemble import RandomForestClassifier
    from evaluation import evaluate_model

    df = _make_unsw_dataframe(200)
    prep = preprocess_train_test(df, target_column="attack_cat", mode="multiclass", test_size=0.2, random_state=42, max_rfe_features=8)

    assert prep["mode"] == "multiclass"
    assert len(prep["class_names"]) >= 4
    assert "Normal" in prep["class_names"]

    clf = RandomForestClassifier(n_estimators=20, random_state=42)
    clf.fit(prep["X_train"], prep["y_train"])
    eval_res = evaluate_model(clf, prep["X_test"], prep["y_test"], class_names=prep["class_names"])

    m = eval_res["metrics"]
    assert 0.0 <= m["accuracy"] <= 1.0
    assert m["false_positive_rate"] is not None
    assert len(eval_res["confusion_matrix"]) >= 4

    # Inference consistency on raw UNSW rows
    raw_sample = df.drop(columns=["label", "attack_cat"]).head(5)
    X_inf = preprocess_input(raw_sample, prep)
    assert list(X_inf.columns) == prep["feature_names"]
    preds = clf.predict(X_inf)
    assert len(preds) == 5


def test_xgboost_evaluation_includes_pr_curve_and_fpr():
    from preprocessing import preprocess_train_test
    from evaluation import evaluate_model
    from xgboost import XGBClassifier

    df = _make_unsw_dataframe(160)
    prep = preprocess_train_test(df, target_column="label", mode="binary", test_size=0.25, random_state=42, max_rfe_features=8)

    xgb = XGBClassifier(n_estimators=15, max_depth=3, random_state=42, eval_metric="logloss")
    xgb.fit(prep["X_train"], prep["y_train"])
    eval_res = evaluate_model(xgb, prep["X_test"], prep["y_test"], class_names=["Normal", "Attack"])

    m = eval_res["metrics"]
    for key in ("accuracy", "precision", "recall", "f1_score", "roc_auc", "false_positive_rate"):
        assert key in m and m[key] is not None
    assert eval_res["roc_curve"] is not None
    assert eval_res["precision_recall_curve"] is not None
    assert "average_precision" in eval_res["precision_recall_curve"]


def test_analytics_profiling_iqr_outliers_and_correlations():
    from analytics.profiler import profile_dataset
    from analytics.outliers import detect_iqr_outliers
    from analytics.correlation import analyze_correlations
    from analytics.trends import analyze_threat_trends

    df = _make_unsw_dataframe(160)
    # Add strongly correlated column
    df["sbytes_dup"] = df["sbytes"] * 2.0 + 10.0

    prof = profile_dataset(df)
    assert prof["row_count"] == 160
    assert prof["total_missing_values"] >= 1
    assert "Normal" in prof["attack_category_distribution"]
    assert len(prof["numerical_statistics"]) > 0

    outliers = detect_iqr_outliers(df, iqr_multiplier=1.5)
    assert outliers["features_analyzed"] > 0
    sbytes_out = next(f for f in outliers["features"] if f["feature"] == "sbytes")
    assert sbytes_out["outlier_count"] >= 1
    assert sbytes_out["iqr"] == pytest.approx(sbytes_out["q3"] - sbytes_out["q1"], abs=1e-3)
    assert sbytes_out["upper_bound"] == pytest.approx(sbytes_out["q3"] + 1.5 * sbytes_out["iqr"], abs=1e-2)

    corr = analyze_correlations(df, strong_threshold=0.7)
    assert len(corr["features"]) > 2
    assert any(
        {p["feature_a"], p["feature_b"]} == {"sbytes", "sbytes_dup"}
        for p in corr["strong_correlations"]
    )

    trends = analyze_threat_trends(df)
    assert trends["normal_count"] == 80
    assert trends["attack_count"] == 80
    assert trends["attack_percentage"] == 50.0
    assert len(trends["feature_trends"]) > 0


def test_mlflow_and_json_tracking(tmp_path, monkeypatch):
    from core.config import get_settings
    from tracking.mlflow_tracker import log_training_run, list_mlflow_runs
    from tracking.json_tracker import save_json_experiment, list_json_experiments
    from sklearn.ensemble import RandomForestClassifier

    mlflow_dir = tmp_path / "mlruns"
    tracking_dir = tmp_path / "tracking"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", str(mlflow_dir))
    monkeypatch.setenv("TRACKING_DIR", str(tracking_dir))
    get_settings.cache_clear()

    X = np.random.rand(40, 4)
    y = np.random.randint(0, 2, 40)
    clf = RandomForestClassifier(n_estimators=5, random_state=42).fit(X, y)

    run_record = {
        "run_id": "test-mlflow-run-001",
        "model_id": "random_forest_test_001",
        "timestamp": "2026-12-20T00:00:00+00:00",
        "model_type": "random_forest",
        "mode": "binary",
        "target_column": "label",
        "dataset_filename": "UNSW_NB15_sample.csv",
        "dataset_row_count": 40,
        "hyperparameters": {"n_estimators": 5},
        "accuracy": 0.92,
        "precision": 0.91,
        "recall": 0.93,
        "f1_score": 0.92,
        "roc_auc": 0.95,
        "false_positive_rate": 0.05,
        "training_duration_seconds": 0.4,
        "feature_names": ["f0", "f1", "f2", "f3"],
        "training_config": {"test_size": 0.2, "random_state": 42},
    }
    bundle = {
        "model": clf,
        "feature_names": ["f0", "f1", "f2", "f3"],
        "original_columns": ["f0", "f1", "f2", "f3"],
        "class_names": ["Normal", "Attack"],
        "scaler": None,
        "selector": None,
        "le_dict": {},
    }
    eval_result = {
        "confusion_matrix": [[18, 2], [1, 19]],
        "classification_report": {"Normal": {"precision": 0.95}},
    }

    mlflow_run_id = log_training_run(run_record, bundle, eval_result, "random_forest_test_001")
    assert mlflow_run_id is not None

    save_json_experiment(run_record)
    json_runs = list_json_experiments()
    assert len(json_runs) == 1
    assert json_runs[0]["run_id"] == "test-mlflow-run-001"

    mlruns = list_mlflow_runs()
    assert len(mlruns["runs"]) >= 1
    assert mlruns["runs"][0]["metrics"]["accuracy"] == pytest.approx(0.92)
    get_settings.cache_clear()


def test_postgresql_database_layer_and_dialect_compilation(tmp_path, monkeypatch):
    from core.config import get_settings
    from core.database import normalize_database_url, is_postgres_url, experiments_table, reports_table, get_database_status
    from services import experiment_tracker
    from sqlalchemy.dialects import postgresql

    assert normalize_database_url("postgres://u:p@db:5432/sentinelx") == "postgresql+psycopg2://u:p@db:5432/sentinelx"
    assert normalize_database_url("postgresql://u:p@db:5432/sentinelx") == "postgresql+psycopg2://u:p@db:5432/sentinelx"
    assert is_postgres_url("postgresql+psycopg2://u:p@db:5432/sentinelx") is True
    with pytest.raises(ValueError):
        normalize_database_url("sqlite:///tmp/test.db")
    with pytest.raises(ValueError):
        normalize_database_url("")

    # Verify PostgreSQL DDL compilation succeeds for both tables
    from sqlalchemy.schema import CreateTable
    pg_dialect = postgresql.dialect()
    exp_ddl = str(CreateTable(experiments_table).compile(dialect=pg_dialect))
    rep_ddl = str(CreateTable(reports_table).compile(dialect=pg_dialect))
    assert "CREATE TABLE experiments" in exp_ddl
    assert "CREATE TABLE aegis_reports" in rep_ddl

    get_settings.cache_clear()
    status = get_database_status()
    assert status["backend"] == "postgresql"
    if status["connected"]:
        rid = experiment_tracker.save_run({
            "run_id": "db-test-run-1",
            "model_type": "xgboost",
            "dataset_filename": "unsw.csv",
            "dataset_row_count": 100,
            "hyperparameters": {"max_depth": 6},
            "accuracy": 0.96,
            "f1_score": 0.95,
            "precision": 0.94,
            "recall": 0.96,
            "training_duration_seconds": 1.2,
            "roc_auc": 0.98,
            "confusion_matrix": [[48, 2], [2, 48]],
        })
        fetched = experiment_tracker.get_run(rid)
        assert fetched["model_type"] == "xgboost"
        assert fetched["accuracy"] == pytest.approx(0.96)
        experiment_tracker.delete_run(rid)
    get_settings.cache_clear()


def test_patch_sklearn_compat_backfills_missing_monotonic_cst():
    from sklearn.ensemble import RandomForestClassifier
    from services.model_registry import _patch_sklearn_compat

    X = np.random.rand(30, 3)
    y = np.random.randint(0, 2, 30)
    rf = RandomForestClassifier(n_estimators=3, random_state=42).fit(X, y)
    # Simulate an older scikit-learn 1.3.2 pickled estimator missing monotonic_cst
    for est in rf.estimators_:
        if hasattr(est, "monotonic_cst"):
            delattr(est, "monotonic_cst")

    bundle = _patch_sklearn_compat({"model": rf})
    preds = bundle["model"].predict(X[:5])
    assert len(preds) == 5
