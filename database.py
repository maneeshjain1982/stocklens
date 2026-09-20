"""
database.py — SQLAlchemy database setup for StockLens India.
Uses a local SQLite file (stocklens.db) for zero-config persistence.
"""

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

# SQLite file path — stored in the project root
SQLALCHEMY_DATABASE_URL = "sqlite:///./stocklens.db"

# connect_args required for SQLite to allow multi-threaded access (FastAPI uses threads)
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False}
)

# Each request gets its own DB session, closed after the request ends
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for all ORM models
Base = declarative_base()


def get_db():
    """FastAPI dependency: yields a DB session, ensures it's closed after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
