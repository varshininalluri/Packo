# API Documentation Summary

Interactive OpenAPI / Swagger UI is served live at `http://localhost:8000/docs`.

| Group | Method & Path | Auth | Description |
|---|---|---|---|
| Health | `GET /api/health` | Public | Server & DB connectivity status |
| Auth | `POST /api/auth/register` | Public | Register new user account |
| Auth | `POST /api/auth/login` | Public | Authenticate and receive JWT |
| Auth | `GET /api/auth/me` | User | Get current profile |
| Auth | `PUT /api/auth/me` | User | Update profile details |
| Foods | `GET /api/foods/categories` | Public | List 10 food categories |
| Foods | `GET /api/foods` | Public | Search/filter reference food commodities |
| Foods | `GET /api/foods/{id}` | Public | Get commodity detail + properties |
| Foods | `POST/PUT/DELETE /api/foods` | Admin | Manage food commodities |
| Saved | `GET/POST/DELETE /api/foods/saved` | User | Manage user's reusable products |
| Materials | `GET /api/materials` | Public | Search/filter 20 packaging materials |
| Materials | `GET /api/materials/{id}` | Public | Full specs, test conditions, references, cost |
| Materials | `GET /api/materials/references` | Public | List scientific references |
| Materials | `POST/PUT/DELETE /api/materials` | Admin | Manage materials & costs |
| Recommend | `POST /api/recommendations/analyze` | User | Run 3-layer hybrid engine & persist session |
| Recommend | `GET /api/recommendations` | User | List user's history |
| Recommend | `GET /api/recommendations/{id}` | User/Owner | Retrieve full session report |
| Recommend | `DELETE /api/recommendations/{id}` | User/Owner | Delete own session |
| Recommend | `POST /api/recommendations/compare` | User | Compare 2–4 owned sessions |
| Shelf Life | `POST /api/shelf-life/predict` | Public | Standalone Q10 + RF demo estimate |
| Sustain. | `POST /api/sustainability/analyze` | Public | Score selected/all materials |
| Cost | `POST /api/cost/compare` | Public | Compare illustrative/supplier costs |
| Reports | `GET /api/reports/{session_id}/download` | User/Owner | Generate & download PDF report |
| Dashboard | `GET /api/dashboard/summary` | User | User KPIs, recent sessions, charts |
| Admin | `GET /api/admin/statistics` | Admin | System counts |
| Admin | `GET/PUT /api/admin/materials` | Admin | Material & cost management |
| Admin | `GET/PUT /api/admin/rules` | Admin | Toggle/re-weight food-science rules |
| Admin | `GET /api/admin/ml-info` | Admin | ML pipeline metadata & synthetic disclaimer |
| Admin | `POST /api/admin/ml-retrain` | Admin | Retrain scikit-learn pipelines |
| Admin | `GET /api/admin/users` | Admin | View registered users |
| Admin | `GET /api/admin/health` | Admin | DB dialect & service status |
