<div align="center">

# 🛡️ SENTINELX

### AI Security Intelligence & Explainable Network Intrusion Detection Platform

*Detect Earlier. Explain Deeper.*

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![XGBoost](https://img.shields.io/badge/ML-XGBoost%20%26%20Random%20Forest-EB6E1F?style=for-the-badge)](https://xgboost.readthedocs.io/)
[![Explainable AI](https://img.shields.io/badge/XAI-SHAP%20%26%20LIME-6E56CF?style=for-the-badge)](https://shap.readthedocs.io/)
[![MLflow](https://img.shields.io/badge/Tracking-MLflow%20%2B%20PostgreSQL-0194E2?style=for-the-badge&logo=mlflow&logoColor=white)](https://mlflow.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

<br />

![SENTINELX Threat Tracker SOC Dashboard](docs/assets/sentinelx-soc-dashboard.jpg)

</div>

---

## Overview

**SENTINELX** is an end-to-end **Explainable AI Network Intrusion Detection & Security Intelligence Platform** (evolved from **XAI-NIDS**). Most ML-based intrusion detection prototypes stop at a raw binary score; SENTINELX unifies **leakage-free detection**, **dual explainability (SHAP + LIME)**, **LLM-assisted threat & business intelligence**, **distribution drift & outlier analytics**, and **persistent experiment tracking** inside a dark-themed **SOC Command Dashboard**.

### Why SENTINELX?

- **Zero Target Leakage:** Splits train/test data *before* fitting categorical encoders, scalers, RFE feature selectors, or SMOTE class balancing, while stripping identifier (`id`, `Unnamed:*`) and cross-target (`label` vs `attack_cat`) columns.
- **Triangulated Explainability:** Combines **TreeSHAP** additive attributions and **LIME** local surrogate weights so SOC analysts can inspect *why* any network flow was flagged.
- **Resilient Threat Intelligence:** Generates structured 9-section Pydantic-validated threat reports and aggregated batch executive summaries via **Groq (`llama-3.1-8b-instant`)**, with a deterministic evidence-based fallback engine when offline or unconfigured.
- **Production-Ready Storage & Observability:** Tracks runs, parameters, metrics, and artifacts across **MLflow**, **PostgreSQL 16** (SQLAlchemy 2.0), and structured JSON records, with persistent background training jobs.

---

## Key Capabilities

| Pillar | Capabilities |
| :--- | :--- |
| **Leakage-Free ML Pipeline** | Binary (`label`: Normal vs Attack) and Multiclass (`attack_cat`: Normal, Generic, Exploits, Fuzzers, DoS, Reconnaissance, Analysis, Backdoor, Shellcode, Worms) training on **UNSW-NB15** and compatible tabular IDS CSVs using **XGBoost** & **Random Forest** with optional **Optuna** tuning. |
| **Evaluation Suite** | Full held-out metrics: Accuracy, Precision, Recall, F1-Score, ROC-AUC, Confusion Matrix, Classification Report, ROC Curve, Precision-Recall Curve, and feature importances. |
| **SHAP & LIME XAI** | Per-flow TreeSHAP feature contributions, direction toward Attack/Normal, percentage share, cumulative waterfall & summary plots, plus LIME condition weights and local fidelity $R^2$ scoring. |
| **Generative Threat & BI** | Grounded **Threat Intelligence Reports** for individual flows and **Business Intelligence Summaries** over aggregated batch analytics (raw CSV rows are never sent to the LLM). |
| **Analytics & Drift Hub** | Dataset profiling, threat trend shifts, Pearson correlation pairs, **IQR outlier detection** (`Q1`, `Q3`, `IQR`, lower/upper bounds), and distribution drift checks (PSI, KS test, KL divergence). |
| **SOC Dashboard (`frontend/`)** | **Command:** Overview (Threat Tracker), Detection, Intelligence, Batch Scan, Analytics, Models, Experiments, Reports (JSON/CSV/PDF export). **Pipeline:** Datasets, Train Model, XAI Explorer, Intel Lab, Validation. |

---

## System Architecture

```mermaid
flowchart LR
    UI["React 18 + TypeScript + Vite\nSOC Dashboard (:5173 / :3000)"] -->|/api & /ws| NGINX["NGINX Reverse Proxy\n(:3000 in Docker)"]
    NGINX --> API["FastAPI Backend\n(:8000)"]
    API --> ML["ML & Plugin Engine\nXGBoost · Random Forest · Optuna · SMOTE"]
    API --> XAI["Explainability Engine\nTreeSHAP · LIME"]
    API --> AN["Analytics & Drift\nProfiler · IQR Outliers · Correlation · PSI/KS/KL"]
    API --> LLM["Groq LLaMA 3.1\nStructured Reports + Deterministic Fallback"]
    API --> PG[("PostgreSQL 16\nExperiments & Reports")]
    API --> MLF["MLflow Tracking\n(:5000)"]
```

### Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, TailwindCSS, Recharts, Framer Motion, Zustand |
| **Backend API** | FastAPI, Pydantic v2, Uvicorn, WebSockets |
| **Machine Learning** | scikit-learn, XGBoost, Optuna, imbalanced-learn (SMOTE), Pandas, NumPy, SciPy |
| **Explainable AI** | SHAP (`TreeExplainer`), LIME (`LimeTabularExplainer`), Matplotlib, Seaborn |
| **Generative AI** | Groq API (`llama-3.1-8b-instant`) + deterministic rule/evidence fallback |
| **Tracking & Database** | PostgreSQL 16 (`psycopg2` + SQLAlchemy 2.0), MLflow, JSON experiment records |
| **Infrastructure** | Docker, Docker Compose, NGINX |

---

## Quick Start

### Option 1: Docker Compose (Full Stack)

Starts **PostgreSQL**, **MLflow**, **FastAPI Backend**, **React Frontend**, and **NGINX** together:

1. Configure environment variables (optional — needed only for live Groq reports):
   ```powershell
   copy .env.example .env
   # Add GROQ_API_KEY in .env if desired
   ```
2. Build and launch all services:
   ```powershell
   docker compose up --build
   ```

| Service | URL | Port |
| :--- | :--- | :--- |
| **SENTINELX SOC Dashboard** | http://localhost:3000 | `3000` |
| **FastAPI Backend** | http://localhost:8000 | `8000` |
| **Swagger / OpenAPI Docs** | http://localhost:8000/docs | `8000` |
| **MLflow Tracking UI** | http://localhost:5000 | `5000` |

---

### Option 2: Local Development (PowerShell / Separate Terminals)

#### 1. Start PostgreSQL
Start only the database container with Docker (requires Docker Desktop running), or point `DATABASE_URL` in `backend/.env` to a local PostgreSQL 16 instance:
```powershell
docker compose up -d postgres
```

#### 2. Start the FastAPI Backend
Run from inside `backend/` so `backend/.env` and relative directories (`./saved_models`, `./uploaded_datasets`, `./plugins`, `./mlruns`) resolve properly:
```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

#### 3. Start the Frontend
In a second terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173** — Vite automatically proxies `/api` and `/ws` requests to `http://localhost:8000`.

---

## Testing & Verification

**Backend Test Suite (Pytest):**
```powershell
cd backend
python -m pytest tests/ -v --tb=short
```

**Frontend Build, Typecheck & Tests (Vitest):**
```powershell
cd frontend
npm run typecheck
npm run build
npm test
```

---

## Core API Endpoints

| Endpoint | Description |
| :--- | :--- |
| `GET /` & `GET /health` | Platform status, active model ID, Groq configuration state, and PostgreSQL connectivity |
| `POST /predict` | Threat class, attack probability, and risk level from JSON record(s) or CSV/Parquet upload |
| `POST /analyze` | Full single-flow investigation (ML prediction + SHAP + LIME + Groq structured report) |
| `POST /analyze-csv` | Batch CSV detection with risk distribution, attack categories, SHAP plots, and BI summary |
| `POST /analytics/batch-profile` | Dataset profiling, missing values, correlation pairs, IQR outliers, trends, and optional BI |
| `/api/v1/*` | Datasets, training, models, prediction, explainability, experiments, and drift validation |
| `/api/v2/*` | Intelligence, visualizations, background jobs, session, system telemetry, and Model Lab |

Full interactive schema documentation is available at **`http://localhost:8000/docs`** while the backend is running.

---

## Repository Structure

```text
SENTINELX/
├── backend/
│   ├── main.py                  # FastAPI app factory (/api/v1, /api/v2, /api/sentinelx, /)
│   ├── core/                    # Settings (config.py), PostgreSQL engine (database.py), logging, middleware
│   ├── app/                     # Leakage-free preprocessing, training, evaluation, and XAI core
│   ├── plugins/                 # Extensible ML plugin registry (xai_ids_plugin.py)
│   ├── analytics/               # Dataset profiler, trends, correlation, IQR outliers, BI engine
│   ├── tracking/                # MLflow and JSON experiment trackers
│   ├── services/                # Prediction, threat analysis, Groq LLM, reports, model registry, jobs
│   ├── routers/                 # Versioned v1/v2 routers + top-level SENTINELX routes
│   ├── schemas/                 # Pydantic v2 request/response schemas
│   └── tests/                   # Pytest unit & integration suites
├── frontend/                    # React 18 + TypeScript + Vite + TailwindCSS SOC Dashboard
│   ├── src/api/                 # Typed API client
│   ├── src/pages/               # SOC Overview, Detection, Intelligence, Batch Scan, Analytics, Models, etc.
│   └── src/components/          # Reusable charts, tables, and XAI visualizers
├── docs/
│   └── assets/                  # Dashboard screenshots & documentation
├── mlflow/                      # MLflow tracking server Dockerfile
├── nginx/                       # NGINX reverse proxy config
├── docker-compose.yml           # PostgreSQL + MLflow + Backend + Frontend + NGINX
├── Makefile                     # Convenience dev, build, test, lint, and Docker targets
└── .env.example                 # Environment variable template
```

---

## Datasets

SENTINELX is designed for **UNSW-NB15** (`label` for binary, `attack_cat` for multiclass) and also supports **NSL-KDD** or custom tabular network flow CSVs containing a header row and a target column (`<= 200 MB` default limit).
