import os

import fakeredis.aioredis
import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Configure deterministic test environment before importing app modules
os.environ.setdefault("JWT_SECRET_KEY", "test-only-jwt-secret-key-at-least-32-chars")
os.environ.setdefault("MASTER_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")

from app.config import get_settings
from app.database import Base, get_db
from app.main import create_app
from app.models.auth import User, UserRole
from app.redis_client import set_redis_client
from app.security.auth import hash_password


@pytest_asyncio.fixture()
async def db_session():
    get_settings.cache_clear()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    async with session_factory() as session:
        # Seed test users
        users = [
            User(
                email="admin@test.local",
                full_name="Test Admin",
                password_hash=hash_password("AdminPass!123"),
                role=UserRole.ADMIN.value,
            ),
            User(
                email="investigator@test.local",
                full_name="Test Investigator",
                password_hash=hash_password("InvPass!123"),
                role=UserRole.INVESTIGATOR.value,
            ),
            User(
                email="analyst@test.local",
                full_name="Test Analyst",
                password_hash=hash_password("AnalystPass!123"),
                role=UserRole.ANALYST.value,
            ),
            User(
                email="auditor@test.local",
                full_name="Test Auditor",
                password_hash=hash_password("AuditorPass!123"),
                role=UserRole.AUDITOR.value,
            ),
        ]
        session.add_all(users)
        await session.commit()
        yield session

    await engine.dispose()


@pytest_asyncio.fixture()
async def client(db_session: AsyncSession):
    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    set_redis_client(fake_redis)

    app = create_app()

    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    await fake_redis.aclose()
    set_redis_client(None)
