"""Engine, session factory and declarative base: the one place a connection is configured."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    """Declarative base every model inherits from."""


engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def get_session() -> Session:
    """A session for one unit of work; the caller commits or rolls back and closes it."""
    return SessionLocal()
