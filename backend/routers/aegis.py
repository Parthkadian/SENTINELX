"""
SENTINELX Core API Router — exposes top-level SENTINELX platform endpoints:
  GET  /
  GET  /health
  POST /predict
  POST /analyze
  POST /analyze-csv
  POST /analytics/batch-profile
  GET  /models, GET /metrics, POST /train, POST /explain/shap, POST /explain/lime
  GET  /soc/overview, GET /tracking/experiments, GET /reports/*
"""
from __future__ import annotations

import asyncio
import io
import json
from typing import Any, Dict, Optional

import pandas as pd
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response

from analytics.business_intelligence import run_batch_analytics_profile
from core.config import get_settings
from core.database import get_database_status
from core.exceptions import DatasetNotFoundError, ModelNotFoundError
from core.logger import get_logger
from core.security import sanitize_filename
from schemas.aegis import (
    AegisAnalyzeCsvResponse,
    AegisAnalyzeRequest,
    AegisAnalyzeResponse,
    AegisPredictResponse,
    AegisRootResponse,
)
from schemas.training import TrainRequest, TrainStarted
from services import dataset_service, model_registry
from services.explainability_service import run_explanation
from services.groq_service import get_groq_service
from services.prediction_service import predict_records, resolve_model
from services.report_service import (
    export_report_csv,
    export_report_pdf,
    get_soc_overview_stats,
    list_reports,
    load_report,
    save_report,
)
from services.threat_analysis_service import analyze_csv_batch, analyze_single_record
from tracking.json_tracker import list_json_experiments
from tracking.mlflow_tracker import get_mlflow_info, list_mlflow_runs

logger = get_logger("router.sentinelx")
router = APIRouter()


@router.get("/", response_model=AegisRootResponse, tags=["SENTINELX"])
async def aegis_root() -> AegisRootResponse:
    settings = get_settings()
    groq = get_groq_service()
    db_status = get_database_status()
    return AegisRootResponse(
        application_name=settings.app_name,
        version=settings.app_version,
        api_status="operational",
        available_services=[
            "ml_prediction",
            "threat_analysis",
            "batch_csv_detection",
            "shap_explainability",
            "lime_explainability",
            "groq_threat_intelligence",
            "advanced_analytics",
            "mlflow_experiment_tracking",
            "report_export",
        ],
        active_model_id=model_registry.get_active_model_id(),
        groq_configured=groq.is_configured,
        database_backend=str(db_status.get("backend", "postgresql")),
        database_connected=bool(db_status.get("connected", False)),
    )


@router.get("/health", tags=["Health"])
async def top_level_health() -> dict:
    from routers.health import health
    return await health()


