from collections.abc import Generator
from threading import Lock

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings


def normalize_database_url(database_url: str) -> str:
    normalized = database_url.strip()
    if normalized.startswith("postgresql://"):
        return normalized.replace("postgresql://", "postgresql+psycopg://", 1)
    return normalized


def get_database_url() -> str:
    database_url = get_settings().database_url or "sqlite:///./jobmatch.db"
    return normalize_database_url(database_url)


def create_database_engine(database_url: str | None = None) -> Engine:
    target = normalize_database_url(database_url) if database_url else get_database_url()
    connect_args = {"check_same_thread": False} if target.startswith("sqlite") else {}
    engine_kwargs: dict[str, object] = {
        "pool_pre_ping": True,
        "connect_args": connect_args,
    }
    if target in {"sqlite:///:memory:", "sqlite://"}:
        engine_kwargs["poolclass"] = StaticPool
    return create_engine(target, **engine_kwargs)


engine = create_database_engine()
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
_local_memory_session_lock = Lock()


def get_session() -> Generator[Session, None, None]:
    settings = get_settings()
    if settings.app_env == "local":
        from app.dev.seed import seed_dev_data

        seed_dev_data()
    should_lock = settings.app_env == "local" and get_database_url() in {"sqlite:///:memory:", "sqlite://"}
    if should_lock:
        _local_memory_session_lock.acquire()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        if should_lock:
            _local_memory_session_lock.release()
