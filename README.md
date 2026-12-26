# PackSense AI — Intelligent Food Packaging Recommendation System

An industry-oriented, scientifically transparent decision-support platform that recommends suitable food packaging materials, technical specifications, Modified Atmosphere Packaging (MAP) strategies, shelf-life estimates, sustainability evaluations, and cost comparisons based on food commodity characteristics and storage/logistics conditions.

---

## Key Features

- **Hybrid 3-Layer Recommendation Engine**
  - **Layer A (Food-Science Rule Engine):** Modular, configurable database-backed rules covering high moisture, lipid oxidation, oxygen/light sensitivity, fresh produce respiration, frozen storage, acidity/hot-fill, extended ambient shelf life, microbial risk, and mechanical transport handling.
  - **Layer B (Scikit-learn ML Pipeline):** `RandomForestClassifier` (material suitability signal) & `RandomForestRegressor` (shelf-life signal) trained on a clearly labeled **SYNTHETIC_DEMO_DATA** dataset — architected for drop-in replacement with real experimental datasets.
  - **Layer C (Weighted Hybrid Ranking):** Combines rule fit, ML demo signal, sustainability score, and cost efficiency according to user priorities. Scores are explicitly labeled **Compatibility Scores (0–100)**, not probabilities.
- **20-Material Structured Knowledge Base** (`LDPE`, `HDPE`, `PET`, `PP`, `BOPP`, `PVC`, `ALU_FOIL`, `MET_FILM`, `PAPER`, `CORRUGATED`, `GLASS`, `METAL_CAN`, `PLA`, `CELLULOSE`, `CHITOSAN`, `STARCH_BIO`, `MULTILAYER`, `MICRO_PERF`, `BREATHABLE`, `VACUUM_STRUCT`) with units, test conditions (`ASTM D3985`, `ASTM F1249`, `ASTM D882`), ranges, data-status tags (`sourced_typical`, `estimated_range`, `unavailable`), and literature references.
- **Modified Atmosphere Packaging (MAP) Analyzer:** Evaluates respiration rate, RQ, passive vs active MAP, film OTR demand, micro-perforation requirements, anaerobic fermentation risks, and missing-input validation flags.
- **Shelf-Life Estimation:** Hybrid Q10 kinetic model + synthetic RF regressor signal comparing baseline vs recommended packaging vs desired target shelf life, with assumptions and microbial safety disclaimers.
- **Sustainability & Cost Optimization:** Transparent 5-factor sustainability scoring (with explicit biodegradable/compostability caveats) and illustrative cost-per-unit / cost-per-1,000 comparisons editable by administrators.
- **Interactive Analytics & PDF Reports:** Recharts visualizations fed strictly by live backend data, plus downloadable ReportLab PDF engineering reports.
- **Authentication, History, Comparison & Admin Panel:** Argon2 password hashing, JWT auth, user-isolated history/compare/saved-product reuse, and role-based administrator dashboard.

---

## Technology Stack

- **Frontend:** React 19, TypeScript, Vite 6, Tailwind CSS v4, Recharts, React Router v7, Axios, React Hook Form + Zod, Lucide Icons, Vitest + React Testing Library.
- **Backend:** Python 3.11+ (tested on 3.14), FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, Scikit-learn, Pandas, NumPy, Joblib, ReportLab, PyJWT, Argon2-cffi, Pytest.
- **Database:** PostgreSQL (primary target schema & Alembic migrations) with SQLite zero-config fallback for local development when PostgreSQL is not running.

---

## Quick Start (Windows PowerShell)

### 1. Environment Configuration
Copy `.env.example` to `backend/.env` and update `SECRET_KEY` and `DATABASE_URL`:
```powershell
Copy-Item .env.example backend\.env
```

For **PostgreSQL** (recommended):
```powershell
# Ensure PostgreSQL service is running, create database:
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "CREATE DATABASE food_packaging_ai;"
# Set in backend\.env:
# DATABASE_URL=postgresql+psycopg2://postgres:<YOUR_PASSWORD>@localhost:5432/food_packaging_ai
```
For **zero-config local SQLite** (default if no `.env` is configured):
```text
DATABASE_URL=sqlite:///./food_packaging_ai.db
```

### 2. Backend Setup, Migrations, Seed & Run
```powershell
cd backend
python -m pip install -r requirements.txt
alembic upgrade head
python -m seed.run_seed
uvicorn app.main:app --reload --port 8000
```
- API Docs (Swagger / OpenAPI): `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/api/health`

### 3. Frontend Setup & Run
Open a second PowerShell terminal:
```powershell
cd frontend
npm install
npm run dev
```
- Web Application: `http://localhost:5173`

### 4. Default Demo Credentials
- **General User:** `researcher@packsense.ai` / `User@PackSense2026!`
- **Administrator:** `admin@packsense.ai` / `Admin@PackSense2026!`

---

## Testing & Verification

### Backend Tests (Pytest)
```powershell
cd backend
pytest
```

### Frontend Tests (Vitest) & Production Build
```powershell
cd frontend
npm run test
npm run build
```

---

## Documentation
- [Architecture Overview](documentation/architecture.md)
- [Database Design (19 Tables)](documentation/database-design.md)
- [API Documentation](documentation/api-documentation.md)
- [User Guide](documentation/user-guide.md)

---

## Scientific Scope & Limitations
1. **ML Dataset:** Current scikit-learn models are trained on a clearly labeled **synthetic demonstration dataset** (`SYNTHETIC_DEMO_DATA`). Internal CV metrics do NOT represent real-world laboratory accuracy.
2. **Material Properties:** Seeded OTR/WVTR/tensile ranges are sourced typical literature values (Robertson 2012, Marsh & Bugusu 2007, Kader 2002, Siracusa et al. 2008) — always verify actual supplier technical data sheets and test conditions.
3. **Cost Assumptions:** Default cost values are illustrative assumptions in USD until an administrator replaces them with actual supplier quotes.
4. **Safety & Shelf Life:** Outputs are decision-support estimates only and never substitute for challenge testing, migration compliance testing, or regulatory food-safety approval.