@router.post("/predict", response_model=AegisPredictResponse, tags=["SENTINELX"])
async def aegis_predict(request: Request) -> AegisPredictResponse:
    """
    Accept either:
    - JSON: {"record": {...}, "model_id": "..."} or {"records": [...], "model_id": "..."} or direct feature dict
    - multipart/form-data: file (.csv/.parquet) + optional model_id
    """
    content_type = (request.headers.get("content-type") or "").lower()
    records: list[dict[str, Any]] = []
    model_id: Optional[str] = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("file")
        model_id_raw = form.get("model_id")
        model_id = str(model_id_raw).strip() if model_id_raw else None
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(status_code=422, detail={"error": "missing_file", "message": "Upload a CSV or Parquet file under 'file'."})
        raw_bytes = await upload.read()
        if not raw_bytes:
            raise HTTPException(status_code=422, detail={"error": "empty_file", "message": "Uploaded file is empty."})
        fname = sanitize_filename(getattr(upload, "filename", "input.csv") or "input.csv")
        try:
            if fname.lower().endswith(".parquet"):
                df = pd.read_parquet(io.BytesIO(raw_bytes))
            else:
                df = pd.read_csv(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise HTTPException(status_code=422, detail={"error": "invalid_file", "message": f"Failed to parse input file: {exc}"})
        if df.empty:
            raise HTTPException(status_code=422, detail={"error": "empty_dataset", "message": "Input file contains 0 rows."})
        records = df.head(1000).to_dict(orient="records")
    else:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=422, detail={"error": "invalid_json", "message": f"Invalid JSON body: {exc}"})
        if not isinstance(body, dict):
            raise HTTPException(status_code=422, detail={"error": "invalid_payload", "message": "JSON payload must be an object."})
        model_id = body.get("model_id")
        if "records" in body and isinstance(body["records"], list) and body["records"]:
            records = body["records"]
        elif "record" in body and isinstance(body["record"], dict):
            records = [body["record"]]
        elif "inputs" in body and isinstance(body["inputs"], list) and body["inputs"]:
            records = body["inputs"]
        else:
            # Direct feature dictionary
            filtered = {k: v for k, v in body.items() if k != "model_id"}
            if not filtered:
                raise HTTPException(status_code=422, detail={"error": "empty_record", "message": "Provide 'record', 'records', or feature fields."})
            records = [filtered]

    loop = asyncio.get_running_loop()
    _, _, _, preds = await loop.run_in_executor(None, lambda: predict_records(records, model_id=model_id))
    primary = preds[0]
    return AegisPredictResponse(
        predicted_class=primary.predicted_class,
        attack_probability=primary.attack_probability,
        risk_level=primary.risk_level,
        model_identifier=primary.model_identifier,
        prediction_timestamp=primary.prediction_timestamp,
        confidence=primary.confidence,
        class_probabilities=primary.class_probabilities,
        predictions=preds,
    )


@router.post("/analyze", response_model=AegisAnalyzeResponse, tags=["SENTINELX"])
async def aegis_analyze(req: AegisAnalyzeRequest) -> AegisAnalyzeResponse:
    """Detailed threat investigation: ML prediction + SHAP + LIME + Groq intelligence report."""
    if not req.record:
        raise HTTPException(status_code=422, detail={"error": "empty_record", "message": "Input 'record' must not be empty."})
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        lambda: analyze_single_record(
            record=req.record,
            model_id=req.model_id,
            include_lime=req.include_lime,
            max_display_features=req.max_display_features,
        ),
    )


@router.post("/analyze-csv", response_model=AegisAnalyzeCsvResponse, tags=["SENTINELX"])
async def aegis_analyze_csv(request: Request) -> AegisAnalyzeCsvResponse:
    """CSV batch detection: validation, preprocessing, batch prediction, SHAP on key rows, Groq BI."""
    form = await request.form()
    upload = form.get("file")
    model_id_raw = form.get("model_id")
    model_id = str(model_id_raw).strip() if model_id_raw else None
    max_rows_raw = form.get("max_rows")
    try:
        max_rows = min(max(int(max_rows_raw), 1), 50_000) if max_rows_raw else 10_000
    except ValueError:
        max_rows = 10_000

    if upload is None or not hasattr(upload, "read"):
        raise HTTPException(status_code=422, detail={"error": "missing_file", "message": "Upload a CSV file under 'file'."})

    raw_bytes = await upload.read()
    if not raw_bytes:
        raise HTTPException(status_code=422, detail={"error": "empty_file", "message": "Uploaded CSV is empty."})

    filename = sanitize_filename(getattr(upload, "filename", "traffic.csv") or "traffic.csv")
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=422, detail={"error": "invalid_file_type", "message": "Only .csv files are accepted for /analyze-csv."})

    try:
        df_raw = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(status_code=422, detail={"error": "invalid_csv", "message": f"Failed to parse CSV: {exc}"})

    if df_raw.empty or len(df_raw.columns) < 2:
        raise HTTPException(status_code=422, detail={"error": "invalid_csv_shape", "message": "CSV must contain data rows and at least 2 columns."})

    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        lambda: analyze_csv_batch(
            df_raw=df_raw,
            filename=filename,
            model_id=model_id,
            max_rows=max_rows,
        ),
    )


