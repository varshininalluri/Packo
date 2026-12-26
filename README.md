
# Packo — Intelligent Food Packaging Recommendation System

**Smart Packaging. Smarter Freshness.**

Packo is an AI-powered food packaging decision-support platform designed to identify suitable packaging materials based on food characteristics, storage conditions, transportation requirements, and desired shelf-life targets.

By combining food-science rule evaluation, machine learning, material-property analysis, and multi-criteria ranking, Packo generates explainable packaging recommendations with technical specifications, Modified Atmosphere Packaging (MAP) strategies, shelf-life estimates, sustainability assessments, and cost comparisons.

---

## 🧭 Problem & Solution

### The Problem

Selecting appropriate food packaging requires considering multiple interacting factors, including moisture sensitivity, oxygen permeability, lipid oxidation, respiration rates, temperature conditions, transportation handling, and shelf-life requirements.

Traditional packaging selection often relies on manual material comparisons and fragmented technical information, making it difficult to identify suitable materials while balancing food preservation, cost, and sustainability.

### The Solution

Packo provides an integrated decision-support platform that:

- Analyzes food commodity characteristics and storage requirements.
- Evaluates packaging materials using food-science rules and material properties.
- Applies machine learning to generate material suitability and shelf-life signals.
- Compares packaging alternatives using weighted compatibility scores.
- Provides explainable recommendations, sustainability analysis, and cost comparisons.

---

## ⚙️ Core System Capabilities

| Module | Implementation |
|---|---|
| Food-Science Engine | Database-backed rules for moisture, oxidation, respiration, microbial risks, and storage conditions. |
| Material Knowledge Base | 20 structured packaging materials with OTR, WVTR, tensile properties, units, and data-status classifications. |
| ML Pipeline | RandomForestClassifier for material suitability and RandomForestRegressor for shelf-life signals. |
| MAP Analyzer | Respiration analysis, RQ, OTR demand, passive/active MAP, and micro-perforation evaluation. |
| Shelf-Life Estimation | Temperature-dependent Q10 kinetic model combined with ML signals. |
| Hybrid Ranking | Weighted evaluation of rule compatibility, ML signals, sustainability, and cost. |
| Sustainability Analysis | Five-factor sustainability scoring with biodegradability and compostability considerations. |
| Cost Optimization | Cost-per-unit and cost-per-1,000 comparisons. |
| Reporting | Interactive Recharts visualizations and downloadable ReportLab PDF reports. |
| User Management | JWT authentication, Argon2 password hashing, role-based access, and user-specific history. |

---

## 🤖 Hybrid Recommendation Engine

Packo implements a three-layer recommendation architecture.

### Layer A — Food-Science Rule Engine

A modular, database-backed rule system evaluates:

- High moisture and water-vapor sensitivity.
- Lipid oxidation and oxygen sensitivity.
- Light-sensitive food commodities.
- Fresh produce respiration.
- Frozen storage requirements.
- Acidity and hot-fill conditions.
- Extended ambient shelf-life requirements.
- Microbial risks and transportation handling.

### Layer B — Machine Learning Pipeline

Uses Scikit-learn models:

- `RandomForestClassifier` – Material suitability signal.
- `RandomForestRegressor` – Shelf-life prediction signal.

Models are currently trained on a clearly identified `SYNTHETIC_DEMO_DATA` dataset and are designed for future integration with experimentally validated datasets.

### Layer C — Weighted Hybrid Ranking

Combines rule-based compatibility, ML signals, sustainability scores, and cost efficiency according to user priorities.

The output is presented as a **Compatibility Score (0–100)**, not a probability of success.

---

## 🔬 Material Science & MAP Analysis

### Packaging Material Knowledge Base

Packo maintains a structured database of 20 materials:

`LDPE`, `HDPE`, `PET`, `PP`, `BOPP`, `PVC`, `ALU_FOIL`, `MET_FILM`, `PAPER`, `CORRUGATED`, `GLASS`, `METAL_CAN`, `PLA`, `CELLULOSE`, `CHITOSAN`, `STARCH_BIO`, `MULTILAYER`, `MICRO_PERF`, `BREATHABLE`, `VACUUM_STRUCT`.

Material properties include:

- Oxygen Transmission Rate (OTR).
- Water Vapor Transmission Rate (WVTR).
- Tensile and mechanical properties.
- Measurement units and testing conditions.
- Data-status classifications: `sourced_typical`, `estimated_range`, and `unavailable`.

Referenced testing standards include ASTM D3985, ASTM F1249, and ASTM D882.

### Modified Atmosphere Packaging

The MAP analyzer evaluates:

- Food respiration rate and Respiratory Quotient (RQ).
- Passive versus active MAP requirements.
- Film oxygen transmission demand.
- Micro-perforation requirements.
- Anaerobic fermentation risks.
- Missing-input validation.

