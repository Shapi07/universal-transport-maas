"""Database configuration and session management for LezdeZheT MaaS."""

from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Path to SQLite database file
BASE_DIR = Path(__file__).resolve().parent.parent
DB_FILE = BASE_DIR / "lezdezhet.db"
SQLALCHEMY_DATABASE_URL = f"sqlite:///{DB_FILE}"

# Engine with check_same_thread=False for SQLite multithreaded Streamlit/FastAPI access
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency to yield a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(seed_if_empty: bool = True):
    """Initialize database tables and optionally seed mock data."""
    # Import models so metadata knows all tables
    from . import models  # noqa: F401
    Base.metadata.create_all(bind=engine)

    if seed_if_empty:
        from .services.seed import seed_database_if_empty
        db = SessionLocal()
        try:
            seed_database_if_empty(db)
        finally:
            db.close()
