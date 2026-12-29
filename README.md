# Packo — Intelligent Food Packaging Recommendation System

> **Smart Packaging. Smarter Freshness.**

Packo is a food-packaging decision-support platform that combines food-science rules, machine learning and multi-criteria optimization to identify suitable packaging materials for different food products and storage conditions.

It evaluates packaging performance, shelf-life requirements, Modified Atmosphere Packaging (MAP), sustainability and cost to generate explainable packaging recommendations.

---

## Problem & User Journey

### The Problem

Choosing the wrong packaging can accelerate food spoilage, compromise product quality, increase transportation losses and create unnecessary packaging waste.

Traditional material selection often requires consulting multiple technical references, comparing barrier properties and evaluating storage requirements separately.

Packo brings these considerations into one structured decision-support workflow.

### The User Journey

1. **Define the food product:** Select a food commodity or enter its physical, chemical and biological characteristics.
2. **Configure storage conditions:** Specify temperature, humidity, storage type, handling conditions and desired shelf life.
3. **Generate recommendations:** Evaluate packaging materials through food-science rules, ML signals and preference-weighted ranking.
4. **Explore results:** Compare the top five materials, technical specifications, MAP requirements, estimated shelf life, sustainability and cost.
5. **Understand decisions:** Inspect material explanations, run What-If scenarios and generate engineering reports.

---

## Key Features

| Feature | Description |
|---|---|
| Hybrid Recommendations | Combines food-science rules, ML signals, sustainability and cost to rank packaging materials. |
| Food Safety Gate | Evaluates pH, water activity and storage conditions before allowing recommendations. |
| Material Knowledge Base | Structured packaging properties, test conditions, references and provenance information. |
| MAP Analysis | Estimates oxygen and carbon dioxide transmission requirements using Fick's-law mass balance. |
| Shelf-Life Estimation | Combines Q10 temperature approximation and packaging barrier alignment. |
| Sustainability Analysis | Evaluates recyclability, biodegradability, renewable content, weight efficiency and reusability. |
| Cost Optimization | Compares illustrative packaging costs and performance-to-cost ratios. |
| Explainable Results | Shows material-level scoring contributions and why alternative materials may not qualify. |
| What-If Analysis | Simulates one-variable changes and evaluates their effect on recommendations and safety. |
| Experimental ML Pipeline | Supports experimental data import, quality assessment, grouped validation and regression training. |
| Reports & Analytics | Provides interactive dashboards, recommendation history, comparisons and downloadable PDF reports. |
| Administration | Provides role-based access, material management, rule configuration and experimental-data review. |

---

## Hybrid Recommendation Engine

Packo uses a three-layer recommendation architecture rather than relying on a general-purpose chatbot.

### Layer 1 — Food-Science Rule Engine

Evaluates food and packaging compatibility through configurable rules covering:

- Moisture and oxygen barrier requirements.
- Fat oxidation and grease resistance.
- Fresh-produce respiration.
- Temperature and freezing resistance.
- Light protection.
- High-acid and hot-fill compatibility.
- Microbial risk and transportation handling.

A separate food-safety gate evaluates critical conditions and blocks unsafe or insufficiently supported scenarios.

### Layer 2 — Machine Learning

The current demonstration pipeline uses Scikit-learn:

- `RandomForestClassifier` for material suitability signals.
- `RandomForestRegressor` for auxiliary shelf-life signals.
- `OneHotEncoder` and `StandardScaler` for preprocessing.

The current demonstration model uses **1,200 synthetic training records** and covers 15 canonical material classes.

### Layer 3 — Preference-Weighted Ranking

Combines the rule score, ML signal, sustainability score and cost score into a weighted compatibility index.

Users can select:

- Balanced
- High Sustainability
- Performance First

The system returns the top five packaging recommendations with supporting explanations.

---

## Packaging Analysis

### Material Knowledge Base

Packo includes 20 structured packaging materials, including:

- Polyethylene: LDPE and HDPE.
- Polypropylene: PP and BOPP.
- PET and PVC.
- Aluminum foil and metallized films.
- Paper and corrugated board.
- Glass and metal cans.
- PLA, cellulose, chitosan and starch-based materials.
- Multilayer laminates, breathable films and vacuum structures.

Material properties include OTR, WVTR, tensile strength, thickness, density, sealability and relevant test conditions.

### Modified Atmosphere Packaging

The MAP module evaluates:

