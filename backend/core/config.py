"""
Pydantic-settings configuration — reads from .env, never hardcodes secrets or paths.
Supports both SENTINELX env vars (MODEL_DIR, DATA_DIR, REPORT_DIR, GROQ_API_KEY, etc.)
and legacy XAI-NIDS env vars (MODEL_SAVE_DIR, DATASET_UPLOAD_DIR, EXPERIMENT_DB_PATH).
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Directories & Database ───────────────────────────────────────────────
    dataset_upload_dir: str = "./uploaded_datasets"
    model_save_dir: str = "./saved_models"
    database_url: str = "postgresql+psycopg2://sentinelx:sentinelx@localhost:5432/sentinelx"

    # SENTINELX canonical directory aliases (override legacy defaults when supplied)
    data_dir: str = ""
    model_dir: str = ""
    report_dir: str = "./reports"
    tracking_dir: str = "./tracking_records"

    # ── Groq LLM Configuration ───────────────────────────────────────────────
    groq_api_key: str = Field(default="", repr=False)
    groq_model: str = "llama-3.1-8b-instant"
    groq_timeout_seconds: float = 30.0
    groq_max_retries: int = 2

    # ── MLflow Configuration ─────────────────────────────────────────────────
    mlflow_tracking_uri: str = "./mlruns"
    mlflow_experiment_name: str = "SENTINELX-NIDS"

    # ── Network / Server ─────────────────────────────────────────────────────
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    streamlit_port: int = 8501

    # ── Limits ───────────────────────────────────────────────────────────────
    max_dataset_size_mb: int = 200
    shap_max_rows: int = 5000
    optuna_trials: int = 30
    lime_num_features: int = 10
    test_size: float = 0.2
    random_state: int = 42

    # ── CORS ─────────────────────────────────────────────────────────────────
    cors_origins: List[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:8501",
        "http://localhost:80",
    ]

    # ── Logging ──────────────────────────────────────────────────────────────
    log_level: str = "INFO"

    # ── Plugin ───────────────────────────────────────────────────────────────
    plugin_dir: str = "./plugins"

    # ── ML Core ──────────────────────────────────────────────────────────────
    ml_core_path: str = "../../xai-intrusion-detection-system"

    # ── App meta ─────────────────────────────────────────────────────────────
    app_name: str = "SENTINELX — AI Security Intelligence Platform"
    app_version: str = "2.0.0"
    default_plugin: str = "xai_ids"

    @model_validator(mode="after")
    def sync_dir_aliases(self) -> "Settings":
        # Respect explicit DATA_DIR / MODEL_DIR if provided and legacy vars were not explicitly set
        if self.data_dir and not os.getenv("DATASET_UPLOAD_DIR"):
            self.dataset_upload_dir = self.data_dir
        elif not self.data_dir:
            self.data_dir = self.dataset_upload_dir

        if self.model_dir and not os.getenv("MODEL_SAVE_DIR"):
            self.model_save_dir = self.model_dir
        elif not self.model_dir:
            self.model_dir = self.model_save_dir
        return self

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors(cls, v: object) -> List[str]:
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                return json.loads(v)
            return [o.strip() for o in v.split(",")]
        return v  # type: ignore[return-value]

    def resolve_dirs(self) -> None:
        """Create all required directories on startup."""
        for attr in ("dataset_upload_dir", "model_save_dir", "report_dir", "tracking_dir"):
            val = getattr(self, attr, "")
            if val:
                Path(val).mkdir(parents=True, exist_ok=True)
        # Ensure local file-based mlflow dir exists if not an HTTP/PostgreSQL/file URI
        if self.mlflow_tracking_uri and not self.mlflow_tracking_uri.startswith(
            ("http://", "https://", "postgresql://", "postgresql+psycopg2://", "file://")
        ):
            Path(self.mlflow_tracking_uri).mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
