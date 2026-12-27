import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class CaseCreate(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(default="")
    fraud_category: str = Field(default="unclassified", max_length=100)


class ApprovalCreate(BaseModel):
    objective: str = Field(min_length=10)
    scope_summary: str = Field(min_length=10)
    approved_account_ids: list[str] = Field(min_length=1)
    approved_target_identifiers: list[str] = Field(default_factory=list)


class ApprovalDecision(BaseModel):
    decision: str = Field(pattern="^(approved|rejected|revoked)$")
    decision_notes: str = Field(default="")


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_id: uuid.UUID
    objective: str
    scope_summary: str
    approved_account_ids: list[str]
    approved_target_identifiers: list[str]
    status: str
    requested_by: uuid.UUID
    decided_by: Optional[uuid.UUID]
    decision_notes: Optional[str]
    decided_at: Optional[datetime]
    created_at: datetime


class CaseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    case_number: str
    title: str
    description: str
    fraud_category: str
    status: str
    control_mode: str
    created_by: uuid.UUID
    created_at: datetime
    updated_at: datetime
    approvals: list[ApprovalResponse] = Field(default_factory=list)


class ControlActionRequest(BaseModel):
    mode: str = Field(pattern="^(auto|paused|human_takeover|killed)$")
    reason: str = Field(default="")


class KillSwitchRequest(BaseModel):
    active: bool
    reason: str = Field(default="")


class ConnectorStatusResponse(BaseModel):
    platform: str
    display_name: str
    status: str  # live | restricted | pending_approval | error | disconnected
    status_reason: str
    is_simulator: bool = False
    is_configured: bool = False
    restrictions: list[str] = Field(default_factory=list)
    phase: int


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    actor_id: Optional[uuid.UUID]
    actor_role: str
    action: str
    entity_type: str
    entity_id: str
    payload_json: dict[str, Any]
    prev_hash: str
    entry_hash: str


class AuditVerifyResponse(BaseModel):
    valid: bool
    total_entries: int
    broken_at_id: Optional[int] = None
    reason: Optional[str] = None
