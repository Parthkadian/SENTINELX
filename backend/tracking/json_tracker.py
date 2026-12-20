"""
Structured JSON experiment tracker — persists full experiment records on disk.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from core.config import get_settings
from core.logger import get_logger
from core.security import assert_within_base, sanitize_filename

logger = get_logger("json_tracker")


def _tracking_dir() -> Path:
    p = Path(get_settings().tracking_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_json_experiment(record: Dict[str, Any]) -> str:
    """Persist a structured JSON experiment record and return its file path."""
    run_id = sanitize_filename(str(record.get("run_id") or "unknown"))
    out_path = _tracking_dir() / f"run_{run_id}.json"
    assert_within_base(_tracking_dir(), out_path)
    out_path.write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")
    logger.info("Saved JSON experiment record", extra={"run_id": run_id})
    return str(out_path)


def list_json_experiments(limit: int = 100) -> List[Dict[str, Any]]:
    """List all saved JSON experiment records newest-first."""
    tdir = _tracking_dir()
    records: List[Dict[str, Any]] = []
    for f in sorted(tdir.glob("run_*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            records.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            continue
        if len(records) >= limit:
            break
    return records


def get_json_experiment(run_id: str) -> Optional[Dict[str, Any]]:
    safe_id = sanitize_filename(run_id)
    p = _tracking_dir() / f"run_{safe_id}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
