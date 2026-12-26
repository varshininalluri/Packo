# Database Design — 19 Normalized Tables

All models are defined with SQLAlchemy 2.0 in `backend/app/models/` and managed by Alembic migrations in `backend/migrations/versions/`.

| # | Table | Purpose |
|---|---|---|
| 1 | `roles` | RBAC roles (`user`, `admin`) |
| 2 | `users` | Accounts with Argon2 password hashes and FK to `roles` |
| 3 | `food_categories` | 10 standardized food categories & spoilage risk profiles |
| 4 | `food_commodities` | 26 seeded reference commodities with default storage & MAP gas ranges |
| 5 | `food_properties` | Moisture, fat, pH, aw, microbial risk, respiration, sensitivities, Q10 |
| 6 | `packaging_materials` | 20 materials with barrier ratings, food-contact, sustainability, apps |
| 7 | `packaging_structures` | Format types (pouch/tray/bottle/can/jar/wrap/box), gauges, unit weights |
| 8 | `material_properties` | OTR, WVTR, tensile, puncture ranges with units & `data_status` |
| 9 | `material_test_conditions` | Temp °C, RH %, ref thickness µm, test standards (ASTM D3985/F1249/D882) |
| 10 | `scientific_references` | Textbooks, journals, and ASTM standards linked to property entries |
| 11 | `packaging_costs` | Illustrative/supplier cost per kg, assumed weight, unit & 1,000-unit cost |
| 12 | `packaging_compatibility_rules` | Configurable food-science rules, weights, active toggles, rationale |
| 13 | `recommendation_sessions` | Saved user analysis inputs, summary, MAP, ML metadata, top material |
| 14 | `recommendation_results` | Top 5 ranked material rows with component scores and explanations |
| 15 | `recommendation_specifications` | Target requirement vs material property comparison table rows |
| 16 | `shelf_life_predictions` | Baseline, min/max/midpoint estimate, target, method, assumptions |
| 17 | `sustainability_assessments` | 5-component sustainability score breakdown & end-of-life caveats |
| 18 | `saved_products` | User-saved reusable product input payloads |
| 19 | `generated_reports` | Metadata & file paths for generated PDF reports |

All foreign keys, unique constraints, check constraints (moisture/fat/pH/aw bounds), and indexes are enforced identically on PostgreSQL and SQLite (`PRAGMA foreign_keys=ON`).
