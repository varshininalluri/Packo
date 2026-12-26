# Packo – Intelligent Food Packaging Recommendation System

**Smart Packaging. Smarter Freshness.**

Packo is an AI-powered, scientifically transparent food packaging recommendation platform designed to help identify suitable packaging materials based on food commodity characteristics, storage conditions, transportation requirements, and desired shelf-life targets.

The platform combines food-science principles, material-property analysis, machine learning, and multi-criteria optimization to generate explainable packaging recommendations, technical specifications, Modified Atmosphere Packaging (MAP) strategies, shelf-life estimates, sustainability assessments, and cost comparisons.

---

## Key Features

### 1. Hybrid 3-Layer Recommendation Engine

Packo uses a hybrid recommendation architecture consisting of three integrated layers:

**Layer A – Food-Science Rule Engine**
- Modular, configurable, database-backed food-science rules.
- Evaluates high moisture content, lipid oxidation, oxygen sensitivity, and light sensitivity.
- Considers fresh produce respiration and frozen storage requirements.
- Handles acidity, hot-fill processing, and extended ambient shelf-life requirements.
- Evaluates microbial risks and mechanical handling during transportation.
- Matches food characteristics with relevant packaging barrier properties.

**Layer B – Machine Learning Pipeline**
- Implements Scikit-learn machine learning models.
- `RandomForestClassifier` generates material suitability signals.
- `RandomForestRegressor` generates shelf-life prediction signals.
- Models are currently trained using a clearly labeled `SYNTHETIC_DEMO_DATA` dataset.
- Designed to support future replacement with experimentally validated food-packaging datasets.

**Layer C – Weighted Hybrid Ranking**
- Combines food-science rule compatibility, ML suitability signals, sustainability scores, and cost efficiency.
- Supports user-defined recommendation priorities.
- Produces ranked packaging alternatives with explainable evaluation factors.
- Displays results as **Compatibility Scores (0–100)** rather than probabilities.

### 2. Structured Packaging Material Knowledge Base

Includes a structured knowledge base of 20 packaging materials:

| Category | Materials |
|---|---|
| Polymeric materials | LDPE, HDPE, PET, PP, BOPP, PVC |
| Barrier materials | ALU_FOIL, MET_FILM |
| Paper-based materials | PAPER, CORRUGATED |
| Rigid packaging | GLASS, METAL_CAN |
| Biodegradable materials | PLA, CELLULOSE, CHITOSAN, STARCH_BIO |
| Advanced packaging | MULTILAYER, MICRO_PERF, BREATHABLE, VACUUM_STRUCT |

Each material record includes:
- Oxygen Transmission Rate (OTR).
- Water Vapor Transmission Rate (WVTR).
- Mechanical and tensile properties.
- Measurement units and test conditions.
- Property ranges and data availability status.
- Relevant scientific literature references.

Supported testing standards include:
- ASTM D3985 – Oxygen Gas Transmission Rate.
- ASTM F1249 – Water Vapor Transmission Rate.
- ASTM D882 – Tensile Properties of Thin Plastic Sheeting.

Material-property records use three explicit data-status classifications:

- `sourced_typical`
- `estimated_range`
- `unavailable`

### 3. Modified Atmosphere Packaging (MAP) Analyzer

The MAP analysis module evaluates packaging requirements for fresh and respiration-sensitive food commodities.

Key capabilities:
- Food respiration rate analysis.
- Respiratory Quotient (RQ) evaluation.
- Passive versus active MAP assessment.
- Film OTR demand calculations.
- Micro-perforation requirements.
- Anaerobic fermentation risk assessment.
- Validation of missing or insufficient input parameters.

### 4. Scientific Shelf-Life Estimation

Packo combines a temperature-dependent Q10 kinetic model with a synthetic Random Forest regression signal.

The system compares:
- Baseline shelf-life estimates.
- Recommended packaging shelf-life estimates.
- Desired shelf-life targets.

Results include relevant assumptions, model signals, and microbial safety disclaimers.

### 5. Sustainability and Cost Optimization

Provides transparent packaging evaluation using a five-factor sustainability scoring approach.

