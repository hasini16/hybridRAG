"""Async SQLAlchemy engine, session factory, and pgvector health check."""

from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings

_settings = get_settings()

engine: AsyncEngine = create_async_engine(
    _settings.database_url,
    pool_size=_settings.db_pool_size,
    max_overflow=_settings.db_max_overflow,
    pool_pre_ping=True,
    future=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield a scoped async database session."""
    async with AsyncSessionLocal() as session:
        yield session


async def check_db_and_pgvector() -> tuple[bool, str]:
    """Verify database connectivity and pgvector extension presence."""
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            )
            version = result.scalar_one_or_none()
            if version is None:
                return False, "pgvector extension is not installed"
            return True, f"ok (pgvector {version})"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)
