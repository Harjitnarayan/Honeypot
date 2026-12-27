from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.api import (
    audit,
    auth,
    cases,
    connectors,
    controls,
    conversations,
    correlations,
    profiles_exports,
    webhooks,
    ws,
)
from app.config import get_settings
from app.database import AsyncSessionLocal
from app.models.auth import User, UserRole
from app.redis_client import close_redis
from app.security.auth import hash_password
from app.services.audit_service import append_audit_log


async def _seed_initial_users() -> None:
    settings = get_settings()
    seed_specs = [
        (settings.seed_admin_email, settings.seed_admin_password, settings.seed_admin_name, UserRole.ADMIN.value),
        (settings.seed_investigator_email, settings.seed_investigator_password, "Case Investigator", UserRole.INVESTIGATOR.value),
        (settings.seed_analyst_email, settings.seed_analyst_password, "Threat Analyst", UserRole.ANALYST.value),
        (settings.seed_auditor_email, settings.seed_auditor_password, "Compliance Auditor", UserRole.AUDITOR.value),
    ]
    async with AsyncSessionLocal() as db:
        created_any = False
        for email, password, full_name, role in seed_specs:
            if not email or not password:
                continue
            normalized_email = email.strip().lower()
            res = await db.execute(select(User).where(User.email == normalized_email))
            if res.scalar_one_or_none() is None:
                user = User(
                    email=normalized_email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    role=role,
                    is_active=True,
                )
                db.add(user)
                await db.flush()
                await append_audit_log(
                    db,
                    action="USER_SEEDED",
                    entity_type="user",
                    entity_id=str(user.id),
                    payload_json={"email": normalized_email, "role": role},
                    actor_role="system",
                )
                created_any = True
        if created_any:
            await db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await _seed_initial_users()
    except Exception:
        # Allow app to start cleanly if DB migrations haven't been run yet in dev
        pass
    yield
    await close_redis()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="TN Police Hackathon 2026 - Agentic AI Interactive Honeypot API (Phase 1)",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router)
    app.include_router(cases.router)
    app.include_router(controls.router)
    app.include_router(connectors.router)
    app.include_router(conversations.router)
    app.include_router(correlations.router)
    app.include_router(profiles_exports.profiles_router)
    app.include_router(profiles_exports.exports_router)
    app.include_router(webhooks.router)
    app.include_router(audit.router)
    app.include_router(ws.router)

    @app.get("/health", tags=["health"])
    async def health() -> dict:
        return {"status": "ok", "phase": 1, "app": settings.app_name}

    return app


app = create_app()
