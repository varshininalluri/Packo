
# Packo – Intelligent Food Packaging Recommendation System

**Smart Packaging. Smarter Freshness.**

Packo is an AI-powered food packaging recommendation platform that identifies suitable packaging materials based on food properties, storage conditions, transportation requirements, and desired shelf life.

It combines food-science rules, machine learning, and material-property analysis to provide explainable packaging recommendations, shelf-life estimates, sustainability assessments, and cost comparisons.

## Key Features

- **Hybrid AI Recommendation Engine:** Combines food-science rules, Random Forest models, and weighted ranking to recommend suitable packaging materials.
- **20-Material Knowledge Base:** Evaluates materials such as LDPE, HDPE, PET, PP, glass, aluminium foil, PLA, and multilayer packaging using OTR, WVTR, and mechanical properties.
- **MAP Analyzer:** Evaluates respiration rates, oxygen requirements, passive and active MAP, and micro-perforation needs.
- **Shelf-Life Estimation:** Uses Q10-based temperature modelling and a Random Forest regression signal.
- **Sustainability & Cost Analysis:** Compares environmental factors and illustrative packaging costs.
- **Interactive Analytics:** Displays recommendation insights through Recharts and generates downloadable PDF reports.
- **Authentication & Admin:** Supports JWT authentication, Argon2 password hashing, role-based access, and user-specific recommendation history.

## Technology Stack

| Frontend | Backend | Database & ML |
|---|---|---|
| React 19 | Python | PostgreSQL |
| TypeScript | FastAPI | SQLite |
| Tailwind CSS | SQLAlchemy | Scikit-learn |
| Vite | Pydantic | Pandas, NumPy |
| Recharts | Alembic | Joblib |
| Axios | ReportLab | |

## Recommendation Architecture

Packo uses a three-layer hybrid approach:

1. **Food-Science Rule Engine:** Evaluates moisture, oxidation, respiration, temperature, microbial risks, and packaging requirements.
2. **Machine Learning:** Uses `RandomForestClassifier` and `RandomForestRegressor` trained on synthetic demonstration data.
3. **Hybrid Ranking:** Combines rule compatibility, ML signals, sustainability, and cost efficiency to generate ranked recommendations.

Scores represent **Compatibility Scores (0–100), not probabilities.**

## Getting Started

### Prerequisites
- Python 3.11+
- Node.js and npm
- PostgreSQL (optional; SQLite supported)

### 1. Clone Repository

```bash
git clone https://github.com/varshininalluri/Packo.git
cd Packo
```

### 2. Backend Setup

```powershell
cd backend
python -m pip install -r requirements.txt
alembic upgrade head
python -m seed.run_seed
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup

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

Configure `backend/.env` with your `SECRET_KEY` and `DATABASE_URL` before starting the backend. SQLite can be used for local development.

## Testing

**Backend:**
```bash
cd backend
pytest
```

**Frontend:**
```bash
cd frontend
npm run test
npm run build
```

## Documentation

- [Architecture Overview](documentation/architecture.md)
- [Database Design](documentation/database-design.md)
- [API Documentation](documentation/api-documentation.md)
- [User Guide](documentation/user-guide.md)

## Scientific Scope & Limitations

- ML models currently use `SYNTHETIC_DEMO_DATA`; results are not validated against real-world laboratory datasets.
- Material-property values are sourced typical values or estimated ranges and must be verified against supplier technical data sheets.
- Packaging costs are illustrative estimates, not live supplier quotations.
- Shelf-life estimates are decision-support outputs, not food-safety certifications.
- Sustainability scores do not guarantee biodegradability or compostability under all conditions.

**Packo – Smart Packaging. Smarter Freshness.**
