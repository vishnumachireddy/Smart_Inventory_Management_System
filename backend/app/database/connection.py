import os
os.environ["SQLALCHEMY_NO_CYTHON"] = "1"

import re
import ssl
import logging
from typing import Generator
from urllib.parse import urlparse, parse_qs, urlunparse
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from app.core.config import settings

logger = logging.getLogger("stocksense.database")


def get_normalized_database_url(url: str) -> str:
    """
    Normalizes PostgreSQL / Neon URLs to work reliably across environments:
    - Strips 'jdbc:' prefix if present.
    - Uses pg8000 (pure-Python) for PostgreSQL to avoid native binary DLL blocks on Windows.
    - Normalizes query parameters for pg8000 SSL connection.
    """
    if not url:
        return "sqlite:///./stocksense.db"

    clean_url = url.strip().strip("'\"")

    if clean_url.startswith("jdbc:"):
        clean_url = clean_url[5:]

    if clean_url.startswith("sqlite"):
        return clean_url

    # Check if remote postgresql has user credentials (contains '@')
    if ("postgresql" in clean_url or "postgres" in clean_url) and "@" not in clean_url:
        logger.warning(
            "Configured PostgreSQL DATABASE_URL is missing username/password credentials. "
            "Falling back to local SQLite database for development."
        )
        return "sqlite:///./stocksense.db"

    # Convert to postgresql+pg8000
    if clean_url.startswith("postgres://"):
        clean_url = re.sub(r"^postgres://", "postgresql+pg8000://", clean_url)
    elif clean_url.startswith("postgresql://") and not clean_url.startswith("postgresql+"):
        clean_url = re.sub(r"^postgresql://", "postgresql+pg8000://", clean_url)
    elif clean_url.startswith("postgresql+psycopg://"):
        clean_url = re.sub(r"^postgresql\+psycopg://", "postgresql+pg8000://", clean_url)

    # Strip query parameters that pg8000 handles via connect_args
    parsed = urlparse(clean_url)
    clean_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, '', '', ''))

    return clean_url


db_url = get_normalized_database_url(settings.DATABASE_URL)

engine_kwargs = {
    "echo": settings.DATABASE_ECHO,
}

if db_url.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    # Production / Neon PostgreSQL connection pool settings with SSL Context
    ssl_ctx = ssl.create_default_context()
    engine_kwargs["connect_args"] = {"ssl_context": ssl_ctx}
    # Disable pre-ping across high-latency cross-continental connections to save ~850ms round-trip on every checkout
    engine_kwargs["pool_pre_ping"] = False
    engine_kwargs["pool_size"] = 8
    engine_kwargs["max_overflow"] = 12
    engine_kwargs["pool_recycle"] = 180
    engine_kwargs["pool_timeout"] = 20
    engine_kwargs["pool_use_lifo"] = True

engine = create_engine(db_url, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
