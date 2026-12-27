import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# SQLite needs no setup, so it is the default for local development. Docker sets DATABASE_URL to
# Postgres. If a database is named but can't be reached, the app fails instead of quietly using another.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./oilrig.db")
# Name the driver: which one plain postgresql:// means depends on the SQLAlchemy version.
DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def utcnow():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).replace(tzinfo=None)  # columns hold naive UTC


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
