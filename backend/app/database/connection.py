import os
os.environ["SQLALCHEMY_NO_CYTHON"] = "1"

import re
import logging
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings

logger = logging.getLogger("stocksense.database")


def get_normalized_database_url(url: str) -> str:
    """
    Normalizes PostgreSQL / Neon URLs to work smoothly with psycopg3 or sqlite.
    - Strips 'jdbc:' prefix if present (from Java/Neon dashboards).
    - Converts 'postgres://' or 'postgresql://' to 'postgresql+psycopg://'.
    - If a remote PostgreSQL URL lacks authentication credentials, falls back to local sqlite.
    """
    if not url:
        return "sqlite:///./stocksense.db"

    clean_url = url.strip().strip("'\"")

    if clean_url.startswith("jdbc:"):
        clean_url = clean_url[5:]

    if clean_url.startswith("postgres://"):
        clean_url = re.sub(r"^postgres://", "postgresql+psycopg://", clean_url)
    elif clean_url.startswith("postgresql://") and not clean_url.startswith("postgresql+"):
        clean_url = re.sub(r"^postgresql://", "postgresql+psycopg://", clean_url)

    # Check if remote postgresql has user credentials (contains '@')
    if clean_url.startswith("postgresql") and "@" not in clean_url:
        logger.warning(
            "Configured PostgreSQL DATABASE_URL is missing username/password credentials. "
            "Falling back to local SQLite database for development."
        )
        return "sqlite:///./stocksense.db"

    return clean_url


db_url = get_normalized_database_url(settings.DATABASE_URL)

engine_kwargs = {
    "echo": settings.DATABASE_ECHO,
}

if db_url.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    # Production / Neon PostgreSQL connection pool settings
    engine_kwargs["pool_pre_ping"] = True
    engine_kwargs["pool_size"] = 10
    engine_kwargs["max_overflow"] = 20

engine = create_engine(db_url, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
