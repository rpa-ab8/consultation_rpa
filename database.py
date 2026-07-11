from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from config import settings
from logger import logger


logger.info(f"Connecting to database: {settings.db_host}:{settings.db_port}/{settings.db_name}")

engine = create_engine(
    settings.db_url(),
    pool_size=20,
    max_overflow=30,
    pool_timeout=60,
    pool_pre_ping=True
)
logger.info("SQLAlchemy engine created (pool_size=20, max_overflow=30)")

sesion_lo = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

import models
Base.metadata.create_all(bind=engine)
logger.info("Database tables verified / created via create_all")


def get_db():
    db = sesion_lo()
    try:
        yield db
    finally:
        db.close()