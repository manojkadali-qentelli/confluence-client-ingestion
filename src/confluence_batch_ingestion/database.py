from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import settings
from .models import Base


_engine = None
SessionLocal = None


def _get_engine(database_url: str | None = None):
    global _engine

    if database_url:
        return create_engine(database_url, pool_pre_ping=True, future=True)

    if _engine is None:
        _engine = create_engine(settings.sqlalchemy_database_url, pool_pre_ping=True, future=True)
    return _engine


def get_engine(database_url: str | None = None):
    return _get_engine(database_url)


def init_db(database_url: str | None = None) -> None:
    engine = _get_engine(database_url)
    Base.metadata.create_all(bind=engine)


@contextmanager
def session_scope(database_url: str | None = None) -> Iterator[Session]:
    engine = _get_engine(database_url)
    session_factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