Features include:
- Sustainability score comparison.
- Material selection based on environmental considerations.
- Biodegradability and compostability caveats.
- Illustrative packaging cost-per-unit calculations.
- Cost comparisons per 1,000 packaging units.
- Administrator-editable material cost assumptions.

### 6. Interactive Analytics and PDF Reports

- Interactive visualizations using Recharts.
- Charts populated using live backend API data.
- Downloadable engineering recommendation reports.
- PDF generation using ReportLab.
- Material comparison and recommendation summaries.

### 7. Authentication and Administration

- Secure password hashing using Argon2.
- JWT-based authentication.
- Role-based access control.
- User-isolated recommendation history.
- Packaging comparison functionality.
- Saved-product reuse.
- Administrator dashboard for managing relevant system data.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | React 19, TypeScript, Vite 6 |
| Styling | Tailwind CSS v4 |
| Data Visualization | Recharts |
| Routing | React Router v7 |
| HTTP Client | Axios |
| Form Validation | React Hook Form, Zod |
| Icons | Lucide Icons |
| Frontend Testing | Vitest, React Testing Library |
| Backend | Python 3.11+, FastAPI |
| Data Validation | Pydantic v2 |
| ORM | SQLAlchemy 2.0 |
| Database Migrations | Alembic |
| Machine Learning | Scikit-learn |
| Data Processing | Pandas, NumPy |
| Model Persistence | Joblib |
| PDF Generation | ReportLab |
| Authentication | PyJWT, Argon2-cffi |
| Backend Testing | Pytest |
| Primary Database | PostgreSQL |
| Local Development Database | SQLite |

**Database architecture:** PostgreSQL is the primary database target with Alembic migrations. SQLite provides a zero-configuration fallback for local development when PostgreSQL is not running.

---

## System Architecture

Packo follows a full-stack architecture separating the frontend, backend services, machine learning pipeline, and relational database.

```text
                 USER
                   |
                   v
        REACT + TYPESCRIPT FRONTEND
                   |
          REST API COMMUNICATION
                   |
                   v
             FASTAPI BACKEND
                   |
        +----------+----------+
        |          |          |
        v          v          v
    FOOD-SCIENCE  ML MODEL   DATA
    RULE ENGINE   PIPELINE   PROCESSING
        |          |          |
        +----------+----------+
                   |
                   v
          HYBRID RANKING ENGINE
                   |
        +----------+----------+
        |          |          |
        v          v          v
    MATERIAL    SHELF-LIFE  SUSTAINABILITY
    ANALYSIS     ESTIMATION   & COST
        |          |          |
        +----------+----------+
                   |
                   v
           POSTGRESQL / SQLITE
                   |
                   v
       RECOMMENDATIONS & ANALYTICS
                   |
          +--------+--------+
          |                 |
          v                 v
     DASHBOARDS         PDF REPORTS
```

The frontend communicates with the backend through REST APIs. The backend coordinates food-science rules, machine learning predictions, material-property evaluation, and weighted recommendation ranking.

---

## Quick Start – Windows PowerShell

Follow these instructions to run Packo locally.

### Prerequisites

Install the following tools:

- Python 3.11 or later.
- Node.js and npm.
- Git.
- PostgreSQL (optional, recommended for persistent database use).
- Visual Studio Code or another preferred IDE.

### 1. Clone the Repository

```powershell
git clone https://github.com/varshininalluri/Packo.git
cd Packo
```

### 2. Configure Environment Variables

Copy the example environment file into the backend directory:

```powershell
Copy-Item .env.example backend\.env
```

Update the environment configuration with your database connection and a secure application secret.

Example:

```env
SECRET_KEY=your_secure_secret_key
DATABASE_URL=sqlite:///./food_packaging_ai.db
```

**PostgreSQL Configuration (Recommended)**

Ensure that PostgreSQL is running and create the database:

```powershell
& "C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "CREATE DATABASE food_packaging_ai;"
```

Configure the backend `.env` file:

```env
DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/food_packaging_ai
```

Replace `YOUR_PASSWORD` with your actual PostgreSQL password.

**SQLite Configuration (Local Development)**

If PostgreSQL is not available, use:

```env
DATABASE_URL=sqlite:///./food_packaging_ai.db
```

SQLite provides a convenient local development option.

### 3. Backend Setup

Open a PowerShell terminal:

