from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.auth import User
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security.auth import create_access_token, verify_password
from app.security.rbac import get_current_user
from app.services.audit_service import append_audit_log

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    res = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = res.scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        await append_audit_log(
            db,
            action="LOGIN_FAILED",
            entity_type="user",
            entity_id=payload.email.lower(),
            payload_json={"email": payload.email.lower()},
            actor_role="anonymous",
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    token = create_access_token(subject=str(user.id), role=user.role, email=user.email)
    await append_audit_log(
        db,
        action="LOGIN_SUCCESS",
        entity_type="user",
        entity_id=str(user.id),
        payload_json={"email": user.email},
        actor_id=user.id,
        actor_role=user.role,
    )
    await db.commit()

    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user),
    )


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)
