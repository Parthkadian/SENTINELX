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
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge)](LICENSE)

<br />

![SENTINELX Threat Tracker SOC Dashboard](docs/assets/sentinelx-soc-dashboard.jpg)

</div>

---

## 🚀 Overview

**SENTINELX** is an end-to-end **Explainable AI Network Intrusion Detection & Security Intelligence Platform** (evolved from **XAI-NIDS**) designed to mimic a modern **Security Operations Center (SOC)**. Most ML-based IDS prototypes stop at a raw binary score; SENTINELX goes further by uniting:

- **Detection:** Identifies malicious network traffic anomalies across binary (`label`) and multiclass (`attack_cat`: Normal, Generic, Exploits, Fuzzers, DoS, Reconnaissance, Analysis, Backdoor, Shellcode, Worms) traffic with leakage-free preprocessing.
- **Dual Explainability (SHAP & LIME):** Uses **TreeSHAP** additive attributions and **LIME** local surrogate weights to explain *why* a flow was flagged, highlighting the exact network features (such as byte loads, TTLs, packet rates, and connection states).
- **Contextual Intelligence:** Feeds SHAP/LIME metrics and flow feature data natively into **Groq (`llama-3.1-8b-instant`)** via context-injected prompt engineering to generate structured, 9-section Pydantic-validated threat intelligence reports for Tier-1 analysts—with a deterministic evidence-based fallback when offline or unconfigured.
- **Batch Processing:** Enables security engineers to upload large CSV or Parquet flow captures for bulk threat hunting, risk distribution analysis, and representative SHAP explanations.
- **Data Analytics Hub:** Extracts macro-level descriptive and diagnostic analytics including dataset profiling, attack trend analysis, Pearson feature correlation matrices, statistical **IQR outlier detection**, and distribution drift checks (PSI, KS test, KL divergence).
- **Automated Business Insights:** Dynamically generates executive business-focused intelligence reports from aggregated batch statistics via Groq LLaMA 3.1 (raw CSV rows are never sent to the LLM).
- **Experiment Tracking:** Persistently tracks model versions, hyperparameters, confusion matrices, and evaluation metrics across **MLflow**, **PostgreSQL 16**, and structured JSON records.

---

## 🧠 System Architecture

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

### Zero-Leakage Engineering Guarantees

- Splits train/test sets **before** fitting categorical encoders, scalers, RFE feature selectors, or SMOTE class balancing.
- Strips identifier columns (`id`, `Unnamed:*`) and cross-target columns (`label` vs `attack_cat`) to prevent target leakage.
- Runs long training and XAI workloads via a persistent background job manager with WebSocket progress streaming and disk state recovery.

---

## 🏗️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Machine Learning Pipeline** | XGBoost, Random Forest, scikit-learn, Optuna, imbalanced-learn (SMOTE), UNSW-NB15 |
| **Explainable AI** | SHAP (`TreeExplainer`), LIME (`LimeTabularExplainer`) |
| **AI Reasoning** | Groq API (`llama-3.1-8b-instant`), Context-injected Prompt Engineering, Pydantic v2 Structured Output + Deterministic Fallback |
| **Data Analytics & Visualization** | Pandas, NumPy, SciPy (IQR Outlier Method, PSI/KS/KL Drift), Matplotlib, Seaborn, Recharts |
| **Backend & APIs** | FastAPI, Uvicorn, WebSockets, Pydantic Schema Validation, RESTful Microservices |
| **Database & Tracking** | PostgreSQL 16 (`psycopg2` + SQLAlchemy 2.0), MLflow, JSON Experiment Records |
| **Frontend & Deployment** | React 18, TypeScript, Vite, TailwindCSS (Dark SOC Theme), Framer Motion, Zustand, Docker, Docker Compose, NGINX |
| **Testing** | Pytest, Vitest, React Testing Library, MSW |

---

## ⚙️ Installation & Setup (Dockerized — Recommended)

The fastest way to run all services (**PostgreSQL**, **MLflow**, **FastAPI Backend**, **React Frontend**, and **NGINX**) is via Docker Compose:

### 1️⃣ Clone Repository

```powershell
git clone https://github.com/Parthkadian/SENTINELX.git
cd SENTINELX
```

### 2️⃣ Configure Environment Variables

Create a `.env` file in the root directory from the template (optional — needed only for live Groq LLM reports; deterministic fallback works without an API key):

```powershell
copy .env.example .env
# Edit .env and add GROQ_API_KEY=your_groq_api_key_here
```

*(Never commit your `.env` file to version control!)*

### 3️⃣ Launch with Docker Compose

```powershell
docker compose up --build -d
```