```powershell
cd backend

python -m pip install -r requirements.txt

alembic upgrade head

python -m seed.run_seed

uvicorn app.main:app --reload --port 8000
```

The backend will be available at:

| Service | URL |
|---|---|
| FastAPI Application | http://localhost:8000 |
| Swagger API Documentation | http://localhost:8000/docs |
| Health Check | http://localhost:8000/api/health |

### 4. Frontend Setup

Open a second PowerShell terminal:

```powershell
cd frontend

npm install

npm run dev
```

The frontend will be available at:

**http://localhost:5173**

---

## Demo Credentials

The following are the existing demonstration credentials:

| Role | Email | Password |
|---|---|---|
| General User | researcher@packsense.ai | User@PackSense2026! |
| Administrator | admin@packsense.ai | Admin@PackSense2026! |

These credentials are intended for local demonstration purposes. Change default credentials before any public deployment.

---

## Testing and Verification

Packo includes backend and frontend testing to verify application functionality.

### Backend Testing – Pytest

```powershell
cd backend

pytest
```

### Frontend Testing – Vitest

```powershell
cd frontend

npm run test
```

### Production Build Verification

```powershell
npm run build
```

The production build command checks whether the frontend can be compiled for deployment.

---

## Project Documentation

Detailed technical documentation is available in the `documentation/` directory.

| Document | Description |
|---|---|
| [Architecture Overview](documentation/architecture.md) | System architecture and component interactions |
| [Database Design](documentation/database-design.md) | Relational database structure and 19-table design |
| [API Documentation](documentation/api-documentation.md) | Backend REST API details |
| [User Guide](documentation/user-guide.md) | Application usage and workflows |

---

## Scientific Scope, Assumptions and Limitations

Packo is designed as an engineering decision-support platform. Its outputs must be interpreted within the following scientific limitations.

### 1. Machine Learning Dataset

The current Scikit-learn models use a synthetic demonstration dataset identified as `SYNTHETIC_DEMO_DATA`.

- Internal cross-validation metrics represent model behavior on synthetic demonstration data.
- These metrics do not establish real-world laboratory accuracy.
- Real experimental datasets are required for meaningful external validation.

### 2. Material Properties

Seeded OTR, WVTR, and tensile-property ranges are based on sourced typical literature values and estimated ranges.

References include:

- Robertson (2012).
- Marsh & Bugusu (2007).
- Kader (2002).
- Siracusa et al. (2008).

Actual material properties can vary depending on material composition, thickness, processing, temperature, relative humidity, and testing conditions.

Always verify supplier technical data sheets and applicable test conditions before practical implementation.

### 3. Cost Assumptions

Default packaging cost values are illustrative assumptions expressed in USD.

These values are intended for comparative demonstration and should be replaced with actual supplier quotations before commercial decision-making.

### 4. Shelf-Life and Food Safety

Shelf-life outputs are engineering estimates based on model assumptions and available input parameters.

They do not replace:

- Laboratory shelf-life studies.
- Microbiological challenge testing.
- Food-contact migration testing.
- Regulatory compliance verification.
- Food-safety validation and approval.

### 5. Sustainability Assessment

Sustainability scores provide comparative decision-support information.

Biodegradable, bio-based, and compostable materials are not automatically environmentally preferable in every application. Their actual environmental performance depends on material composition, production processes, disposal infrastructure, and end-of-life conditions.

---

## Future Enhancements

Potential future development directions include:

- Training and validating ML models using real experimental packaging datasets.
- Integration of verified supplier material-property databases.
- Real-time environmental and cold-chain monitoring.
- Advanced shelf-life prediction using experimentally calibrated kinetic models.
- Expanded sustainability evaluation using life-cycle assessment data.
- Supplier quotation integration for dynamic cost comparisons.
- Cloud deployment and scalable recommendation services.

---

## Project Information

**Project:** Packo – Intelligent Food Packaging Recommendation System

**Category:** Artificial Intelligence | Machine Learning | Food Technology | Decision Support Systems

**Repository:** https://github.com/varshininalluri/Packo

**Primary Goal:** Make scientifically informed food packaging selection more accessible through explainable AI, material science, and engineering-based decision support.

---

**Packo – Smart Packaging. Smarter Freshness.**