### Shelf-Life Estimation

Uses a hybrid approach combining Q10 temperature-dependent kinetic modelling and a synthetic Random Forest regression signal.

It compares baseline shelf life, recommended packaging estimates, and desired shelf-life targets.

---

## 🏗️ Technology Stack & Architecture

| Component | Technologies |
|---|---|
| Frontend | React 19, TypeScript, Vite 6 |
| UI & Styling | Tailwind CSS v4, Lucide Icons |
| Visualization | Recharts |
| Routing & API | React Router v7, Axios |
| Backend | Python, FastAPI |
| Validation | Pydantic v2 |
| ORM & Migrations | SQLAlchemy 2.0, Alembic |
| Machine Learning | Scikit-learn |
| Data Processing | Pandas, NumPy |
| Model Persistence | Joblib |
| Authentication | PyJWT, Argon2-cffi |
| PDF Generation | ReportLab |
| Database | PostgreSQL, SQLite |
| Testing | Pytest, Vitest, React Testing Library |

### System Architecture

```text
             USER
               |
               v
       REACT + TYPESCRIPT
               |
               v
          FASTAPI BACKEND
               |
       +-------+-------+
       |       |       |
       v       v       v
     RULE     ML     MATERIAL
    ENGINE  MODELS   DATABASE
       |       |       |
       +-------+-------+
               |
               v
       HYBRID RANKING
               |
       +-------+-------+
       |       |       |
       v       v       v
      MAP   SHELF-LIFE COST &
    ANALYSIS ESTIMATION SUSTAINABILITY
       |       |       |
       +-------+-------+
               |
               v
        POSTGRESQL / SQLITE
               |
               v
      RECOMMENDATIONS & REPORTS
```

---

## 🔐 Authentication & Data Management

- JWT-based authentication.
- Argon2 password hashing.
- Role-based access control.
- User-isolated recommendation history.
- Saved-product reuse and comparison.
- Administrator dashboard.
- PostgreSQL database with Alembic migrations.
- SQLite fallback for local development.

---

## 💻 Installation & Setup

### Prerequisites

- Python 3.11+
- Node.js and npm
- PostgreSQL (optional for local development)

### 1. Clone Repository

```bash
git clone https://github.com/varshininalluri/Packo.git
cd Packo
```

### 2. Environment Configuration

Copy the example environment file:

```powershell
Copy-Item .env.example backend\.env
```

Configure `SECRET_KEY` and `DATABASE_URL` in `backend/.env`.

For SQLite:

```env
DATABASE_URL=sqlite:///./food_packaging_ai.db
```

For PostgreSQL:

```env
DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/food_packaging_ai
```

### 3. Backend Setup

```powershell
cd backend

python -m pip install -r requirements.txt

alembic upgrade head

python -m seed.run_seed

uvicorn app.main:app --reload --port 8000
```

### 4. Frontend Setup

Open another terminal:

```powershell
cd frontend

npm install

npm run dev
```

**Application URLs**

- Frontend: http://localhost:5173
- API Documentation: http://localhost:8000/docs
- Health Check: http://localhost:8000/api/health

---

## 🧪 Testing & Verification

**Backend – Pytest**

```powershell
cd backend
pytest
```

**Frontend – Vitest**

```powershell
cd frontend
npm run test
```

**Production Build**

```powershell
npm run build
```

---

## ⚖️ Scientific Scope & Technical Boundaries

To maintain scientific transparency, Packo defines the following limitations:

1. **Synthetic ML Dataset:** Current machine learning models use `SYNTHETIC_DEMO_DATA`. Internal cross-validation metrics do not represent real-world laboratory accuracy.
2. **Material Properties:** OTR, WVTR, and tensile-property values include sourced typical values and estimated ranges. Actual supplier technical data sheets and test conditions must be verified.
3. **Cost Estimates:** Default material costs are illustrative USD assumptions, not live supplier quotations.
4. **Shelf-Life Predictions:** Estimates are decision-support outputs and do not replace laboratory shelf-life studies or microbiological challenge testing.
5. **Food Safety:** Recommendations do not constitute food-safety certification, migration compliance approval, or regulatory authorization.
6. **Sustainability:** Biodegradability and compostability depend on material composition and actual disposal conditions.

---

## 📚 Project Documentation

- [Architecture Overview](documentation/architecture.md)
- [Database Design](documentation/database-design.md)
- [API Documentation](documentation/api-documentation.md)
- [User Guide](documentation/user-guide.md)

---

## 🚀 Future Enhancements

- Integration of experimentally validated packaging datasets.
- Advanced ML models for shelf-life prediction.
- Real-time cold-chain monitoring.
- Supplier-specific material property integration.
- Dynamic packaging cost estimation.
- Expanded life-cycle sustainability assessment.

---

**Packo — Smart Packaging. Smarter Freshness.**
