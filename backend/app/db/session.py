"""SQLAlchemy engine, session factory, and FastAPI DB dependency."""

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()


def build_engine(database_url: str | None = None, echo: bool | None = None):
    """Create a SQLAlchemy engine configured for PostgreSQL or SQLite fallback."""
    url = database_url or settings.DATABASE_URL
    use_echo = settings.SQLALCHEMY_ECHO if echo is None else echo
    engine_kwargs: dict[str, Any] = {"echo": use_echo}

    if url.startswith("sqlite"):
        engine_kwargs["connect_args"] = {"check_same_thread": False}
    else:
        engine_kwargs.update(
            {
                "pool_pre_ping": True, "pool_recycle": 300,
                "pool_size": 10,
                "max_overflow": 20,
            }
        )

    return create_engine(url, **engine_kwargs)


engine = build_engine()

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and ensure closure."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
