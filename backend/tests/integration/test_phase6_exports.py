import hashlib
from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import ExportRecord
from app.models.auth import User
from app.models.case import Case, CaseStatus, ControlMode
from app.models.connector import ConnectorStatus, PlatformAccount
from app.models.correlation import Indicator
from app.models.evidence import Conversation, EvidenceMessage


@pytest.mark.asyncio
async def test_phase6_profile_and_hashed_exports(client: AsyncClient, db_session: AsyncSession):
    inv = (await db_session.execute(select(User).where(User.email == "investigator@test.local"))).scalar_one()

    case = Case(
        case_number="TN-HP-2026-0600",
        title="Export Hashing Verification Case",
        description="PDF/CSV/XLSX export hash check",
        fraud_category="upi_fraud",
        status=CaseStatus.ACTIVE.value,
        control_mode=ControlMode.PAUSED.value,
        created_by=inv.id,
    )
    db_session.add(case)
    await db_session.flush()

    acct = PlatformAccount(
        case_id=case.id, platform="telegram", label="tg_exp", status=ConnectorStatus.LIVE.value
    )
    db_session.add(acct)
    await db_session.flush()

    conv = Conversation(
        case_id=case.id,
        platform_account_id=acct.id,
        platform="telegram",
        external_thread_id="exp_1",
        target_identifier="@exp_suspect",
    )
    db_session.add(conv)
    await db_session.flush()

    msg = EvidenceMessage(
        conversation_id=conv.id,
        direction="inbound",
        sender_role="suspect",
        sender_external_id="@exp_suspect",
        body_text="Send payment to export.demo@okaxis",
        message_sha256="c" * 64,
        received_or_sent_at=datetime.now(timezone.utc),
    )
    db_session.add(msg)
    await db_session.flush()

    db_session.add(
        Indicator(
            case_id=case.id,
            conversation_id=conv.id,
            evidence_message_id=msg.id,
            indicator_type="upi_id",
            raw_value="export.demo@okaxis",
            normalized_value="export.demo@okaxis",
            evidence_tag="observed",
            extraction_method="regex+validator",
            is_valid_format=True,
            confidence=0.95,
        )
    )
    await db_session.commit()

    login_res = await client.post(
        "/api/auth/login",
        json={"email": "investigator@test.local", "password": "InvPass!123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # Generate profile
    prof_res = await client.post(f"/api/profiles/{case.id}/generate", headers=headers)
    assert prof_res.status_code == 201
    assert len(prof_res.json()["evidence_refs"]) == 1

    # Export PDF, CSV, and XLSX and verify SHA-256 matches downloaded bytes
    for fmt in ("pdf", "csv", "xlsx"):
        exp_res = await client.post(f"/api/exports/{case.id}?fmt={fmt}", headers=headers)
        assert exp_res.status_code == 200
        actual_hash = hashlib.sha256(exp_res.content).hexdigest()
        assert exp_res.headers["X-Export-SHA256"] == actual_hash
        assert "X-Export-Timestamp" in exp_res.headers

    records = (await db_session.execute(select(ExportRecord))).scalars().all()
    assert len(records) == 3
