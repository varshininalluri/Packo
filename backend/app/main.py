from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api import (
    admin,
    assistant,
    auth,
    cost,
    dashboard,
    experimental_data,
    foods,
    materials,
    recommendations,
    reports,
    shelf_life,
    sustainability,
)
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging_config import configure_logging
from app.database.init_db import init_db
from app.database.session import SessionLocal
from app.ml.model_manager import ml_manager

configure_logging()
logger = logging.getLogger("packo.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s", settings.APP_NAME, settings.APP_VERSION)
    init_db()
    ml_manager.ensure_loaded()
    logger.info("Database and ML pipeline ready.")
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Intelligent decision-support API combining food-science rules, a structured packaging material "
        "knowledge base (20 materials with test conditions & references), MAP analysis, shelf-life estimation, "
        "sustainability scoring, cost comparison, PDF reports, and a scikit-learn ML pipeline."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(auth.router)
app.include_router(foods.router)
app.include_router(materials.router)
app.include_router(recommendations.router)
app.include_router(shelf_life.router)
app.include_router(sustainability.router)
app.include_router(cost.router)
app.include_router(reports.router)
app.include_router(dashboard.router)
app.include_router(admin.router)
app.include_router(experimental_data.router)
app.include_router(assistant.router)


@app.get("/", tags=["Health"])
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", tags=["Health"])
def health_check():
    db_ok = True
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "error",
        "database": "connected" if db_ok else "disconnected",
        "dialect": "postgresql" if "postgresql" in settings.DATABASE_URL else "sqlite",
    }
