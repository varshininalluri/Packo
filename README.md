# Packo – Intelligent Food Packaging Recommendation System

**Smart Packaging. Smarter Freshness.**

Packo is a scientifically transparent food-packaging decision-support platform that evaluates food commodity characteristics, packaging material properties, storage and logistics conditions, shelf-life targets, sustainability criteria, and packaging costs to rank suitable packaging solutions.

It combines deterministic food-science rules, a safety validation gate, structured material property records, a scikit-learn demonstration pipeline, and preference-weighted hybrid ranking. Packo is an engineering decision-support tool — not a chatbot, not a laboratory substitute, and not a food-safety certification system.

---

## Contents

- [Project Overview](#project-overview)
- [Problem & Proposed Solution](#problem--proposed-solution)
- [User Journey](#user-journey)
- [Key Features](#key-features)
- [Exact Runtime Architecture](#exact-runtime-architecture)
- [Three-Layer Hybrid Recommendation Engine](#three-layer-hybrid-recommendation-engine)
- [Food Packaging Materials Knowledge Base](#food-packaging-materials-knowledge-base)
- [MAP Analysis & Shelf-Life Estimation](#map-analysis--shelf-life-estimation)
- [Sustainability & Cost Optimization](#sustainability--cost-optimization)
- [Explainability & What-If Analysis](#explainability--what-if-analysis)
- [Experimental Data Pipeline (Stages 3A–3C)](#experimental-data-pipeline-stages-3a3c)
- [Model Training & Evaluation](#model-training--evaluation)
- [Technology Stack](#technology-stack)
- [Code Architecture Map](#code-architecture-map)
- [Database Design](#database-design)
- [Installation & Setup](#installation--setup)
- [Environment Configuration](#environment-configuration)
- [Running the Application](#running-the-application)
- [API Documentation](#api-documentation)
- [Testing & Verification](#testing--verification)
- [Screenshots](#screenshots)
- [Scientific Scope & Technical Limitations](#scientific-scope--technical-limitations)
- [Future Enhancements](#future-enhancements)
- [License & Acknowledgements](#license--acknowledgements)

---

## Project Overview

Selecting packaging for a food product requires balancing gas and moisture barrier performance, respiration requirements, mechanical durability, thermal compatibility, microbial safety constraints, end-of-life sustainability, and unit cost. Packo centralizes these evaluations in a full-stack web application backed by a normalized relational database, an explainable recommendation engine, an isolated experimental-data staging and regression pipeline, and downloadable PDF reporting.

Key design principles:

- **Food safety before ranking:** Low-acid, high-water-activity ambient foods without validated thermal processing or cold-chain control are blocked before any packaging ranking or shelf-life estimate is generated.
- **Data provenance over false precision:** Literature typical values, estimated ranges, unavailable entries, synthetic ML demonstration signals, and imported experimental measurements are tagged separately.
- **Reproducible explanations:** Recommendation sessions persist version-2 immutable snapshots (`summary_json["scoring_snapshot"]`) of rule weights, ML signals, and the 20-material catalog so historical explanations remain reproducible after catalog edits.
- **Strict experimental isolation:** Stages 3A–3C stage, validate, assess, split, and train isolated regression artifacts without modifying or replacing the active `SYNTHETIC_DEMO_DATA` model or live recommendation scoring.

---

## Problem & Proposed Solution

### Problem

Food processors, startups, researchers, and agricultural producers routinely compare packaging materials across fragmented technical datasheets that report OTR and WVTR under inconsistent thickness, temperature, and humidity conditions. General-purpose chatbots or ad-hoc spreadsheets rarely enforce food-safety prerequisites, distinguish living respiring produce from oxidation-sensitive dry foods, disclose synthetic vs. measured data, or preserve why an alternative was rejected.

### Solution

Packo implements a modular monolithic decision-support platform (FastAPI + SQLAlchemy + scikit-learn + React/TypeScript) that:

1. Collects structured food, storage, transport, and packaging-preference inputs with Zod/Pydantic validation.
2. Runs an explicit **Phase 2 food-safety gate** before scoring or shelf-life estimation.
3. Evaluates 20 packaging materials through configurable food-science rules, sustainability screening, illustrative cost evaluation, and auxiliary ML signals (excluded cleanly for untrained material classes).
4. Generates Top-5 recommendations with specification comparison tables, MAP guidance, Q10-based shelf-life estimates, interactive Recharts analytics, and ReportLab PDF reports.
5. Provides **Why Not This Material?** diagnostics across all 20 catalog materials and **One-Input What-If** sensitivity analysis with distinct scenario-consistency checks.
6. Includes an admin-only **Experimental Data Pipeline (Stages 3A–3C)** for importing, auditing, qualifying, grouped-splitting, and training isolated regression models when sufficient real laboratory data becomes available.

---

## User Journey

1. **Authenticate:** Register or sign in with Argon2-hashed credentials and JWT bearer authentication (rate-limited per client IP).
2. **Submit Food Profile:** Enter food identity, composition (moisture, fat, pH, measured or unknown `aw`), microbial risk, respiration rate (fresh produce), sensitivities, storage type/temperature/humidity, logistics intensity, and cost/sustainability preferences.
3. **Safety Gate Check:**
   - If the product is unsafe for ambient storage (low-acid, high or unknown `aw`, without validated cold chain or qualifying declaration), Packo returns a blocking safety notice, preserves the session in history, and withholds ranking and shelf-life estimates.
   - If a processed ambient low-acid product includes a user thermal-process declaration and process details, Packo marks the output **conditional** and propagates non-truncating safety warnings.
4. **Inspect Results:** Review the Top-5 ranked cards, target-vs-material specification matrix, triggered food-science rules, MAP analysis, shelf-life range chart, sustainability breakdown, cost comparison, and downloadable PDF report.
5. **Diagnose Alternatives:** Open **Why Not This Material?** to inspect rule-by-rule deductions, clamping adjustments, safety disqualifiers, and property provenance for all 20 catalog materials using the session's immutable v2 snapshot.
6. **Test Sensitivity:** Run ephemeral **One-Input What-If** scenarios (1–5 values for one allow-listed variable) to inspect rank/score/safety/consistency changes without altering the saved analysis.
7. **Administer Data & Experimental Pipeline:** Administrators manage material costs, rule weights/activation, references, CSV/JSON experimental imports (Stage 3A), data quality & eligibility (Stage 3B), and isolated regression training readiness (Stage 3C).

---

## Key Features

- **Hybrid recommendation engine:** Configurable food-science rules, auxiliary scikit-learn RandomForest signals (`SYNTHETIC_DEMO_DATA`), sustainability screening, and illustrative cost scoring.
- **Food-safety validation gate:** Blocks unsafe ambient low-acid high-`aw` configurations; treats unknown `aw` conservatively rather than silently estimating it from moisture content; preserves critical warnings without truncation.
- **Exact food-name matching:** Normalized, singular/plural, and curated alias matching (`match_food_commodity`) replacing unsafe substring matching (e.g., `"Ice"` does not match `"Basmati Rice"`, `"Strawberry"` matches `"Strawberries"`).
- **20-material structured knowledge base:** Stores monolayer and multilayer materials with ranges, units, ASTM/ISO test conditions, provenance statuses, and scientific references.
- **MAP & shelf-life modules:** Commodity-aware passive vs. active MAP guidance using Fick's-law mass-balance assumptions, plus Q10 temperature-scaled shelf-life ranges with phase-boundary warnings.
- **Why Not This Material?:** On-demand diagnostic breakdown of all 20 materials with mathematical rule tracing, safety-disqualifier separation, property provenance, and v2 snapshot reproducibility plus live catalog drift detection.
- **One-Input What-If analysis:** Ephemeral sensitivity testing across 21 allow-listed variables with strict server-side validation (`extra="forbid"`, max 5 values), safety-gate re-execution, and distinct `consistent` / `inconsistent` / `not_assessed` storage-consistency reporting.
- **Experimental data foundation (Stages 3A–3C):** CSV/JSON content-sniffed import, unit normalization, duplicate/near-duplicate detection, admin review with immutable raw payloads and audit logs, independent experimental grouping, leakage-safe Union-Find grouped splitting, and isolated property-specific regression training.
- **Reporting & history:** Authenticated session history, side-by-side session comparison, saved product reuse, dashboard KPIs, and ReportLab PDF exports.
- **Security & CI:** Startup validation rejecting missing/short/placeholder secrets, Argon2 password hashing, JWT RBAC (`user`/`admin`), IP-based login/register rate limiting, strict cross-user `404` isolation, code-split React bundle, and GitHub Actions CI.

---

## Exact Runtime Architecture

```mermaid
flowchart TD
    UI["React 19 + TypeScript + Vite Frontend\n(Lazy-loaded pages & analysis panels)"]
    API["FastAPI Backend\n(Auth, Foods, Materials, Recommendations,\nReports, Admin, Experimental Data 3A-3C)"]
    GATE["Phase 2 Food-Safety Gate\n(food_safety_gate.py)"]
    ENGINE["Hybrid Recommendation Engine\n(hybrid_engine.py)"]
    RULES["Layer A: Food-Science Rules\n(food_science_rules.py)"]
    ML["Layer B: Active Demo ML\n(model_manager.py - SYNTHETIC_DEMO_DATA)"]
    ECON["Layer C: Sustainability & Cost\n(sustainability_service.py, cost_service.py)"]
    AUX["MAP & Q10 Shelf-Life\n(map_analyzer.py, shelf_life_service.py)"]
    DIAG["Explainability & What-If\n(explanation_service.py, what_if_service.py,\nmaterial_snapshot.py)"]
    EXP["Experimental Pipeline 3A-3C (Isolated)\n(experimental_data_service.py,\nexperimental_quality_service.py,\ngrouped_split_service.py, experimental_trainer.py)"]
    DB[("PostgreSQL (primary) /\nSQLite (local fallback)\n22 tables via Alembic")]

    UI -->|REST / JSON + JWT| API
    API --> GATE
    GATE -->|Blocked| DB
    GATE -->|Clear / Conditional| ENGINE
    ENGINE --> RULES
    ENGINE --> ML
    ENGINE --> ECON
    ENGINE --> AUX
    ENGINE -->|Persists v2 snapshot| DB
    API --> DIAG
    DIAG -->|Read-only snapshot replay| DB
    API --> EXP
    EXP -->|Isolated staging & audit| DB
```

---

## Three-Layer Hybrid Recommendation Engine

Implemented in `backend/app/recommendation/hybrid_engine.py` (`run_hybrid_recommendation`), the engine evaluates every catalog material using three layers:

1. **Layer A — Food-science rules (`backend/app/rules/food_science_rules.py`):**
   Starts from `BASE_RULE_SCORE = 52.0` and applies modular, traced adjustments through `apply_delta()` for rules `R01`–`R10` (moisture barrier, high-fat oxidation, oxygen sensitivity, fresh produce respiration, frozen low-temp toughness, light/UV sensitivity, high-acid hot-fill compatibility, extended ambient shelf life, high microbial risk, and transport durability) plus category alignments (`Beverages`, carbonated beverages, dried cereals, dried/fresh bakery, nuts/oilseeds, and fluid milk). Active database rule weights scale each rule proportionally relative to `DEFAULT_RULE_WEIGHTS`, preserving baseline outputs at default weights.
2. **Layer B — Auxiliary ML signal (`backend/app/ml/model_manager.py`):**
   Uses a scikit-learn `RandomForestClassifier` trained on 1,200 rows from `dataset_generator.py` (`SYNTHETIC_DEMO_DATA`, covering 15 of the 20 catalog materials). For the 5 untrained materials (`PVC`, `CORRUGATED`, `CELLULOSE`, `CHITOSAN`, `STARCH_BIO`), ML weight is dropped to `0.0` and the remaining weights are re-normalized honestly (no artificial default score).
3. **Layer C — Sustainability, cost & user preferences:**
   Blends rule score, ML signal (when trained), sustainability index, and cost score using preference weights:
   - `balanced` (default): `0.62` rules / `0.13` ML / `0.13` sustainability / `0.12` cost
   - `high` (sustainability priority): `0.56` rules / `0.12` ML / `0.22` sustainability / `0.10` cost
   - `performance_first`: `0.68` rules / `0.14` ML / `0.06` sustainability / `0.12` cost

   Additional adjustments apply a `-10` penalty when `recyclability_requirement=true` and `recyclability_score < 60`, and a cap at `32.0` when fresh-produce anaerobic-risk disqualification is triggered.

---

## Food Packaging Materials Knowledge Base

The seeded database contains **20 packaging materials** (`packaging_materials`), **58 property records** (`material_properties`), **31 packaging structures** (`packaging_structures`), **9 test-condition profiles** (`material_test_conditions`), **20 illustrative cost records** (`packaging_costs`), and **8 scientific references** (`scientific_references`):

- Polyolefins & styrenics/vinyl: `LDPE`, `HDPE`, `PP`, `BOPP`, `PVC`
- Polyester & high-barrier structures: `PET`, `ALU_FOIL`, `MET_FILM`, `MULTILAYER`, `VACUUM_STRUCT`
- Rigid & fiber-based: `GLASS`, `METAL_CAN`, `PAPER`, `CORRUGATED`
- Bio-based / biodegradable: `PLA`, `CELLULOSE`, `CHITOSAN`, `STARCH_BIO`
- Produce-respiration specialty films: `MICRO_PERF`, `BREATHABLE`

Each property record stores units, ranges (or unavailable flags for porous/grade-dependent materials), ASTM/ISO test conditions (temperature, RH, reference thickness), `data_status`, and traceable reference metadata.

---

## MAP Analysis & Shelf-Life Estimation

### Modified Atmosphere Packaging (`backend/app/rules/map_analyzer.py`)

`analyze_map()` evaluates:
- **Fresh fruits and vegetables:** Passive vs. active EMAP suitability, respiration rate demand, Fick's-law steady-state `O2` and `CO2` transmission guidance, package mass/headspace/surface-area assumptions (flagging defaults when omitted), micro-perforation requirements, and anaerobic fermentation risks.
- **Non-produce perishables:** Low-`O2` active MAP / vacuum guidance for meat and seafood with explicit psychrotrophic *Clostridium botulinum* cold-chain warnings.
- **High-fat / oxygen-sensitive dry goods:** Nitrogen-flush / `O2`-absorber guidance (excluding liquid dairy/beverages where rigid low-headspace containers apply).

### Shelf-Life Estimation (`backend/app/services/shelf_life_service.py`)

`estimate_shelf_life()` combines:
- An **80% Q10 temperature-dependent kinetic approximation** anchored to an exact/alias-matched reference commodity (or category fallback), using a `0.65×` minimal-packaging baseline proxy and packaging barrier multiplier.
- A **20% auxiliary `RandomForestRegressor` signal** trained on `SYNTHETIC_DEMO_DATA`.
- Explicit phase-boundary warnings whenever scaling crosses freezing temperatures (`ref_temp <= -5°C` vs `storage_temp >= 0°C` or vice versa) and `|ΔT| > 10°C` cautions.
- Full blocking when the Phase 2 food-safety gate blocks the session.

---

## Sustainability & Cost Optimization

### Sustainability Screening (`backend/app/services/sustainability_service.py`)

Computes a transparent `0–100` screening index:

`0.35 × Recyclability + 0.20 × Biodegradability + 0.15 × Renewable + 0.15 × Weight Efficiency + 0.15 × Reusability`

Includes explicit caveats noting that biodegradability does not imply food-contact safety, home compostability, or equivalent barrier performance, and that the index is not an ISO 14040/14044 Life Cycle Assessment (LCA).

### Cost Comparison (`backend/app/services/cost_service.py`)

Calculates unit cost, cost per 1,000 packages, budget compliance (`-30` cost-score penalty when above `max_packaging_cost_usd`), and performance-to-cost ratio from `packaging_costs` (default basis: `illustrative_assumption`, editable by administrators with actual supplier quotes).

---

## Explainability & What-If Analysis

### Why Not This Material? (Feature 1)

Implemented in `backend/app/services/explanation_service.py` and `backend/app/services/material_snapshot.py`:
- Evaluates **all 20 catalog materials** on demand without inserting extra `recommendation_results` rows.
- Uses **v2 immutable session snapshots** (`MATERIAL_SNAPSHOT_SCHEMA_VERSION = 2`) covering rule weights, active rules, preference weights, ML signals, safety gate, and all material properties, provenance, test conditions, references, structures, costs, and recyclability fields.
- Separately exposes three dimensions:
  1. `scoring_reproducibility` (`exact_snapshot` / `partial_snapshot_current_catalog` / `current_settings_and_catalog`)
  2. `provenance_reproducibility` (`exact_snapshot` / `current_catalog`)
  3. `current_catalog_info` (read-only drift detection comparing live catalog vs. snapshot without silently modifying historical deductions)
- Separates critical `safety_disqualifiers` from ordinary ranking penalties and displays `base_rule_score + sum(rule_trace.delta) = raw_unclamped_rule_score -> clamped rule_score`.

### One-Input What-If Analysis (Feature 2)

Implemented in `backend/app/services/what_if_service.py` and `backend/app/schemas/what_if.py`:
- Strictly allows changing **one** variable from a 21-field allow-list (`1–5` scenario values per request; `ConfigDict(extra="forbid")` rejects multi-variable overrides, extra fields, and user-supplied baselines/scores).
- Runs ephemerally on deep-copied inputs reusing `run_hybrid_recommendation` — never modifies the original saved session, `summary_json`, or `recommendation_results`.
- Re-executes the Phase 2 food-safety gate on every scenario (including allowing blocked sessions to explore safe chilled/acidic alternatives).
- Evaluates storage consistency **independently** from safety (`consistent` | `inconsistent` | `not_assessed`) using disclosed engineering heuristic bands (`frozen: ≤ −10°C`, `chilled: 0–8°C`, `ambient: 15–30°C`), marking inconsistent rankings `diagnostic_only` rather than presenting them as valid recommendations.
- Distinguishes `newly_safety_disqualified`, `became_eligible_again`, `score_changed`, `rank_shifted_by_peers`, and `unchanged`.

---

## Experimental Data Pipeline (Stages 3A–3C)

An admin-only, strictly isolated pipeline prepares Packo for future real laboratory datasets without touching live recommendation behavior.

### Stage 3A — Experimental Data Foundation
- Additive, reversible Alembic migration `7f3a1c9d2e04` creating `experimental_import_batches`, `experimental_data_records`, and `data_audit_logs`.
- Supports CSV and JSON uploads (max `2 MB`, max `500` rows), sniffed strictly by file content (UTF-8 validation, binary rejection).
- Normalizes 9 supported properties (`otr`, `wvtr`, `co2tr`, `tensile_strength`, `puncture_resistance`, `seal_strength`, `seal_temp`, `thickness`, `density`) with explicit unit conversions and physical-bound checks.
- Rejects `synthetic`, `estimated`, and `literature_derived` origins from experimental batches.
- Retains invalid rows with row-level errors/warnings (`invalid` | `valid_incomplete` | `valid_for_review`), detects duplicates via SHA-256 fingerprints, keeps `raw_payload_json` immutable, blocks overwriting approved records (`HTTP 409`), and records immutable audit logs for imports, approvals, rejections, and corrections.

### Stage 3B — Data Quality & Training Eligibility
- Evaluates a 5-stage funnel: `imported` → `schema_valid` → `admin_approved` → `scientifically_reviewable` → `ml_task_eligible`.
- Enforces `lab_organization` for independent group identity (`exp_grp::{lab}::{group}` or date-invariant `sample::{lab}::{sample}`); missing lab identity or missing group/sample IDs yield `insufficiently_documented`.
- Detects near-duplicates using property-specific absolute tolerance floors plus `1%` relative tolerance (excluding intentional distinct replicates of the same sample) and computes global transitive `near_dup_cluster_id` components across all non-rejected rows.
- Evaluates per-property continuous-regression eligibility using preliminary floors (`100` eligible records, `10` independent groups, `3` material classes, `≥ 2` classes spanning `≥ 2` groups). `material_code` represents domain coverage only, not a classification target.
- Implements deterministic Union-Find grouped train/test splitting (`grouped_split_service.py`) requiring `≥ 2` atomic units in both `train` and `test`, keeping `preliminary_eligibility_status`, `split_feasibility_status`, and `scientific_validation_readiness` (`"not_established"`) strictly separate, with automated 5-way post-split leakage verification.

---

## Model Training & Evaluation

### Active Recommendation Pipeline (Demonstration Only)

The live engine uses `backend/app/ml/model_manager.py` trained on `SYNTHETIC_DEMO_DATA` (1,200 heuristic-generated rows, 15 material classes). Its metrics reflect agreement with synthetic heuristics only — not real-world predictive accuracy.

### Isolated Experimental Regression Pipeline (Stage 3C)

Implemented in `backend/app/ml/experimental_trainer.py`:
- Trains separate continuous-regression models per property only when Stage 3B eligibility, grouped split feasibility, and train-side CV requirements (`≥ 3` train atomic units) pass — otherwise returns `not_trainable` (`HTTP 422`).
- Uses `material_code` plus observed pre-measurement numeric conditions (`thickness_um` excluded when predicting `thickness` to prevent target leakage). All learned preprocessing (`SimpleImputer`, `StandardScaler`, `OneHotEncoder`) is fit inside `sklearn.pipeline.Pipeline` strictly on training data.
- Compares `DummyRegressor(strategy="median")`, `Ridge(alpha=1.0)`, `RandomForestRegressor`, and `GradientBoostingRegressor` via train-only `GroupKFold` CV (`n_splits = min(5, train_atomic_units)`). The `test` partition stays untouched until final single-pass evaluation.
- Saves isolated artifacts under `backend/app/ml/experimental_artifacts/<property>/<run_id>/` (`model.joblib`, `split_manifest.json`, `evaluation_report.json`) with **`is_active: false`**.
- Reports `MAE`, `RMSE`, `R²` (including negative values), residual diagnostics, `validation_summary` (per-fold train/val group, atomic-unit, and record counts vs. untouched test), `laboratory_coverage` (highlighting labs in test absent from train), `material_generalization_summary` (`seen_in_train` vs. `unseen_in_train` test metrics with small-sample warnings), and slice metrics by material, lab, and test condition.

> **Not implemented:** **Stage 3D** (experimental model governance, activation, rollback, and live recommendation integration) has **not** been implemented.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 19, TypeScript 5.7, Vite 6, Tailwind CSS v4, React Router 7, React Hook Form + Zod 3, Axios, Recharts 2, Lucide React |
| Backend | Python 3.11+ (verified locally on Python 3.14; CI uses Python 3.12), FastAPI, Pydantic v2, SQLAlchemy 2, Alembic |
| ML & Data | scikit-learn, pandas, NumPy, SciPy, joblib |
| Auth & Reports | Argon2 (`argon2-cffi`), PyJWT (`HS256`), ReportLab, Pillow |
| Database | PostgreSQL (primary target via `psycopg2-binary`), SQLite fallback for local development |
| Testing & CI | pytest + httpx (backend), Vitest + React Testing Library + jsdom (frontend), GitHub Actions (`.github/workflows/ci.yml`) |

---

## Code Architecture Map

| Capability | File Location | Key Functions / Classes |
|---|---|---|
| FastAPI entrypoint & routers | `backend/app/main.py` | `app`, `lifespan`, `health_check` |
| Security & env validation | `backend/app/core/config.py`, `backend/app/core/rate_limit.py` | `Settings`, `is_development`, rate limiter |
| Hybrid recommendation engine | `backend/app/recommendation/hybrid_engine.py` | `run_hybrid_recommendation` |
| Food-safety gate | `backend/app/rules/food_safety_gate.py` | `evaluate_food_safety_gate`, `resolve_water_activity`, `cap_preserving_critical` |
| Food-science rule engine | `backend/app/rules/food_science_rules.py` | `evaluate_material_rules`, `determine_target_requirements`, `DEFAULT_RULE_WEIGHTS`, `BASE_RULE_SCORE` |
| Exact food matching | `backend/app/services/food_matcher.py` | `match_food_commodity`, `normalize_food_name` |
| Active demo ML manager | `backend/app/ml/model_manager.py` | `MLModelManager`, `ml_manager` |
| Synthetic demo generator | `backend/app/ml/dataset_generator.py` | `generate_synthetic_dataset`, `MATERIAL_CODES` |
| MAP analyzer (Fick's law) | `backend/app/rules/map_analyzer.py` | `analyze_map` |
| Shelf-life estimator (Q10 + ML) | `backend/app/services/shelf_life_service.py` | `estimate_shelf_life` |
| Sustainability screener | `backend/app/services/sustainability_service.py` | `evaluate_sustainability` |
| Cost comparator | `backend/app/services/cost_service.py` | `evaluate_cost` |
| Explainability service | `backend/app/services/explanation_service.py` | `list_all_candidates`, `explain_candidate` |
| Material catalog snapshots | `backend/app/services/material_snapshot.py` | `snapshot_material`, `hydrate_material_snapshot`, `detect_material_catalog_drift`, `MATERIAL_SNAPSHOT_SCHEMA_VERSION` |
| What-If sensitivity service | `backend/app/services/what_if_service.py`, `backend/app/schemas/what_if.py` | `list_what_if_variables`, `run_what_if_analysis`, `assess_storage_consistency`, `WhatIfRequest` |
| Experimental import (3A) | `backend/app/services/experimental_data_service.py`, `backend/app/models/experimental.py` | `import_experimental_file`, `approve_record`, `reject_record`, `correct_record`, `get_import_schema`, `SUPPORTED_PROPERTIES` |
| Data quality & eligibility (3B) | `backend/app/services/experimental_quality_service.py` | `get_quality_summary`, `list_record_quality`, `get_property_eligibility`, `get_groups_summary`, `resolve_experimental_group`, `assess_record_quality` |
| Grouped splitting (3B) | `backend/app/services/grouped_split_service.py` | `compute_grouped_split`, `preview_property_grouped_split` |
| Experimental training (3C) | `backend/app/ml/experimental_trainer.py` | `get_training_readiness`, `train_experimental_property_model`, `list_training_runs`, `get_training_run_detail` |
| PDF report generator | `backend/app/reports/pdf_generator.py` | ReportLab PDF export builder |
| API route modules | `backend/app/api/` | `auth.py`, `foods.py`, `materials.py`, `recommendations.py`, `shelf_life.py`, `sustainability.py`, `cost.py`, `reports.py`, `dashboard.py`, `admin.py`, `experimental_data.py` |
| Frontend analysis & admin UI | `frontend/src/pages/`, `frontend/src/components/` | `ResultsPage.tsx`, `WhyNotMaterialPanel.tsx`, `WhatIfPanel.tsx`, `AdminPage.tsx`, `ExperimentalDataSection.tsx`, `ExperimentalQualityPanel.tsx`, `ExperimentalTrainingPanel.tsx` |

Additional project docs live in [`documentation/`](documentation/): [architecture.md](documentation/architecture.md), [database-design.md](documentation/database-design.md), [api-documentation.md](documentation/api-documentation.md), and [user-guide.md](documentation/user-guide.md).

---

## Database Design

Packo uses SQLAlchemy ORM with Alembic migrations (current head: `7f3a1c9d2e04`, upgraded from `422ac6851b21`). Total tables: **22** (plus `alembic_version`).

- **Core catalog & users (19 tables):** `users`, `roles`, `food_categories`, `food_commodities`, `food_properties`, `saved_products`, `scientific_references`, `packaging_materials`, `packaging_structures`, `material_test_conditions`, `material_properties`, `packaging_costs`, `packaging_compatibility_rules`, `recommendation_sessions`, `recommendation_results`, `recommendation_specifications`, `shelf_life_predictions`, `sustainability_assessments`, `generated_reports`.
- **Stage 3A experimental foundation (3 tables):** `experimental_import_batches`, `experimental_data_records`, `data_audit_logs`.

Verified live local SQLite database state (`backend/food_packaging_ai.db`, gitignored): `users=4`, `packaging_materials=20`, `material_properties=58`, `food_commodities=26`, `recommendation_sessions=6`, `recommendation_results=30`, **`experimental_import_batches=0`**, **`experimental_data_records=0`**, **`data_audit_logs=0`**.

---

## Installation & Setup

All commands below use **Windows PowerShell**.

### 1. Clone the repository

```powershell
git clone https://github.com/varshininalluri/Packo.git
cd Packo
```

### 2. Backend setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure backend environment

Copy the example file into `backend\.env` and set **private** values (startup rejects missing, short, default, or placeholder values):

```powershell
Copy-Item ..\.env.example .\.env
# Generate a strong SECRET_KEY (48+ url-safe bytes):
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

For quick local development without PostgreSQL, set `DATABASE_URL=sqlite:///./food_packaging_ai.db` in `backend\.env`.

### 4. Apply Alembic migrations

```powershell
alembic upgrade head
```

Seed data (roles, 20 materials, 26 commodities, 10 rules, 8 references, bootstrap admin) initializes automatically on backend startup via `init_db()`.

### 5. Frontend setup

In a second PowerShell terminal:

```powershell
cd frontend
npm install
```

Requires Node.js compatible with Vite 6 (CI runs Node.js 22).

---

## Environment Configuration

Key variables from [`.env.example`](.env.example):

| Variable | Purpose | Notes |
|---|---|---|
| `APP_NAME` | API & app display title | `"Packo — Intelligent Food Packaging Recommendation System"` |
| `ENVIRONMENT` | Runtime mode | `development` or `production` |
| `DATABASE_URL` | SQLAlchemy connection string | PostgreSQL primary (`postgresql+psycopg2://...`), SQLite fallback (`sqlite:///./food_packaging_ai.db`) |
| `SECRET_KEY` | JWT signing key | **Required**, minimum 32 chars; placeholders/defaults rejected on startup |
| `DEFAULT_ADMIN_EMAIL` | Bootstrap admin email | Set your own private address |
| `DEFAULT_ADMIN_PASSWORD` | Bootstrap admin password | **Required**, minimum 12 chars; placeholders/defaults rejected on startup |
| `DEFAULT_DEMO_USER_EMAIL` / `DEFAULT_DEMO_USER_PASSWORD` | Optional dev-only demo user | Seeded only when `ENVIRONMENT=development` and both values are provided |
| `CORS_ORIGINS` | Comma-separated allowed origins | Default `http://localhost:5173,http://127.0.0.1:5173` |
| `LOGIN_RATE_LIMIT_MAX` / `LOGIN_RATE_LIMIT_WINDOW_SECONDS` | Login rate limit | Default `10` requests / `60` s per IP |
| `REGISTER_RATE_LIMIT_MAX` / `REGISTER_RATE_LIMIT_WINDOW_SECONDS` | Register rate limit | Default `5` requests / `60` s per IP |
| `REPORTS_DIR` / `ML_MODELS_DIR` | Local artifact paths | Defaults `./generated_reports`, `./ml_artifacts` (gitignored) |
| `VITE_API_BASE_URL` | Frontend API base URL | Default `http://localhost:8000` (Vite also proxies `/api` to `http://localhost:8000`) |

Never commit `.env`, database credentials, JWT secrets, or real passwords.

---

## Running the Application

**Terminal 1 — Backend (FastAPI):**

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend (Vite):**

```powershell
cd frontend
npm run dev
```

Local development URLs (verified in `frontend/vite.config.ts` and `backend/app/main.py`):

- Frontend UI: `http://localhost:5173`
- Backend API: `http://localhost:8000`
- Health endpoint: `http://localhost:8000/api/health`
- Interactive Swagger / OpenAPI docs: `http://localhost:8000/docs`

---

## API Documentation

Interactive OpenAPI schemas are served at `/docs` when the backend is running. Major endpoint groups:

- **Auth (`/api/auth`):** `POST /register`, `POST /login`, `GET /me`, `PUT /me`
- **Foods & Materials (`/api/foods`, `/api/materials`):** catalog browsing, category filters, references, saved products
- **Recommendations (`/api/recommendations`):**
  - `POST /analyze`, `GET ""`, `GET /{session_id}`, `POST /compare`, `DELETE /{session_id}`
  - `GET /{session_id}/candidates`, `GET /{session_id}/explain/{material_id}` (Feature 1)
  - `GET /what-if/variables`, `POST /{session_id}/what-if` (Feature 2)
- **Domain Modules:** `POST /api/shelf-life/predict`, `POST /api/sustainability/analyze`, `POST /api/cost/compare`, `GET /api/reports/{id}/download`, `GET /api/dashboard/summary`
- **Admin (`/api/admin`):** statistics, users, material updates, rule toggling/weight updates, demo ML status/retrain, references, health
- **Experimental Data Pipeline (`/api/admin/experimental-data`, admin-only):**
  - Stage 3A: `GET /schema`, `POST /import`, `GET /batches`, `GET /batches/{batch_id}`, `GET /records/{record_id}`, `POST /records/{record_id}/approve`, `POST /records/{record_id}/reject`, `PUT /records/{record_id}/correct`, `GET /audit-logs`
  - Stage 3B: `GET /quality/summary`, `GET /quality/records`, `GET /quality/records/{record_id}`, `GET /quality/eligibility`, `GET /quality/eligibility/{property_name}`, `GET /quality/groups`, `GET /quality/split-preview/{property_name}`
  - Stage 3C: `GET /training/readiness`, `POST /training/run/{property_name}`, `GET /training/runs`, `GET /training/runs/{run_id}`

---

## Testing & Verification

Latest verified results executed against the current codebase:

| Suite | Command | Verified Result |
|---|---|---|
| Backend automated tests | `pytest backend` (inside `backend/.venv` or Python env) | **130 passed** (1521 warnings: 1 `StarletteDeprecationWarning` for `httpx`/`TestClient` and 1520 benign `sklearn.utils.parallel.delayed` joblib warnings in `test_what_if_phase5_f2.py`) |
| Frontend unit tests | `cd frontend; npm test -- --run` | **10 passed (10)** |
| TypeScript & production build | `cd frontend; npm run build` (`tsc -b && vite build`) | **Succeeded** (lazy-loaded chunks including `ResultsPage`, `WhyNotMaterialPanel`, `WhatIfPanel`, `AdminPage`, `ExperimentalDataSection`, `ExperimentalQualityPanel`, `ExperimentalTrainingPanel`) |
| Alembic migration round-trip | Tested inside `test_experimental_stage3a.py` | **Passed** (`upgrade head` → `downgrade 422ac6851b21` → `upgrade head` on a temporary SQLite DB) |
| GitHub Actions CI | [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Configured for backend `pytest` (with ephemeral CI secrets), `npm ci`, `npm test`, and `npm run build` |

*Not verified in this environment:* PostgreSQL runtime migration/execution (no local PostgreSQL service is active on ports `5432`/`5433`; SQLite fallback was used for verification).

---

## Screenshots

No committed application screenshot assets are currently stored under `documentation/` or `frontend/public/`. Expected placeholders for future repository captures:

- `documentation/screenshots/landing-page.png` — *Placeholder: Landing page overview*
- `documentation/screenshots/analyze-form.png` — *Placeholder: Multi-section food analysis input form*
- `documentation/screenshots/results-dashboard.png` — *Placeholder: Top-5 recommendations, charts, MAP & shelf-life results*
- `documentation/screenshots/why-not-and-what-if.png` — *Placeholder: Why Not This Material & One-Input What-If panels*
- `documentation/screenshots/admin-experimental-pipeline.png` — *Placeholder: Admin Experimental Data (Stages 3A–3C)*

---

## Scientific Scope & Technical Limitations

1. **Synthetic demonstration ML model:** The active recommendation classifier and shelf-life regressor are trained exclusively on `SYNTHETIC_DEMO_DATA` (1,200 heuristic-generated rows, 15 material classes; last trained `2026-12-26T10:23:13Z`). They do not represent real-world laboratory accuracy.
2. **Zero live experimental records:** The local database currently contains `0` experimental import batches, `0` experimental records, and `0` trained experimental artifacts (`backend/app/ml/experimental_artifacts/` does not exist). All 9 properties report `not_trainable` until adequate genuine independent experimental data is imported, reviewed, and approved.
3. **Literature, estimated, and unavailable material properties:** Seeded `OTR`, `WVTR`, and mechanical properties are sourced typical ranges, literature estimates, or marked unavailable — none are lot-specific supplier certificates or newly measured laboratory results.
4. **Compatibility scores ≠ probabilities:** Scores (`0–100`) are weighted engineering alignment indices, not calibrated probabilities of food safety, spoilage, or packaging failure.
5. **Shelf-life estimates ≠ safety certifications:** Q10 scaling is a narrow-range rule-of-thumb approximation blended with a synthetic demo ML signal. It does not model pathogen growth kinetics or replace real-time/accelerated shelf-life and microbiological challenge studies.
6. **Sustainability screening ≠ formal LCA:** The 5-criterion sustainability index is a screening heuristic, not an ISO 14040/14044 Life Cycle Assessment.
7. **Illustrative costs:** Default packaging costs are illustrative USD assumptions unless replaced with verified supplier quotes by an administrator.
8. **MAP assumptions:** Fick's-law steady-state calculations rely on supplied or defaulted product mass, surface area, headspace volume, and respiration rates; gas mixtures must be validated experimentally per cultivar, grade, and storage temperature.
9. **No Stage 3D governance:** Experimental model promotion, rollback, shadow routing, and activation into live recommendations are not implemented.

---

## Future Enhancements

- Ingest real, multi-laboratory experimental barrier and mechanical datasets with canonical laboratory identifiers.
- Implement **Stage 3D** governance (model registry, shadow comparison, human-approved activation, rollback, and monitoring).
- Verify migrations and performance directly against a managed PostgreSQL instance.
- Add UI editing forms for Stage 3A auditable record corrections (`PUT /api/admin/experimental-data/records/{id}/correct`).
- Add committed UI screenshots under `documentation/screenshots/` and choose an explicit open-source `LICENSE` file.
- Expand supplier-verified cost and regional recycling infrastructure data.

---

## License & Acknowledgements

No `LICENSE` file is currently present in the repository root; add one before external open-source distribution to clarify reuse terms.

Packaging science principles referenced in seeded documentation and validation logic draw on standard food-packaging engineering textbooks and published ASTM/ISO testing frameworks (recorded individually in the `scientific_references` table and admin panel).
