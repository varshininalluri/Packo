import logging
from app.database.base import Base
from app.database.session import SessionLocal, engine
import app.models  # noqa: F401
from seed.run_seed import seed_database

logger = logging.getLogger("packsense.init_db")


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        counts = seed_database(db)
        logger.info("Initialized DB schema and verified seed data: %s", counts)