- Product respiration rates.
- Oxygen and carbon dioxide transmission requirements.
- Product mass and headspace volume.
- Effective packaging surface area.
- Oxygen depletion and anaerobic risks.

Fick's-law-based mass-balance calculations estimate the required gas transmission characteristics.

### Shelf-Life Estimation

Uses a Q10 temperature approximation, packaging barrier alignment and an auxiliary synthetic ML signal to estimate shelf-life ranges.

The output includes baseline, recommended and target shelf-life comparisons.

---

## Experimental Data & Model Development

Packo includes an experimental-data workflow designed to support the transition from synthetic demonstration models to experimentally grounded regression models.

**Stage 3A — Experimental Data Foundation**

- CSV and JSON imports.
- Measurement validation and unit normalization.
- Duplicate detection and provenance tracking.
- Administrative approval and rejection.
- Immutable raw-data preservation and audit logs.

**Stage 3B — Data Quality & Training Eligibility**

- Scientific data-quality assessment.
- Independent experiment grouping.
- Near-duplicate detection.
- Leakage-safe grouped train/test splitting.
- Per-property training eligibility.

**Stage 3C — Experimental Model Training**

- Independent regression models for nine packaging properties.
- GroupKFold cross-validation.
- Baseline comparison.
- Untouched test-set evaluation.
- MAE, RMSE and R² metrics.
- Residual and material-level analysis.
- Laboratory and material generalization reporting.
- Versioned evaluation reports and model artifacts.

Experimental models remain inactive until an appropriate model-governance and validation process is established.

---

## Exact Runtime Architecture

Packo follows a modular monolithic architecture.

```text
                 React + TypeScript
                       │
                 REST API / JWT
                       │
                       ▼
                  FastAPI Backend
                       │
          ┌────────────┼────────────┐
          │            │            │
          ▼            ▼            ▼
      Food Science    ML Layer    Optimization
        Rules       Scikit-learn  Sustainability
          │            │          & Cost
          └────────────┼────────────┘
                       │
                       ▼
              Recommendation Results
                       │
          ┌────────────┼────────────┐
          ▼            ▼            ▼
       MAP & Shelf   What-If      PDF Reports
       Life Analysis Analysis
                       │
                       ▼
                SQLAlchemy ORM
                       │
                       ▼
                SQLite / PostgreSQL
```

### Code Architecture Map

| Capability | Implementation |
|---|---|
| Hybrid recommendation | `backend/app/recommendation/hybrid_engine.py` |
| Food-science rules | `backend/app/rules/food_science_rules.py` |
| Food-safety validation | `backend/app/rules/food_safety_gate.py` |
| Food matching | `backend/app/services/food_matcher.py` |
| ML demonstration pipeline | `backend/app/ml/model_manager.py` |
| Synthetic dataset generation | `backend/app/ml/dataset_generator.py` |
| MAP calculations | `backend/app/rules/map_analyzer.py` |
| Shelf-life estimation | `backend/app/services/shelf_life_service.py` |
| Sustainability analysis | `backend/app/services/sustainability_service.py` |
| Cost optimization | `backend/app/services/cost_service.py` |
| Experimental data | `backend/app/services/` and experimental-data API modules |
| Frontend application | `frontend/src/` |
| Database migrations | `backend/migrations/` |

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS |
| UI & Visualization | Recharts, React Router, Lucide Icons |
| Backend | Python, FastAPI, Pydantic |
| Database | SQLAlchemy, Alembic, SQLite, PostgreSQL-compatible schema |
| Machine Learning | Scikit-learn, Pandas, NumPy, SciPy |
| Authentication | JWT, Argon2, Role-Based Access Control |
| Reports | ReportLab |
| Testing | Pytest, HTTPX, Vitest, React Testing Library |
| Version Control | Git, GitHub Actions |

---

## Installation & Setup

### Prerequisites

- Python 3.11+
- Node.js 18+
- npm
- Git

### 1. Clone the repository

```powershell
git clone https://github.com/varshininalluri/Packo.git
cd Packo
```

### 2. Configure the backend

```powershell
Copy-Item .env.example backend\.env
```

Configure the required secrets and database settings in `backend/.env`. Use strong private values for `SECRET_KEY` and `DEFAULT_ADMIN_PASSWORD`.

### 3. Install and start the backend

```powershell
cd backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt

alembic upgrade head
python -m seed.run_seed

uvicorn app.main:app --reload --port 8000
```

