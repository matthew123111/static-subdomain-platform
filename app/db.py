from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, scoped_session, sessionmaker


Base = declarative_base()
SessionLocal = scoped_session(sessionmaker(autoflush=False, autocommit=False, expire_on_commit=False))
engine = None


def init_db(app) -> None:
    global engine

    sqlite_path = Path(app.config["SQLITE_PATH"])
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    Path(app.config["STORAGE_ROOT"]).mkdir(parents=True, exist_ok=True)

    database_url = app.config["DATABASE_URL"]
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}

    engine = create_engine(database_url, future=True, pool_pre_ping=True, connect_args=connect_args)
    SessionLocal.configure(bind=engine)

    from .models import AuditLog, RateLimitEvent, Site, User  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_session():
    return SessionLocal()
