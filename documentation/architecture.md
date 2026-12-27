# System Architecture — Packo

Packo uses a clean **modular monolithic architecture** separating the React/TypeScript SPA from the FastAPI backend, SQLAlchemy relational persistence layer, scikit-learn ML pipeline, and ReportLab PDF engine.

```text
React + TypeScript + Vite Frontend (port 5173)
        │  REST / JSON + JWT Bearer Token (Axios)
        ▼
FastAPI Backend (port 8000)
 ├── API Routers (/api/auth, /foods, /materials, /recommendations,
 │                /shelf-life, /sustainability, /cost, /reports,
 │                /dashboard, /admin)
 ├── Hybrid Recommendation Engine (3 Layers)
 │    ├── Layer A: Modular Food-Science Rule Engine (DB-configurable)
 │    ├── Layer B: Scikit-learn RandomForest Pipeline (synthetic demo)
 │    └── Layer C: Sustainability + Cost + Preference Ranking
 ├── Dedicated MAP Analyzer (Respiration / EMAP / Anaerobic Risk)
 ├── Shelf-Life Service (Q10 Kinetic + Synthetic RF Regressor)
 ├── ReportLab PDF Generator
 └── SQLAlchemy 2.0 ORM + Alembic Migrations
        │
        ▼
PostgreSQL (primary target) / SQLite (zero-config local fallback)
```

## Security Controls
- Startup fails fast unless private `SECRET_KEY` (32+ chars) and `DEFAULT_ADMIN_PASSWORD` (12+ chars) are configured (public defaults and placeholders rejected).
- Demo account seeding and login-page demo hints are gated strictly to development mode.
- Sliding-window rate limiting on `/api/auth/login` (`10 / 60s`) and `/api/auth/register` (`5 / 60s`).
- Passwords hashed with **Argon2** (`argon2-cffi`).
- Stateless **JWT** tokens (`PyJWT`) with role claims (`user` / `admin`).
- Strict ownership checks on `recommendation_sessions`, `saved_products`, and PDF downloads.
- Administrator endpoints protected via `require_admin` dependency.
- Parameterized ORM queries prevent SQL injection.
- CORS restricted via `CORS_ORIGINS` environment variable.

## Safety Gate, Accuracy & CI
- `app/rules/food_safety_gate.py` enforces ambient low-acid (`pH ≥ 4.6`), high/unknown-`aw` blocking and conditional process-declaration disclosures before ranking or shelf-life estimation.
- `app/services/food_matcher.py` performs exact, singular/plural, and curated alias matching (no substring false positives).
- `app/recommendation/hybrid_engine.py` drops ML weight for untrained materials, re-normalizes remaining weights, and applies active DB rule weights.
- `.github/workflows/ci.yml` executes `pytest`, `npm test`, and `npm run build` on `main` pushes and PRs with ephemeral secrets.
