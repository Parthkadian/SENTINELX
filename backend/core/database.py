"""
SQLAlchemy 2.0 Database Engine & Schema for SENTINELX.

Uses PostgreSQL exclusively via DATABASE_URL (postgresql://... or postgresql+psycopg2://...).
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from sqlalchemy import (
    Column,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    create_engine,
    text,
)
from sqlalchemy.engine import Engine

from core.config import get_settings
from core.logger import get_logger

logger = get_logger("database")

metadata = MetaData()

experiments_table = Table(
    "experiments",
    metadata,
    Column("run_id", String(128), primary_key=True),
    Column("timestamp", String(64), nullable=False),
    Column("model_type", String(64), nullable=False),
    Column("dataset_filename", String(255), nullable=False),
    Column("dataset_row_count", Integer, nullable=False),
    Column("hyperparameters", Text, nullable=False),
    Column("accuracy", Float, nullable=False),
    Column("f1_score", Float, nullable=False),
    Column("precision_score", Float, nullable=False),
    Column("recall_score", Float, nullable=False),
    Column("training_duration_seconds", Float, nullable=False),
    Column("roc_auc", Float, nullable=True),
    Column("confusion_matrix", Text, nullable=True),
)

reports_table = Table(
    "aegis_reports",
    metadata,
    Column("report_id", String(128), primary_key=True),
    Column("report_type", String(64), nullable=False, index=True),
    Column("created_at", String(64), nullable=False),
    Column("filename", String(255), nullable=False),
    Column("summary_json", Text, nullable=False),
    Column("payload_json", Text, nullable=False),
)

_ENGINE_CACHE: Dict[str, Engine] = {}
_INITIALIZED_URLS: set[str] = set()


def normalize_database_url(raw_url: str) -> str:
    url = (raw_url or "").strip()
    if not url:
        raise ValueError("DATABASE_URL must be configured for PostgreSQL (SQLite is disabled).")
    if url.lower().startswith("sqlite"):
        raise ValueError("SQLite is disabled in SENTINELX; configure a PostgreSQL DATABASE_URL.")
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def get_resolved_database_url() -> str:
    settings = get_settings()
    return normalize_database_url(settings.database_url)


def is_postgres_url(url: Optional[str] = None) -> bool:
    target = url or get_resolved_database_url()
    return target.startswith("postgresql")


def get_engine() -> Engine:
    url = get_resolved_database_url()
    engine = _ENGINE_CACHE.get(url)
    if engine is None:
        engine = create_engine(
            url,
            pool_pre_ping=True,
            future=True,
            connect_args={"connect_timeout": 3},
        )
        _ENGINE_CACHE[url] = engine
    if url not in _INITIALIZED_URLS:
        metadata.create_all(engine)
        _INITIALIZED_URLS.add(url)
    return engine


def get_database_status() -> dict:
    connected = False
    try:
        eng = get_engine()
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        connected = True
    except Exception as exc:
        logger.warning("Database health check failed", extra={"backend": "postgresql", "error": str(exc)})
    return {"backend": "postgresql", "connected": connected}
