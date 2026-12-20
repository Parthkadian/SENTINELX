"""
Report persistence & export service (JSON, CSV, PDF) stored in REPORT_DIR.
Powers SOC Overview telemetry and Reports page downloads.
"""
from __future__ import annotations

import csv
import io
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import get_settings
from core.logger import get_logger
from core.security import assert_within_base, sanitize_filename

logger = get_logger("report_service")


def _report_dir() -> Path:
    p = Path(get_settings().report_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_report(
    report_type: str,
    payload: Dict[str, Any],
    report_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Persist a structured JSON report under REPORT_DIR and return metadata."""
    rid = report_id or str(uuid.uuid4())
    safe_type = sanitize_filename(report_type)
    ts = datetime.now(tz=timezone.utc).isoformat()
    filename = f"{safe_type}_{rid[:8]}.json"
    out_path = _report_dir() / filename
    assert_within_base(_report_dir(), out_path)

    wrapped = {
        "report_id": rid,
        "report_type": report_type,
        "created_at": ts,
        "filename": filename,
        "data": payload,
    }
    out_path.write_text(json.dumps(wrapped, indent=2, default=str), encoding="utf-8")

    # Persist in PostgreSQL / SQLAlchemy database
    summary = _summarize_report(report_type, payload)
    try:
        from sqlalchemy import select
        from core.database import get_engine, reports_table

        engine = get_engine()
        row_vals = {
            "report_id": rid,
            "report_type": report_type,
            "created_at": ts,
            "filename": filename,
            "summary_json": json.dumps(summary, default=str),
            "payload_json": json.dumps(wrapped, default=str),
        }
        with engine.begin() as conn:
            existing = conn.execute(
                select(reports_table.c.report_id).where(reports_table.c.report_id == rid)
            ).first()
            if existing is not None:
                conn.execute(
                    reports_table.update().where(reports_table.c.report_id == rid).values(**row_vals)
                )
            else:
                conn.execute(reports_table.insert().values(**row_vals))
    except Exception as exc:
        logger.warning("Database report persistence skipped", extra={"report_id": rid, "error": str(exc)})

    logger.info("Saved SENTINELX report", extra={"report_id": rid, "report_type": report_type})
    return {
        "report_id": rid,
        "report_type": report_type,
        "created_at": ts,
        "filename": filename,
        "path": str(out_path),
    }


def list_reports(report_type: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    """List saved reports newest-first (from PostgreSQL when enabled, else REPORT_DIR)."""
    try:
        from sqlalchemy import desc, select
        from core.database import get_engine, is_postgres_url, reports_table

        if is_postgres_url():
            engine = get_engine()
            stmt = select(
                reports_table.c.report_id,
                reports_table.c.report_type,
                reports_table.c.created_at,
                reports_table.c.filename,
                reports_table.c.summary_json,
            ).order_by(desc(reports_table.c.created_at)).limit(limit)
            if report_type:
                stmt = stmt.where(reports_table.c.report_type == report_type)
            with engine.connect() as conn:
                rows = conn.execute(stmt).fetchall()
            return [
                {
                    "report_id": r.report_id,
                    "report_type": r.report_type,
                    "created_at": r.created_at,
                    "filename": r.filename,
                    "summary": json.loads(r.summary_json),
                }
                for r in rows
            ]
    except Exception as exc:
        logger.warning("PostgreSQL list_reports fallback to disk", extra={"error": str(exc)})

    rdir = _report_dir()
    items: List[Dict[str, Any]] = []
    for f in sorted(rdir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
            rtype = doc.get("report_type", "unknown")
            if report_type and rtype != report_type:
                continue
            data = doc.get("data", {})
            items.append({
                "report_id": doc.get("report_id", f.stem),
                "report_type": rtype,
                "created_at": doc.get("created_at", ""),
                "filename": f.name,
                "summary": _summarize_report(rtype, data),
            })
        except Exception:
            continue
        if len(items) >= limit:
            break
    return items


def _summarize_report(rtype: str, data: Dict[str, Any]) -> Dict[str, Any]:
    if rtype == "threat_analysis":
        pred = data.get("prediction", {})
        return {
            "predicted_class": pred.get("predicted_class"),
            "attack_probability": pred.get("attack_probability"),
            "risk_level": pred.get("risk_level"),
            "model_identifier": pred.get("model_identifier"),
        }
    if rtype == "batch_csv":
        return {
            "filename": data.get("filename"),
            "total_records": data.get("total_records", 0),
            "normal_count": data.get("normal_count", 0),
            "attack_count": data.get("attack_count", 0),
            "critical_high_count": (
                data.get("risk_distribution", {}).get("CRITICAL", 0)
                + data.get("risk_distribution", {}).get("HIGH", 0)
            ),
            "model_identifier": data.get("model_identifier"),
            "attack_category_distribution": data.get("attack_category_distribution", {}),
        }
    if rtype == "analytics_profile":
        profile = data.get("profile", {})
        trends = data.get("trends", {})
        return {
            "row_count": profile.get("row_count", 0),
            "column_count": profile.get("column_count", 0),
            "attack_count": trends.get("attack_count", 0),
            "normal_count": trends.get("normal_count", 0),
        }
    return {}


def load_report(report_id: str) -> Optional[Dict[str, Any]]:
    try:
        from sqlalchemy import select
        from core.database import get_engine, is_postgres_url, reports_table

        if is_postgres_url():
            engine = get_engine()
            with engine.connect() as conn:
                row = conn.execute(
                    select(reports_table.c.payload_json).where(reports_table.c.report_id == report_id)
                ).first()
            if row is not None:
                return json.loads(row.payload_json)
    except Exception as exc:
        logger.warning("PostgreSQL load_report fallback to disk", extra={"error": str(exc)})

    rdir = _report_dir()
    for f in rdir.glob("*.json"):
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
            if doc.get("report_id") == report_id or f.stem == report_id:
                return doc
        except Exception:
            continue
    return None


def export_report_csv(doc: Dict[str, Any]) -> bytes:
    """Convert a report payload to downloadable CSV bytes."""
    data = doc.get("data", {})
    buf = io.StringIO()

    if doc.get("report_type") == "batch_csv" and data.get("predictions"):
        preds = data["predictions"]
        fieldnames = list(preds[0].keys())
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for row in preds:
            writer.writerow(row)
    else:
        writer = csv.writer(buf)
        writer.writerow(["section", "key", "value"])
        for k, v in data.items():
            if isinstance(v, dict):
                for sub_k, sub_v in v.items():
                    writer.writerow([k, sub_k, json.dumps(sub_v, default=str) if isinstance(sub_v, (dict, list)) else sub_v])
            else:
                writer.writerow(["root", k, json.dumps(v, default=str) if isinstance(v, (dict, list)) else v])

    return buf.getvalue().encode("utf-8")


def export_report_pdf(doc: Dict[str, Any]) -> bytes:
    """Generate a clean PDF summary of any SENTINELX report using fpdf2."""
    from fpdf import FPDF

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "SENTINELX - AI Security Intelligence Report", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 6, f"Report ID: {doc.get('report_id', 'N/A')}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Report Type: {doc.get('report_type', 'N/A')}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Generated At: {doc.get('created_at', 'N/A')}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    data = doc.get("data", {})
    rtype = doc.get("report_type")

    def _write_block(title: str, body: str) -> None:
        pdf.set_font("Helvetica", "B", 11)
        safe_title = title.encode("latin-1", "replace").decode("latin-1")
        pdf.cell(0, 7, safe_title, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        safe_body = str(body).encode("latin-1", "replace").decode("latin-1")
        pdf.multi_cell(0, 5, safe_body)
        pdf.ln(2)

    if rtype == "threat_analysis":
        pred = data.get("prediction", {})
        intel = data.get("intelligence_report", {})
        _write_block("Detection Summary", (
            f"Predicted Class: {pred.get('predicted_class')}\n"
            f"Attack Probability: {round(float(pred.get('attack_probability', 0)) * 100, 2)}%\n"
            f"Risk Level: {pred.get('risk_level')}\n"
            f"Model ID: {pred.get('model_identifier')}"
        ))
        _write_block("Executive Summary", intel.get("executive_summary", ""))
        _write_block("SHAP-Based Explanation", intel.get("shap_based_explanation", ""))
        _write_block("Possible Security Impact", intel.get("possible_security_impact", ""))
        _write_block("Recommended Mitigations", "\n".join(f"- {m}" for m in intel.get("recommended_mitigation_actions", [])))
        _write_block("Analyst Investigation Notes", intel.get("analyst_investigation_notes", ""))
    elif rtype == "batch_csv":
        intel = data.get("intelligence_report", {})
        _write_block("Batch Summary", (
            f"File: {data.get('filename')}\n"
            f"Total Records: {data.get('total_records')}\n"
            f"Normal: {data.get('normal_count')} | Attacks: {data.get('attack_count')} ({data.get('attack_rate_pct')}%)\n"
            f"Risk Distribution: {json.dumps(data.get('risk_distribution', {}))}\n"
            f"Attack Categories: {json.dumps(data.get('attack_category_distribution', {}))}"
        ))
        _write_block("Executive Overview", intel.get("executive_overview", ""))
        _write_block("Outlier & Trend Findings", intel.get("outlier_findings", ""))
        _write_block("Recommended Actions", "\n".join(f"- {a}" for a in intel.get("recommended_analyst_actions", [])))
    else:
        intel = data.get("business_intelligence", {})
        profile = data.get("profile", {})
        _write_block("Dataset Profile", (
            f"Rows: {profile.get('row_count')} | Columns: {profile.get('column_count')} | "
            f"Duplicates: {profile.get('duplicate_rows')} | Missing Cells: {profile.get('total_missing_values')}"
        ))
        if intel:
            _write_block("Executive Overview", intel.get("executive_overview", ""))
            _write_block("Dataset Health", intel.get("dataset_health", ""))
            _write_block("Outlier Findings", intel.get("outlier_findings", ""))
            _write_block("Recommended Actions", "\n".join(f"- {a}" for a in intel.get("recommended_analyst_actions", [])))

    return bytes(pdf.output())


def get_soc_overview_stats() -> Dict[str, Any]:
    """Aggregate real SOC metrics from persisted reports and active models."""
    reports = list_reports(limit=200)
    total_analyzed = 0
    normal_count = 0
    attack_count = 0
    critical_high_count = 0
    attack_dist: Dict[str, int] = {}
    recent_activity: List[Dict[str, Any]] = []

    for r in reports:
        s = r.get("summary", {})
        rtype = r.get("report_type")
        if rtype == "batch_csv":
            total_analyzed += int(s.get("total_records", 0))
            normal_count += int(s.get("normal_count", 0))
            attack_count += int(s.get("attack_count", 0))
            critical_high_count += int(s.get("critical_high_count", 0))
            for k, v in (s.get("attack_category_distribution") or {}).items():
                attack_dist[k] = attack_dist.get(k, 0) + int(v)
            recent_activity.append({
                "timestamp": r.get("created_at"),
                "type": "Batch CSV",
                "target": s.get("filename"),
                "attacks": s.get("attack_count", 0),
                "total": s.get("total_records", 0),
                "risk": "HIGH" if s.get("critical_high_count", 0) > 0 else "LOW",
                "report_id": r.get("report_id"),
            })
        elif rtype == "threat_analysis":
            total_analyzed += 1
            pred_cls = str(s.get("predicted_class", "Unknown"))
            risk = str(s.get("risk_level", "LOW"))
            is_norm = pred_cls.lower() in ("normal", "0", "benign")
            if is_norm:
                normal_count += 1
            else:
                attack_count += 1
                attack_dist[pred_cls] = attack_dist.get(pred_cls, 0) + 1
            if risk in ("CRITICAL", "HIGH"):
                critical_high_count += 1
            recent_activity.append({
                "timestamp": r.get("created_at"),
                "type": "Single Analysis",
                "target": pred_cls,
                "attacks": 0 if is_norm else 1,
                "total": 1,
                "risk": risk,
                "report_id": r.get("report_id"),
            })

    return {
        "total_analyzed_traffic": total_analyzed,
        "normal_traffic_count": normal_count,
        "detected_attacks": attack_count,
        "critical_high_events": critical_high_count,
        "attack_distribution": attack_dist,
        "recent_threat_activity": recent_activity[:20],
        "total_saved_reports": len(reports),
    }
