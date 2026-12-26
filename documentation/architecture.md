# System Architecture — PackSense AI

PackSense AI uses a clean **modular monolithic architecture** separating the React/TypeScript SPA from the FastAPI backend, SQLAlchemy relational persistence layer, scikit-learn ML pipeline, and ReportLab PDF engine.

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
- Passwords hashed with **Argon2** (`argon2-cffi`).
- Stateless **JWT** tokens (`PyJWT`) with role claims (`user` / `admin`).
- Strict ownership checks on `recommendation_sessions`, `saved_products`, and PDF downloads.
- Administrator endpoints protected via `require_admin` dependency.
- Parameterized ORM queries prevent SQL injection.
- CORS restricted via `CORS_ORIGINS` environment variable.
