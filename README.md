# Packo – Intelligent Food Packaging Recommendation System

> **Smart Packaging. Smarter Freshness.**

![Python](https://img.shields.io/badge/Python-3.11%2B%20(tested%203.14)-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-6-646CFF?logo=vite&logoColor=white)
![Tailwind CSS](https://img.shields.io/badge/Tailwind%20CSS-v4-06B6D4?logo=tailwindcss&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Primary%20%7C%20SQLite%20Fallback-4169E1?logo=postgresql&logoColor=white)
![Scikit-learn](https://img.shields.io/badge/scikit--learn-RandomForest%20(Demo)-F7931E?logo=scikitlearn&logoColor=white)

**Packo** is an industry-oriented, scientifically transparent decision-support platform that recommends suitable food packaging materials, technical specifications, Modified Atmosphere Packaging (MAP) strategies, shelf-life estimates, sustainability evaluations, and cost comparisons based on food commodity characteristics and storage/logistics conditions.

> [!NOTE]
> **Branding note:** Packo was previously developed under the internal name *PackSense AI*. All user-facing titles, PDF reports, logger names, package names, and documentation now use **Packo**. Existing database records, seeded demo email addresses, and `localStorage` keys remain unchanged to preserve existing accounts and active sessions.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Problem Statement and Proposed Solution](#2-problem-statement-and-proposed-solution)
3. [Key Features](#3-key-features)
4. [Three-Layer Hybrid Recommendation Engine](#4-three-layer-hybrid-recommendation-engine)
5. [Food Packaging Materials Knowledge Base](#5-food-packaging-materials-knowledge-base)
6. [MAP Analysis and Shelf-Life Estimation](#6-map-analysis-and-shelf-life-estimation)
7. [Sustainability and Cost Optimization](#7-sustainability-and-cost-optimization)
8. [Technology Stack](#8-technology-stack)
9. [System Architecture](#9-system-architecture)
10. [Database Design](#10-database-design)
11. [Authentication and Security](#11-authentication-and-security)
12. [Project Directory Structure](#12-project-directory-structure)
13. [Installation and Setup Instructions (Windows PowerShell)](#13-installation-and-setup-instructions-windows-powershell)
14. [Environment Variables Configuration](#14-environment-variables-configuration)
15. [Demo Credentials](#15-demo-credentials)
16. [API Documentation](#16-api-documentation)
17. [Testing and Verification](#17-testing-and-verification)
18. [Screenshots](#18-screenshots)
19. [Scientific Scope, Assumptions and Limitations](#19-scientific-scope-assumptions-and-limitations)
20. [Future Enhancements](#20-future-enhancements)
21. [Contributors and License](#21-contributors-and-license)

---

## 1. Project Overview

Packo helps food processing industries, farmers, food startups, packaging engineers, researchers, and small-scale food businesses evaluate packaging options through a structured, explainable workflow rather than guesswork or generic chatbot answers.

It models the relationship between:
- Physical, chemical, and biological food properties (moisture, oil/fat, pH, water activity `aw`, microbial risk, respiration rate, and oxygen/light/moisture/oxidation sensitivities)
- Packaging material barrier, mechanical, thermal, sealability, and food-contact properties
- Storage temperature, relative humidity, cold-chain type (`ambient`, `chilled`, `frozen`), and transportation handling intensity
- Desired shelf life, sustainability priorities, recyclability/biodegradability preferences, and unit cost targets

---

## 2. Problem Statement and Proposed Solution

**Problem:** Selecting inappropriate food packaging leads to accelerated spoilage, moisture loss or sogginess, lipid rancidity, anaerobic fermentation in fresh produce, freezer burn, unnecessary over-packaging waste, and elevated unit cost. Small processors and researchers often lack quick access to structured, condition-referenced barrier data paired with transparent food-science reasoning.

**Proposed Solution:** Packo combines a relational knowledge base of **20 packaging materials** and **26 reference food commodities** (across **10 food categories**) with a **three-layer hybrid recommendation engine**, Fick's-law MAP gas-balance estimates, Q10 shelf-life approximation, sustainability screening, illustrative cost comparisons, interactive charts, and downloadable ReportLab PDF engineering reports.

---

## 3. Key Features

- **Three-Layer Hybrid Recommendation Engine:** Modular food-science rule engine + scikit-learn `RandomForest` demo pipeline + preference-weighted ranking returning the top 5 packaging options with clear explanations.
- **20-Material Knowledge Base:** Searchable and filterable catalog with OTR, WVTR, tensile strength, thickness/gauge ranges, sealability, optical/thermal/chemical profiles, food-contact notes, units, ASTM test conditions, provenance tags, and citations.
- **Intelligent 5-Section Food Input Form:** React Hook Form + Zod validated form with contextual units, conditional fresh-produce respiration/MAP geometry fields, quick-load presets for all 26 seeded commodities, and save-for-reuse profiles.
- **Modified Atmosphere Packaging (MAP) Module:** Evaluates passive vs active MAP, Fick's-law OTR/CO₂TR demand, sealed headspace O₂ depletion time, micro-perforation requirements, and anaerobic/food-safety risks.
- **Shelf-Life Estimation:** Q10 kinetic approximation paired with a 20% synthetic demonstration regressor signal, phase-boundary warnings, and explicit assumptions comparing baseline vs recommended vs target shelf life.
- **Sustainability & Cost Optimization:** Transparent 5-factor sustainability screening index (with biodegradable/compostability caveats) and editable illustrative unit/1,000-unit cost comparison.
- **Visual Analytics Dashboard:** 6 live Recharts visualizations driven strictly by backend API responses (compatibility breakdown, shelf-life comparison, cost per 1,000 units, sustainability components, barrier index, and dashboard recommendation frequency).
- **PDF Report Generation:** Downloadable ReportLab engineering report summarizing inputs, top 5 rankings, specification tables, MAP, shelf life, sustainability, cost caveats, ML disclosures, and references.
- **History, Comparison & Saved Products:** User-isolated recommendation history, side-by-side comparison of 2–4 sessions, input reuse, and deletion.
- **Administrator Dashboard:** Live database statistics, system health, registered users, material cost updates, compatibility rule toggles/weights, ML model metadata/retraining, and scientific reference management.

---

## 4. Three-Layer Hybrid Recommendation Engine

Rather than relying on an LLM chatbot, Packo evaluates every material through three transparent layers (`backend/app/recommendation/hybrid_engine.py`):

1. **Layer A — Food-Science Rule Engine** (`backend/app/rules/food_science_rules.py`)
   - Evaluates 10 database-configurable rules (`R01`–`R10`): high-moisture barrier, high-fat oxidation & grease control, oxygen sensitivity, fresh-produce respiration (preventing impermeable sealing of living crops), frozen low-temperature durability, light/UV protection, high-acid/hot-fill compatibility, extended ambient shelf life (>120 days), high microbial risk perishables, and mechanical transport handling intensity.
   - Active database rule weights (`packaging_compatibility_rules.weight`) scale each rule's score delta relative to its default weight (`db_weight / default_weight`), preserving baseline scores identically at defaults while letting administrators adjust scoring live.
   - Includes a dedicated **Food-Safety Gate** (`backend/app/rules/food_safety_gate.py`) blocking ambient low-acid (`pH ≥ 4.6`), high-`aw` (`≥ 0.85` or conservatively unknown `aw`) `fresh`/`ready-to-eat`/`frozen` foods, and requiring a user declaration + process details for `processed` items (always labeled **conditional, not independently verified**). Critical safety warnings are never truncated.
   - Uses **exact / singular-plural / explicit alias food matching** (`backend/app/services/food_matcher.py`) — never unsafe substring containment.
2. **Layer B — Scikit-learn ML Pipeline** (`backend/app/ml/model_manager.py`)
   - Trains a `RandomForestClassifier` (material suitability signal) and a `RandomForestRegressor` (auxiliary shelf-life signal) using `OneHotEncoder` + `StandardScaler` on **1,200 rows** of clearly labeled **`SYNTHETIC_DEMO_DATA`** (`backend/app/ml/dataset_generator.py`).
   - Covers 15 canonical materials. For untrained materials, ML weight drops to **`0.0`** (no fabricated fallback score) and the remaining weights re-normalize to `1.0`.
   - Outputs relative normalized signals (NOT calibrated probabilities) and is architected for drop-in replacement with real experimental datasets.
3. **Layer C — Preference-Weighted Hybrid Ranking**
   - Restricts `sustainability_preference` strictly to `balanced`, `high`, or `performance_first` (HTTP `422` otherwise).
   - Combines Layer A, Layer B, sustainability score, and cost score into a **Compatibility Score (0–100)**:
     - **Balanced (default):** `0.62` Rules · `0.13` ML Demo Signal · `0.13` Sustainability · `0.12` Cost
     - **High Sustainability:** `0.56` Rules · `0.12` ML Demo Signal · `0.22` Sustainability · `0.10` Cost
     - **Performance First:** `0.68` Rules · `0.14` ML Demo Signal · `0.06` Sustainability · `0.12` Cost
   - **Important:** Compatibility scores are weighted engineering alignment indices, **not** scientifically validated probabilities.

---

## 5. Food Packaging Materials Knowledge Base

Packo maintains **20 structured packaging materials** and **58 audited property records** (`37` published literature typical ranges `sourced_typical`, `17` estimated ranges `estimated_range`, `4` unavailable/porous entries `unavailable`):

| Code | Material | Category | Key Engineering Note | Data Status |
|---|---|---|---|---|
| `LDPE` | Low-Density Polyethylene | Polyolefin | Flexible, low-cost, cold-tolerant, poor O₂ barrier | `sourced_typical` |
| `HDPE` | High-Density Polyethylene | Polyolefin | Strong moisture barrier, widely recyclable (#2), fluid milk jugs | `sourced_typical` |
| `PET` | Polyethylene Terephthalate | Polyester | High clarity, strength, CO₂ retention (#1), beverage bottles/trays | `sourced_typical` |
| `PP` | Polypropylene | Polyolefin | Heat-resistant (#5), good moisture/grease barrier, brittle sub-zero | `sourced_typical` |
| `BOPP` | Biaxially Oriented PP | Polyolefin | Very low WVTR, crisp dry biscuit/cracker & snack wrap | `sourced_typical` |
| `PVC` | Polyvinyl Chloride | Vinyl | Plasticizer migration & recycling concerns (#3); penalized for fats | `sourced_typical` |
| `ALU_FOIL` | Aluminum Foil | Barrier Foil | Near-zero OTR/WVTR when pinhole-free (>20–25 µm) or laminated | `sourced_typical` |
| `MET_FILM` | Metallized Films (Met-PET/BOPP) | Barrier Foil | Strong light/O₂/moisture barrier for snacks & roasted nuts | `sourced_typical` |
| `PAPER` | Paper-Based (Kraft / Coated) | Cellulosic / Bio-based | Renewable, porous when uncoated (`PAPER_POROUS_38C_90RH`) | `sourced_typical` |
| `CORRUGATED` | Corrugated Cardboard | Cellulosic / Bio-based | Rigid secondary transit/cushioning carton; not primary gas barrier | `sourced_typical` |
| `GLASS` | Glass (Clear / Amber / Green) | Rigid | Chemically inert, infinitely recyclable, heavy/fragile | `sourced_typical` |
| `METAL_CAN` | Metal Cans (Tinplate / Al) | Rigid | Hermetic double-seam, retortable, total barrier | `sourced_typical` |
| `PLA` | Polylactic Acid | Cellulosic / Bio-based | Renewable, **industrial composting only**; softens >55°C | `sourced_typical` |
| `CELLULOSE` | Cellulose-Based Films | Cellulosic / Bio-based | Strong dry O₂ barrier; weakens sharply at high humidity | `sourced_typical` |
| `CHITOSAN` | Chitosan-Based Films | Cellulosic / Bio-based | Emerging R&D antimicrobial bio-film; high WVTR & allergen check | `estimated_range` |
| `STARCH_BIO` | Starch-Based Biodegradable | Cellulosic / Bio-based | TPS/PBAT blend; high WVTR, composting certification required | `estimated_range` |
| `MULTILAYER` | Multilayer High-Barrier Laminates | Multilayer | `PET/EVOH/PE` or `PA/EVOH/PE` finished laminate conditions | `sourced_typical` |
| `MICRO_PERF` | Micro-Perforated Films | Specialty Film | Laser/needle pores for high-respiring fresh produce EMAP | `estimated_range` |
| `BREATHABLE` | Breathable Films (High-OTR) | Specialty Film | Non-perforated EVA/metallocene PE for passive produce EMAP | `estimated_range` |
| `VACUUM_STRUCT` | Vacuum Packaging Structures | Multilayer | `PA/PE` or `PA/EVOH/PE` puncture-resistant vacuum pouches | `sourced_typical` |

Each quantitative property stores units, minimum/maximum/typical ranges, test conditions (`ASTM D3985` dry OTR, `ASTM F1249` WVTR, `ASTM D882` tensile, dedicated finished-laminate conditions `LAMINATE_OTR_23C_0RH` / `LAMINATE_WVTR_38C_90RH`, porous fiber-sheet `PAPER_POROUS_38C_90RH`, and `OTR_4C_HIGH_RH_MAP`), and traceable references (`Robertson 2012`, `Marsh & Bugusu 2007`, `Yam 2009`, `Kader 2002`, `Siracusa et al. 2008`).

---

## 6. MAP Analysis and Shelf-Life Estimation

### Modified Atmosphere Packaging (`backend/app/rules/map_analyzer.py`)
- Evaluates respiration rate (`R_O2`, `R_CO2` in mL/(kg·h)), Respiratory Quotient (RQ), product mass, headspace volume, effective film surface area, and storage temperature.
- Estimates required steady-state film permeability using **Fick's Law** mass balance with commodity-specific published midpoint gas gradients (`ΔP_O2`, `ΔP_CO2`) when available, or clearly labeled illustrative fallback gradients (`ΔO2 = 0.16 atm`, `ΔCO2 = 0.05 atm`):
  $$\text{OTR} = \frac{R_{\text{O}_2} \cdot m \cdot 24}{A \cdot \Delta P_{\text{O}_2}}, \qquad \text{CO}_2\text{TR} = \frac{R_{\text{CO}_2} \cdot m \cdot 24}{A \cdot \Delta P_{\text{CO}_2}}$$
- Computes worst-case sealed (zero-permeation) **headspace O₂ depletion time** from ~20.9% down to ~3.0% using `headspace_volume_l`.
- Flags missing/defaulted inputs, elevated temperature/RQ warnings, anaerobic fermentation risks, and *C. botulinum* cold-chain cautions for reduced-O₂ meat/seafood.
- Outputs `"Headspace Minimized / Inert Rigid Closure"` rather than flexible film MAP for fluid dairy and beverages.

### Shelf-Life Estimation (`backend/app/services/shelf_life_service.py`)
- Uses a **Q10 rule-of-thumb temperature scaling approximation** (80% weight) from a reference commodity shelf life (with an assumed `0.65×` minimal-packaging baseline proxy) combined with a packaging barrier-alignment multiplier and a **20% auxiliary signal from the synthetic RF regressor**.
- Exposes `kinetic_estimate_days` alongside `estimated_midpoint_days`, `estimated_min_days`, `estimated_max_days`, and `ml_demo_signal_days`.
- Emits explicit warnings whenever `|ΔT| > 10°C` or when storage temperature crosses the **freezing/thawing phase boundary** (where simple Q10 scaling is physically invalid).
- **Important:** Shelf-life outputs are engineering estimates only — **not** food-safety certifications or regulatory "Use By" determinations.

---

## 7. Sustainability and Cost Optimization

### Sustainability Screening (`backend/app/services/sustainability_service.py`)
Computed transparently on a 0–100 scale:

```text
Overall Score = 0.35 × Recyclability + 0.20 × Biodegradability
              + 0.15 × Renewable Content + 0.15 × Weight Efficiency
              + 0.15 × Reusability
```

- Explicitly notes this is a **screening index — NOT an ISO 14040/14044 Life Cycle Assessment (LCA)**.
- Distinguishes **technical recyclability** from actual municipal post-consumer recovery rates.
- Never assumes biodegradable/bio-based packaging is food-safe, home-compostable, or barrier-equivalent (e.g., flags `PLA` as industrial composting only).

### Cost Optimization (`backend/app/services/cost_service.py`)
- Calculates estimated cost per unit, cost per 1,000 units (USD), performance-to-cost ratio, and budget compliance (`max_packaging_cost_usd`).
- All default costs are stored with `cost_basis = "illustrative_assumption"` and clearly labeled as **illustrative assumptions, not live market prices**, until updated by an administrator with supplier quotes.

---

## 8. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 19, TypeScript 5.7, Vite 6, Tailwind CSS v4, Recharts, React Router v7, Axios, React Hook Form, Zod, Lucide Icons |
| **Backend** | Python 3.11+ (tested on 3.14), FastAPI, Pydantic v2, Uvicorn, SQLAlchemy 2.0, Alembic |
| **AI / Data** | Scikit-learn (`RandomForestClassifier`, `RandomForestRegressor`), Pandas, NumPy, SciPy, Joblib |
| **Database** | PostgreSQL (primary target schema, migrations & `psycopg2-binary`), SQLite (zero-config local fallback) |
| **Security** | Argon2 (`argon2-cffi`) password hashing, JWT (`PyJWT`), RBAC (`user` / `admin`) |
| **Reports** | ReportLab (PDF generation), Pillow |
| **Testing** | Pytest + HTTPX (backend), Vitest + React Testing Library + jsdom (frontend) |

---

## 9. System Architecture

Packo follows a modular monolithic architecture:

```text
React 19 + TypeScript + Vite Frontend (http://127.0.0.1:5173)
        │  REST / JSON + JWT Bearer Token (Axios)
        ▼
FastAPI Backend (http://127.0.0.1:8000)
 ├── API Routers (/api/auth, /foods, /materials, /recommendations,
 │                /shelf-life, /sustainability, /cost, /reports,
 │                /dashboard, /admin)
 ├── Three-Layer Hybrid Recommendation Engine
 │    ├── Layer A: Modular Food-Science Rules (DB-configurable)
 │    ├── Layer B: Scikit-learn RandomForest Pipeline (SYNTHETIC_DEMO_DATA)
 │    └── Layer C: Weighted Ranking (Rules + ML + Sustainability + Cost)
 ├── MAP Analyzer (Fick's Law + Headspace Depletion Time)
 ├── Shelf-Life Estimator (Q10 Approximation + Synthetic RF Signal)
 ├── Sustainability Screening & Cost Comparison Services
 ├── ReportLab PDF Generator
 └── SQLAlchemy 2.0 ORM + Alembic Migrations
        │
        ▼
PostgreSQL (primary target) / SQLite (local fallback)
```

For deeper details, see [documentation/architecture.md](documentation/architecture.md).

---

## 10. Database Design

Packo uses **19 normalized relational tables** managed with SQLAlchemy 2.0 and Alembic migrations (`backend/migrations/versions/422ac6851b21_initial_schema_19_tables.py`):

- **Identity & Access:** `roles`, `users`
- **Food Knowledge Base:** `food_categories` (10), `food_commodities` (26), `food_properties`, `saved_products`
- **Packaging Knowledge Base:** `packaging_materials` (20), `packaging_structures`, `material_properties` (58), `material_test_conditions` (9 defined in `seed_data.py`), `scientific_references` (8), `packaging_costs`
- **Rules & Outputs:** `packaging_compatibility_rules` (10), `recommendation_sessions`, `recommendation_results`, `recommendation_specifications`, `shelf_life_predictions`, `sustainability_assessments`, `generated_reports`

Foreign key constraints, unique constraints, indexes, and range check constraints (`moisture`, `fat`, `pH`, `aw`) are enforced consistently across PostgreSQL and SQLite (`PRAGMA foreign_keys=ON`). See [documentation/database-design.md](documentation/database-design.md).

---

## 11. Authentication and Security

- **Required private secrets:** Backend refuses to start unless `SECRET_KEY` (32+ chars) and `DEFAULT_ADMIN_PASSWORD` (12+ chars) are supplied via environment / private `backend/.env` and do not match known public defaults or placeholders.
- **Dev-only demo accounts & UI hints:** Seeded demo researcher account is created only in development (`ENVIRONMENT=development`/`dev`/`local`) when configured, and the login page renders demo hints only in `import.meta.env.DEV` (stripped from production builds).
- **Rate limiting:** Sliding-window in-memory rate limits protect `POST /api/auth/login` (`10 / 60s`) and `POST /api/auth/register` (`5 / 60s`), returning HTTP `429` with `Retry-After` using direct socket peer IP.
- **Password hashing:** Argon2 via `argon2-cffi` (never stores plaintext passwords).
- **Authentication:** Stateless JWT tokens (`PyJWT`) passed via `Authorization: Bearer <token>`.
- **Role-Based Access Control (RBAC):** General `user` accounts receive `403 Forbidden` on `/api/admin/*` endpoints; unauthenticated requests to protected routes receive `401 Unauthorized`.
- **User data isolation:** Users can only view, compare, download PDFs for, or delete their own recommendation sessions and saved products.
- **Database & API safety:** Parameterized SQLAlchemy ORM queries, Pydantic v2 input validation, centralized exception handling, and environment-configured `CORS_ORIGINS`.

---

## 12. Project Directory Structure

```text
Packo/
├── backend/
│   ├── app/
│   │   ├── api/            # FastAPI routers (auth, foods, materials, recommendations, etc.)
│   │   ├── core/           # config, security (Argon2 + JWT), logging, exception handlers
│   │   ├── database/       # SQLAlchemy Base, session, init_db
│   │   ├── ml/             # dataset_generator.py, model_manager.py
│   │   ├── models/         # ORM models (19 normalized tables)
│   │   ├── recommendation/ # hybrid_engine.py
│   │   ├── reports/        # pdf_generator.py (ReportLab)
│   │   ├── rules/          # food_science_rules.py, map_analyzer.py
│   │   ├── schemas/        # Pydantic v2 schemas
│   │   ├── services/       # sustainability, cost, shelf-life services
│   │   └── main.py         # FastAPI entry point
│   ├── migrations/         # Alembic env, template, and initial migration
│   ├── seed/               # seed_data.py, run_seed.py, sync_scientific_audit.py
│   ├── tests/              # Pytest suite (auth, catalog, recommendations, reports, admin)
│   ├── alembic.ini
│   ├── pytest.ini
│   └── requirements.txt
├── documentation/
│   ├── api-documentation.md
│   ├── architecture.md
│   ├── database-design.md
│   └── user-guide.md
├── frontend/
│   ├── src/
│   │   ├── charts/         # RecommendationCharts.tsx (Recharts)
│   │   ├── components/     # BrandLogo, LoadingSpinner, ProtectedRoute
│   │   ├── context/        # AuthContext.tsx
│   │   ├── layouts/        # PublicLayout.tsx, AppLayout.tsx
│   │   ├── pages/          # Landing, Login, Register, Dashboard, Analyze, Results,
│   │   │                   # Materials, MaterialDetail, History, Compare, Profile, Admin
│   │   ├── services/       # api.ts (Axios client + JWT interceptor)
│   │   ├── types/          # TypeScript interfaces
│   │   ├── utils/          # Formatting helpers
│   │   └── __tests__/      # app.test.tsx (Vitest + RTL)
│   ├── index.html
│   ├── package.json
│   ├── tsconfig*.json
│   ├── vite.config.ts
│   └── vitest.config.ts
├── .env.example
├── .gitignore
└── README.md
```

---

## 13. Installation and Setup Instructions (Windows PowerShell)

### Prerequisites
- Python **3.11+** (tested on Python 3.14)
- Node.js **18+** (tested on Node 22) and `npm`
- Optional: PostgreSQL 16/18 (SQLite fallback works out of the box)

### 1. Clone the Repository
```powershell
git clone https://github.com/varshininalluri/Packo.git
cd Packo
```

### 2. Configure Environment File
```powershell
Copy-Item .env.example backend\.env
```
Edit `backend\.env` to set a strong `SECRET_KEY` and choose PostgreSQL or SQLite (see [Environment Variables Configuration](#14-environment-variables-configuration)).

### 3. Backend Setup, Migration, Seed & Start
```powershell
cd backend
python -m pip install -r requirements.txt
alembic upgrade head
python -m seed.run_seed
uvicorn app.main:app --reload --port 8000
```
If updating an existing seeded database after pulling scientific audit fixes, run:
```powershell
python -m seed.sync_scientific_audit
```

### 4. Frontend Setup & Start (New PowerShell Terminal)
```powershell
cd frontend
npm install
npm run dev
```

### 5. Local URLs
- **Frontend Web App:** `http://127.0.0.1:5173` (or `http://localhost:5173`)
- **Backend API:** `http://127.0.0.1:8000`
- **Swagger / OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Health Check:** `http://127.0.0.1:8000/api/health`

*(Optional PostgreSQL database creation command if using PostgreSQL 18 locally:)*
```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "CREATE DATABASE food_packaging_ai;"
```

---

## 14. Environment Variables Configuration

Copy [`.env.example`](.env.example) to `backend/.env`. Do **not** commit `.env` files.

| Variable | Purpose | Example / Default |
|---|---|---|
| `APP_NAME` | FastAPI application title | `"Packo — Intelligent Food Packaging Recommendation System"` (configurable) |
| `ENVIRONMENT` | Runtime mode | `development` |
| `DEBUG` | Enable debug mode | `true` |
| `DATABASE_URL` | SQLAlchemy DB URL | `postgresql+psycopg2://postgres:<PASSWORD>@localhost:5432/food_packaging_ai` or `sqlite:///./food_packaging_ai.db` |
| `SECRET_KEY` | JWT signing secret | *Change to a random 32+ char secret before deploying* |
| `JWT_ALGORITHM` | JWT algorithm | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token expiry duration | `1440` |
| `CORS_ORIGINS` | Allowed frontend origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `DEFAULT_ADMIN_EMAIL` | Seeded admin email | Configured in `backend/.env` |
| `DEFAULT_ADMIN_PASSWORD` | Seeded admin password | Override before deployment |
| `DEFAULT_DEMO_USER_EMAIL` | Seeded demo user email | Configured in `backend/.env` |
| `DEFAULT_DEMO_USER_PASSWORD` | Seeded demo user password | Override before deployment |
| `REPORTS_DIR` | Generated PDF folder | `./generated_reports` |
| `ML_MODELS_DIR` | Cached scikit-learn artifacts | `./ml_artifacts` |
| `VITE_API_BASE_URL` | Frontend API base URL | `http://localhost:8000` (optional; Vite also proxies `/api`) |

---

## 15. Demo Credentials

The seed script initializes two local development accounts (kept unchanged in code/database):

| Role | Email | Password |
|---|---|---|
| **General User** | `researcher@packsense.ai` | `User@PackSense2026!` |
| **Administrator** | `admin@packsense.ai` | `Admin@PackSense2026!` |

> [!WARNING]
> Replace default passwords and `SECRET_KEY` via environment variables before any shared or production deployment.

---

## 16. API Documentation

Interactive OpenAPI / Swagger documentation is available at `http://127.0.0.1:8000/docs`. Full endpoint reference is maintained in [documentation/api-documentation.md](documentation/api-documentation.md).

Core route groups:
- **Authentication:** `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `PUT /api/auth/me`
- **Food Commodities & Saved Products:** `GET /api/foods/categories`, `GET /api/foods`, `GET /api/foods/{id}`, `GET/POST/DELETE /api/foods/saved`
- **Packaging Materials & References:** `GET /api/materials`, `GET /api/materials/{id}`, `GET /api/materials/references`
- **Recommendations & Reports:** `POST /api/recommendations/analyze`, `GET /api/recommendations`, `GET /api/recommendations/{id}`, `DELETE /api/recommendations/{id}`, `POST /api/recommendations/compare`, `GET /api/reports/{session_id}/download`
- **Standalone Analysis:** `POST /api/shelf-life/predict`, `POST /api/sustainability/analyze`, `POST /api/cost/compare`
- **Dashboard & Admin:** `GET /api/dashboard/summary`, `/api/admin/statistics`, `/api/admin/materials`, `/api/admin/rules`, `/api/admin/ml-info`, `/api/admin/ml-retrain`, `/api/admin/users`, `/api/admin/health`, `/api/admin/references`

---

## 17. Testing and Verification

GitHub Actions CI (`.github/workflows/ci.yml`) runs backend `pytest`, frontend `npm test`, and `npm run build` automatically on pushes and pull requests to `main` using fresh ephemeral CI secrets (no `.env` file required).

### Backend Tests (Pytest)
```powershell
cd backend
pytest
```
Covers security startup validation, dev-only seeding, login/register rate limiting (`429`), food-safety gate blocking & conditional declarations, non-truncating critical warnings, exact food-name/alias matching, untrained ML weight re-balancing, DB rule-weight scoring, strict `sustainability_preference` validation, catalog metadata, PDF generation (`%PDF`), RBAC, and user isolation (**`56 passed, 1 warning`** Starlette `httpx2` deprecation).

### Frontend Tests (Vitest) & Production Build
```powershell
cd frontend
npm test
npm run build
```
Covers LandingPage, dev vs non-dev LoginPage demo credential visibility, ResultsPage safety-block banner rendering, formatting utilities (**`5 passed`**), and TypeScript/Vite code-split production build (`React.lazy` + `Suspense` on feature routes and Recharts).

Additional guides: [documentation/user-guide.md](documentation/user-guide.md)

---

## 18. Screenshots

> *Placeholders below are ready for you to capture and add repository-hosted images (e.g., under `documentation/screenshots/`).*

| Page | Preview |
|---|---|
| **Landing Page** | `![Packo Landing Page](documentation/screenshots/landing.png)` *(placeholder)* |
| **Food Packaging Analyzer** | `![Packo Food Analysis Form](documentation/screenshots/analyze.png)` *(placeholder)* |
| **Recommendation Results & Charts** | `![Packo Recommendation Results](documentation/screenshots/results.png)` *(placeholder)* |
| **Materials Knowledge Base** | `![Packo Materials Catalog](documentation/screenshots/materials.png)` *(placeholder)* |
| **Administrator Dashboard** | `![Packo Admin Dashboard](documentation/screenshots/admin.png)` *(placeholder)* |

---

## 19. Scientific Scope, Assumptions and Limitations

| Data / Output Element | Status | Important Caveat |
|---|---|---|
| **Material OTR / WVTR / Tensile (37 records)** | `sourced_typical` | Published handbook/textbook typical ranges (not lot-certified supplier TDS values). |
| **Composite / Bio-film Properties (17 records)** | `estimated_range` | Broad formulation-dependent estimates requiring lab verification per grade. |
| **Porous Paper / Corrugated / LDPE Puncture (4 records)** | `unavailable` | Grade-dependent or porous; no single flat-film value asserted. |
| **ML Pipeline (`RandomForest`)** | `SYNTHETIC_DEMO_DATA` | Trained on 1,200 synthetic heuristic rows; internal CV metrics do **not** reflect real-world accuracy. |
| **Packaging Costs** | `illustrative_assumption` | Relative USD assumptions only until updated by an admin with supplier quotes. |
| **Compatibility Scores (0–100)** | Engineering index | Weighted alignment score, **not** a calibrated probability. |
| **Shelf-Life & MAP Outputs** | Estimates only | Q10 rule-of-thumb & Fick's-law steady-state approximations; **not** food-safety certifications or regulatory "Use By" guarantees. |
| **Sustainability Score** | Screening index | **Not** an ISO 14040/14044 LCA; technical recyclability ≠ local recovery rate. |
| **Database Mode in Local Dev** | SQLite fallback | Schema & Alembic migrations are PostgreSQL-ready; local verification ran on SQLite because no PostgreSQL service was active. |

**Key References:** Robertson (2012, CRC Press), Marsh & Bugusu (2007, *J. Food Sci.* 72(3)), Yam (Ed., 2009, Wiley), Kader (2002, UC ANR Pub. 3311), Siracusa et al. (2008, *Trends Food Sci. Technol.* 19(12)), ASTM D3985-17, ASTM F1249-20, ASTM D882-18.

---

## 20. Future Enhancements

- Replace `SYNTHETIC_DEMO_DATA` with peer-reviewed or industry experimental packaging-trial datasets.
- Add lot-specific supplier Technical Data Sheet (TDS) and CSV import workflows (including high-RH OTR measurements and CO₂TR).
- Incorporate Arrhenius activation-energy parameters ($E_a$, $E_p$) and water sorption isotherms for calibrated shelf-life prediction.
- Integrate regional supplier pricing APIs and ISO 14040/14044 cradle-to-grave carbon-footprint factors (`kg CO₂e/unit`).
- Add frontend route-level code-splitting to reduce the single production bundle size (~960 kB minified).
- Add a formal open-source license file and CI/CD test workflows.

---

## 21. Contributors and License

- **Repository Maintainer:** NALLURI VARSHINI (`https://github.com/varshininalluri/Packo`)
- **License:** No `LICENSE` file is currently present in the repository. Add a license file (e.g., MIT or Apache-2.0) to specify reuse terms.
