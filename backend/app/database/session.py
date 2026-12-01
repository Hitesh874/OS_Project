"""
AI-OS Doctor - SQLAlchemy Database Engine & Session Factory
Configures SQLite/PostgreSQL connection pooling and provides FastAPI request session dependencies.
"""

from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from backend.app.core.config import settings
from backend.app.database.base import Base

# Configure SQLite-specific concurrency settings where applicable
connect_args = {}
if settings.DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

# Initialize connection engine
engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    echo=False,
)

# Thread-local sessionmaker
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency yielding an isolated transactional database session per request.
    Guarantees automatic session closure on request completion.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """
    Imports all models and initializes database tables.
    Safe to execute on server startup.
    """
    # Import all models to ensure registration in Base.metadata
    from backend.app import models  # noqa: F401
    Base.metadata.create_all(bind=engine)