| Service | URL | Port |
| :--- | :--- | :--- |
| **SENTINELX SOC Dashboard** | http://localhost:3000 | `3000` |
| **FastAPI Backend** | http://localhost:8000 | `8000` |
| **Swagger / OpenAPI Docs** | http://localhost:8000/docs | `8000` |
| **MLflow Tracking UI** | http://localhost:5000 | `5000` |

---

## 💻 Local Development Setup (Without Docker)

### 1. Start PostgreSQL

Start just the PostgreSQL container with Docker (or point `DATABASE_URL` in `backend/.env` to a local PostgreSQL 16 instance):

```powershell
docker compose up -d postgres
```

### 2. Start the FastAPI Backend

Run from inside `backend/` so `backend/.env` and relative paths (`./saved_models`, `./uploaded_datasets`, `./plugins`, `./mlruns`) resolve properly:

```powershell
cd backend
pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Start the Frontend

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** — Vite automatically proxies `/api` and `/ws` requests to `http://localhost:8000`.

---

## ▶️ Usage & Endpoints

### 🛡️ SOC Dashboard (`http://localhost:3000` in Docker / `http://localhost:5173` locally)

The dashboard organizes analyst and ML workflows into two workspaces:

- **Command Workspace:**
  - **Overview (Threat Tracker):** Live telemetry KPIs, Threat Pipeline funnel, Security Activity breakdown, Model Performance trends, and Top Threat Categories.
  - **Detection & Intelligence:** Single-flow threat triage with ML probability scoring, Risk Level classification, SHAP/LIME feature breakdowns, and structured Groq LLaMA 3.1 analyst reports.
  - **Batch Scan:** Upload CSV network captures for bulk threat hunting, category breakdown, and automated executive BI summaries.
  - **Analytics:** Dataset health profiling, numerical/categorical distributions, correlation matrices, and IQR outlier detection.
  - **Models, Experiments & Reports:** Inspect active detectors, compare MLflow + PostgreSQL tracked runs (Accuracy, Precision, Recall, F1, ROC-AUC), and export reports (JSON / CSV / PDF).
- **Pipeline Workspace:**
  - **Datasets, Train Model, XAI Explorer, Intel Lab & Validation:** Upload/introspect datasets, run custom or Optuna-tuned training jobs with live WebSocket logs, explore global/local explanations, and evaluate dataset drift (PSI, KS, KL).

### ⚙️ FastAPI Swagger UI (`http://localhost:8000/docs`)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` & `/health` | Platform health, active model ID, Groq status, and PostgreSQL connectivity |
| `POST` | `/predict` | Binary/multiclass threat prediction from JSON record(s) or CSV/Parquet upload |
| `POST` | `/analyze` | Full single-flow ML inference + SHAP + LIME + Groq structured threat report |
| `POST` | `/analyze-csv` | Accepts `.csv` uploads for bulk threat hunting, SHAP plots, and BI summary |
| `POST` | `/analytics/batch-profile` | Full data profiling, IQR outlier detection, correlation matrices, trends, and batch LLM insights |
| `POST` | `/api/v1/models/train` | Trigger background model training (Random Forest / XGBoost + optional Optuna tuning) |
| `*` | `/api/v1/*` & `/api/v2/*` | Dataset management, model registry, explainability, experiments, drift validation, jobs, and telemetry |

---

## 🔄 Model Training & Re-Training

You can train or re-train models interactively without writing boilerplate scripts:

1. Navigate to **Pipeline → Datasets** (`POST /api/v1/datasets/upload`) to upload a UNSW-NB15, NSL-KDD, or compatible labeled CSV (`<= 200 MB`).
2. Open **Pipeline → Train Model** (`POST /api/v1/models/train`), choose **XGBoost** or **Random Forest**, enable **Optuna** hyperparameter search (or supply custom hyperparameters), and start training.
3. Monitor live progress via WebSockets; the trained model bundle, preprocessing artifacts, and metrics are saved automatically to `backend/saved_models/` and logged to **MLflow** and **PostgreSQL**.

---

## 🧪 Testing & Verification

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

## 📦 Repository Structure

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
│   └── assets/                  # Dashboard screenshots & architecture documentation
├── mlflow/                      # MLflow tracking server Dockerfile
├── nginx/                       # NGINX reverse proxy config
├── docker-compose.yml           # PostgreSQL + MLflow + Backend + Frontend + NGINX
├── Makefile                     # Convenience dev, build, test, lint, and Docker targets
├── LICENSE                      # MIT License
└── .env.example                 # Environment variable template
```

---

## 📊 Datasets

SENTINELX is built for **UNSW-NB15** (`label` for binary, `attack_cat` for multiclass) and also supports **NSL-KDD** or custom tabular network flow CSVs containing a header row and a target column (`<= 200 MB` default limit).

---

## 👨‍💻 Author

**Parth Kadian**  
GitHub: [@Parthkadian](https://github.com/Parthkadian)

---

## 📜 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
