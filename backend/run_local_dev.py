"""
Local dev launcher (no Docker/Postgres/Redis required).
Clearly uses SQLite (local_dev.db) + in-memory FakeRedis for local UI preview & testing.
For production/Postgres/Redis deployment, use: docker compose up --build
"""

import asyncio
import os
import secrets

from cryptography.fernet import Fernet
import fakeredis.aioredis
import uvicorn

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./local_dev.db")
os.environ.setdefault("DATABASE_SYNC_URL", "sqlite:///./local_dev.db")
os.environ.setdefault("JWT_SECRET_KEY", secrets.token_urlsafe(48))
os.environ.setdefault("MASTER_ENCRYPTION_KEY", Fernet.generate_key().decode("utf-8"))
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://127.0.0.1:5174")
os.environ.setdefault("SEED_ADMIN_EMAIL", "admin@tnpolice-demo.local")
os.environ.setdefault("SEED_ADMIN_PASSWORD", "ChangeMe!Admin2026")
os.environ.setdefault("SEED_INVESTIGATOR_EMAIL", "investigator@tnpolice-demo.local")
os.environ.setdefault("SEED_INVESTIGATOR_PASSWORD", "ChangeMe!Inv2026")
os.environ.setdefault("SEED_ANALYST_EMAIL", "analyst@tnpolice-demo.local")
os.environ.setdefault("SEED_ANALYST_PASSWORD", "ChangeMe!Analyst2026")
os.environ.setdefault("SEED_AUDITOR_EMAIL", "auditor@tnpolice-demo.local")
os.environ.setdefault("SEED_AUDITOR_PASSWORD", "ChangeMe!Auditor2026")

from app.config import get_settings
from app.database import Base, engine
import app.models  # noqa: F401
from app.main import _seed_initial_users, app as fastapi_app
from app.redis_client import set_redis_client


async def _bootstrap() -> None:
    get_settings.cache_clear()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await _seed_initial_users()
    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    set_redis_client(fake_redis)


if __name__ == "__main__":
    print("[LOCAL DEV] Starting FastAPI with SQLite (local_dev.db) + FakeRedis...")
    print("[LOCAL DEV] OpenAPI docs: http://127.0.0.1:8000/docs")
    asyncio.run(_bootstrap())
    uvicorn.run(fastapi_app, host="127.0.0.1", port=8000)