@router.post("/analytics/batch-profile", tags=["SENTINELX", "Analytics"])
async def aegis_batch_profile(request: Request) -> dict:
    """
    Comprehensive dataset analytics: profiling, numerical & categorical stats,
    missing values, correlation analysis, IQR outlier detection, threat trends,
    and optional Groq business intelligence.
    Accepts either multipart CSV upload ('file') or JSON body ({'dataset_id': ...}).
    """
    content_type = (request.headers.get("content-type") or "").lower()
    target_column: Optional[str] = None
    include_ai_summary = True
    iqr_multiplier = 1.5
    dataset_label = "uploaded.csv"

    if "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("file")
        dataset_id_form = form.get("dataset_id")
        target_column = str(form.get("target_column")).strip() if form.get("target_column") else None
        include_raw = str(form.get("include_ai_summary", "true")).lower()
        include_ai_summary = include_raw not in ("false", "0", "no")
        try:
            if form.get("iqr_multiplier"):
                iqr_multiplier = float(form.get("iqr_multiplier"))  # type: ignore[arg-type]
        except ValueError:
            iqr_multiplier = 1.5

        if upload is not None and hasattr(upload, "read"):
            raw_bytes = await upload.read()
            if not raw_bytes:
                raise HTTPException(status_code=422, detail={"error": "empty_file", "message": "Uploaded file is empty."})
            dataset_label = sanitize_filename(getattr(upload, "filename", "uploaded.csv") or "uploaded.csv")
            try:
                if dataset_label.lower().endswith(".parquet"):
                    df = pd.read_parquet(io.BytesIO(raw_bytes))
                else:
                    df = pd.read_csv(io.BytesIO(raw_bytes))
            except Exception as exc:
                raise HTTPException(status_code=422, detail={"error": "invalid_csv", "message": f"Cannot parse uploaded file: {exc}"})
        elif dataset_id_form:
            did = str(dataset_id_form).strip()
            meta = dataset_service.get_dataset_meta(did)
            dataset_label = meta.get("filename", did)
            df = dataset_service._load_dataframe(did)
        else:
            raise HTTPException(status_code=422, detail={"error": "missing_input", "message": "Provide a CSV 'file' or 'dataset_id'."})
    else:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=422, detail={"error": "invalid_json", "message": f"Invalid JSON: {exc}"})
        did = body.get("dataset_id")
        if not did:
            raise HTTPException(status_code=422, detail={"error": "missing_dataset_id", "message": "Provide 'dataset_id' or upload a CSV file."})
        target_column = body.get("target_column")
        include_ai_summary = bool(body.get("include_ai_summary", True))
        iqr_multiplier = float(body.get("iqr_multiplier", 1.5))
        meta = dataset_service.get_dataset_meta(did)
        dataset_label = meta.get("filename", did)
        df = dataset_service._load_dataframe(did)

    if df.empty:
        raise HTTPException(status_code=422, detail={"error": "empty_dataset", "message": "Dataset has no rows."})

    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(
        None,
        lambda: run_batch_analytics_profile(
            df=df,
            target_column=target_column,
            include_ai_summary=include_ai_summary,
            iqr_multiplier=iqr_multiplier,
        ),
    )
    result["dataset_name"] = dataset_label
    saved = save_report("analytics_profile", result)
    result["report_id"] = saved["report_id"]
    result["report_path"] = saved["path"]
    return result


# ── Preserved top-level convenience routes ────────────────────────────────────

@router.get("/models", tags=["Models"])
async def list_models_top() -> dict:
    from routers.models import list_models
    res = await list_models()
    res["active_model_id"] = model_registry.get_active_model_id()
    return res


@router.get("/metrics", tags=["Metrics"])
async def get_metrics_top(model_id: Optional[str] = Query(default=None)) -> dict:
    from routers.models import get_metrics
    resolved_id = model_id or model_registry.get_active_model_id()
    if not resolved_id:
        raise ModelNotFoundError("No models available to return metrics for.", model_id="none")
    return await get_metrics(resolved_id)


@router.post("/train", response_model=TrainStarted, tags=["Training"])
async def train_top(req: TrainRequest) -> TrainStarted:
    from routers.training import start_training
    return await start_training(req)