### 4. Install and start the frontend

Open another PowerShell terminal:

```powershell
cd Packo\frontend

npm install
npm run dev
```

### 5. Access Packo

| Service | URL |
|---|---|
| Frontend | http://127.0.0.1:5173 |
| Backend | http://127.0.0.1:8000 |
| Swagger API | http://127.0.0.1:8000/docs |
| Health Check | http://127.0.0.1:8000/api/health |

---

## API & Testing

Interactive API documentation is available through FastAPI Swagger UI.

```powershell
# Backend tests
cd backend
pytest

# Frontend tests
cd frontend
npm test

# Production build
npm run build
```

The test suites cover authentication, authorization, food-safety validation, recommendation logic, experimental-data workflows, scenario analysis and frontend functionality.

---

## AI-Assisted Form Filling (Feature 1)

The Analyze page includes an optional text box where you can describe a product in plain words to pre-fill editable form fields for review (`POST /api/assistant/extract-form`).

- Extracts only explicitly stated values with exact supporting quotes from your description; ungrounded values are dropped and missing fields stay blank.
- Never chooses or ranks packaging materials, sets OTR/WVTR values, estimates shelf life, or decides food safety.
- Marks whether each form field is a pre-filled default, extracted from your description, edited by you, loaded from a preset, or explicitly confirmed.
- If no API key is configured or the API is unavailable, the manual Analyze form continues to work normally.

> **Privacy notice:** Product descriptions submitted through this helper are sent to **Google's Generative Language API** (default model `gemini-3.1-flash-lite`, fallback `gemma-4-26b-a4b-it`). Do not enter confidential, proprietary, trade-secret, or personal details.

### Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `GEMMA_API_KEY` | *(blank)* | Google API key; leave blank to disable the helper |
| `GEMMA_MODEL` | `gemini-3.1-flash-lite` | Primary extraction model |
| `GEMMA_FALLBACK_MODEL` | `gemma-4-26b-a4b-it` | Fallback model on temporary `503`/`429` or transport errors |
| `GEMMA_TIMEOUT_SECONDS` | `20` | Per-attempt timeout (seconds) |
| `GEMMA_TOTAL_DEADLINE_SECONDS` | `45` | Strict overall deadline across retries and fallback |
| `GEMMA_MAX_RETRIES_PER_MODEL` | `1` | Bounded retries per model with exponential backoff and jitter |
| `AI_RATE_LIMIT_MAX` / `AI_RATE_LIMIT_WINDOW_SECONDS` | `15` / `60` | Per-user rate limit for extraction requests |

---

## Scientific Scope & Technical Boundaries

Packo is a decision-support and engineering-analysis platform. Its outputs must be interpreted within the limitations of the underlying data and calculation methods.

1. **Synthetic ML data:** The current demonstration model uses synthetic training records, not genuine experimental packaging measurements.
2. **Material properties:** Some values are sourced typical ranges, while others are estimates or unavailable. They are not substitutes for grade-specific supplier technical data sheets or laboratory measurements.
3. **Experimental models:** Experimental training infrastructure is implemented, but genuine experimental records and validated experimental models have not yet been established.
4. **Compatibility scores:** Weighted engineering alignment indices, not calibrated probabilities.
5. **Shelf-life estimates:** Q10-based approximations, not validated food-safety predictions or regulatory expiry dates.
6. **MAP calculations:** Depend on respiration rates, gas gradients, film properties and storage assumptions.
7. **Sustainability:** A screening index, not a formal ISO 14040/14044 life-cycle assessment.
8. **Cost estimates:** Illustrative assumptions, not live supplier quotations.
9. **Deployment:** Local SQLite operation does not by itself establish production readiness or PostgreSQL deployment validation.

Packo should not replace laboratory testing, validated food-safety processes or qualified packaging-engineering decisions.

---

## Future Development

- Integrate genuine experimental packaging datasets.
- Complete experimental model governance and controlled model activation.
- Validate shelf-life and MAP estimates against independent measurements.
- Expand material-property coverage and supplier-specific data.
- Improve production deployment, monitoring and PostgreSQL validation.
- Develop more comprehensive scientific benchmarking.

---

## Project

**Packo — Intelligent Food Packaging Recommendation System**

Developed by **Varshini Nalluri**

[GitHub Repository](https://github.com/varshininalluri/Packo)

**Smart Packaging. Smarter Freshness.**
