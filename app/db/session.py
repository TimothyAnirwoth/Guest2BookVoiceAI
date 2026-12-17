from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings


def create_database(settings: Settings):
    """Create an async SQLAlchemy engine and session factory for PostgreSQL."""

    if settings.database_url is None:
        raise ValueError("DATABASE_URL is required to create database infrastructure.")

    raw_url = settings.database_url.get_secret_value()
    if raw_url.startswith("postgres://"):
        raw_url = raw_url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif raw_url.startswith("postgresql://"):
        raw_url = raw_url.replace("postgresql://", "postgresql+asyncpg://", 1)

    url = make_url(raw_url)
    query = dict(url.query)
    query.pop("sslmode", None)
    query.pop("channel_binding", None)
    url = url.set(query=query)

    engine = create_async_engine(
        url,
        connect_args={"ssl": "require"},
        pool_pre_ping=True,
        pool_size=1,
        max_overflow=4,
        pool_timeout=10,
    )
    sessions = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, sessions