@router.post("/explain/shap", tags=["Explainability"])
async def explain_shap_top(request: Request) -> dict:
    return await _dispatch_explain(request, "shap")


@router.post("/explain/lime", tags=["Explainability"])
async def explain_lime_top(request: Request) -> dict:
    return await _dispatch_explain(request, "lime")


async def _dispatch_explain(request: Request, method: str) -> dict:
    content_type = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("file")
        model_id = str(form.get("model_id") or "").strip() or None
        instance_idx = int(form.get("instance_idx") or 0)
        max_disp = int(form.get("max_display_features") or 10)
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(status_code=422, detail={"error": "missing_file", "message": "Upload a CSV file under 'file'."})
        df = pd.read_csv(io.BytesIO(await upload.read()))
        if df.empty:
            raise HTTPException(status_code=422, detail={"error": "empty_dataset", "message": "CSV has no rows."})
        idx = min(max(instance_idx, 0), len(df) - 1)
        input_row = df.iloc[idx].to_dict()
    else:
        body = await request.json()
        model_id = body.get("model_id")
        input_row = body.get("input_row") or body.get("record") or {k: v for k, v in body.items() if k not in ("model_id", "max_display_features")}
        max_disp = int(body.get("max_display_features", 10))

    resolved_id, _, _ = resolve_model(model_id)
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        lambda: run_explanation(
            model_id=resolved_id,
            input_row=input_row,
            method=method,
            max_display=max_disp,
        ),
    )


# ── SOC Overview, Experiment Tracking & Reports ───────────────────────────────

@router.get("/soc/overview", tags=["SENTINELX"])
async def soc_overview() -> dict:
    stats = get_soc_overview_stats()
    models = model_registry.list_models()
    active_id = model_registry.get_active_model_id()
    active_model = next((m for m in models if m["model_id"] == active_id), None)
    return {
        **stats,
        "total_models": len(models),
        "active_model": active_model,
        "models_summary": [
            {
                "model_id": m["model_id"],
                "model_type": m["model_type"],
                "accuracy": m.get("accuracy"),
                "f1_score": m.get("f1_score"),
                "is_active": m.get("is_active", False),
            }
            for m in models
        ],
    }


@router.get("/tracking/experiments", tags=["Tracking"])
async def tracking_experiments() -> dict:
    from services import experiment_tracker
    try:
        postgres_runs = experiment_tracker.get_all_runs()
    except Exception:
        postgres_runs = []
    json_runs = list_json_experiments()
    mlflow_data = list_mlflow_runs()
    return {
        "mlflow": mlflow_data,
        "mlflow_info": get_mlflow_info(),
        "json_experiments": json_runs,
        "postgres_experiments": postgres_runs,
    }


@router.get("/reports", tags=["Reports"])
async def get_reports(report_type: Optional[str] = Query(default=None), limit: int = Query(default=100, ge=1, le=500)) -> dict:
    items = list_reports(report_type=report_type, limit=limit)
    return {"reports": items, "total": len(items)}


@router.get("/reports/{report_id}", tags=["Reports"])
async def get_report_detail(report_id: str) -> dict:
    doc = load_report(report_id)
    if doc is None:
        raise HTTPException(status_code=404, detail={"error": "report_not_found", "report_id": report_id})
    return doc


@router.get("/reports/{report_id}/export", tags=["Reports"])
async def export_report(report_id: str, format: str = Query(default="json", pattern="^(json|csv|pdf)$")) -> Response:
    doc = load_report(report_id)
    if doc is None:
        raise HTTPException(status_code=404, detail={"error": "report_not_found", "report_id": report_id})

    safe_id = sanitize_filename(report_id)
    if format == "json":
        return Response(
            content=json.dumps(doc, indent=2, default=str),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="sentinelx_report_{safe_id}.json"'},
        )
    if format == "csv":
        csv_bytes = export_report_csv(doc)
        return Response(
            content=csv_bytes,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="sentinelx_report_{safe_id}.csv"'},
        )
    pdf_bytes = export_report_pdf(doc)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="sentinelx_report_{safe_id}.pdf"'},
    )
