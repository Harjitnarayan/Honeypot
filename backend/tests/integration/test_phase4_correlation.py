from datetime import datetime, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.correlation import run_correlation_scan
from app.models.auth import User
from app.models.case import Case, CaseStatus, ControlMode
from app.models.connector import ConnectorStatus, PlatformAccount
from app.models.correlation import AccountLinkCandidate, Indicator
from app.models.evidence import Conversation, EvidenceMessage


@pytest.mark.asyncio
async def test_same_upi_id_matched_across_telegram_and_whatsapp_never_auto_merged(
    client: AsyncClient, db_session: AsyncSession
):
    inv = (await db_session.execute(select(User).where(User.email == "investigator@test.local"))).scalar_one()

    case = Case(
        case_number="TN-HP-2026-0300",
        title="Cross-Platform UPI Match Demo",
        description="Same UPI ID across Telegram and WhatsApp",
        fraud_category="upi_fraud",
        status=CaseStatus.ACTIVE.value,
        control_mode=ControlMode.PAUSED.value,
        created_by=inv.id,
    )
    db_session.add(case)
    await db_session.flush()

    tg_acct = PlatformAccount(
        case_id=case.id, platform="telegram", label="tg_bot", status=ConnectorStatus.LIVE.value
    )
    wa_acct = PlatformAccount(
        case_id=case.id, platform="whatsapp", label="wa_num", status=ConnectorStatus.LIVE.value
    )
    db_session.add_all([tg_acct, wa_acct])
    await db_session.flush()

    conv_tg = Conversation(
        case_id=case.id,
        platform_account_id=tg_acct.id,
        platform="telegram",
        external_thread_id="tg_1",
        target_identifier="@tg_suspect",
    )
    conv_wa = Conversation(
        case_id=case.id,
        platform_account_id=wa_acct.id,
        platform="whatsapp",
        external_thread_id="wa_1",
        target_identifier="919888877777",
    )
    db_session.add_all([conv_tg, conv_wa])
    await db_session.flush()

    msg_tg = EvidenceMessage(
        conversation_id=conv_tg.id,
        direction="inbound",
        sender_role="suspect",
        sender_external_id="@tg_suspect",
        body_text="Pay fast to demo.ring@okaxis",
        message_sha256="a" * 64,
        received_or_sent_at=datetime.now(timezone.utc),
    )
    msg_wa = EvidenceMessage(
        conversation_id=conv_wa.id,
        direction="inbound",
        sender_role="suspect",
        sender_external_id="919888877777",
        body_text="Use UPI demo.ring@okaxis",
        message_sha256="b" * 64,
        received_or_sent_at=datetime.now(timezone.utc),
    )
    db_session.add_all([msg_tg, msg_wa])
    await db_session.flush()

    db_session.add_all(
        [
            Indicator(
                case_id=case.id,
                conversation_id=conv_tg.id,
                evidence_message_id=msg_tg.id,
                indicator_type="upi_id",
                raw_value="demo.ring@okaxis",
                normalized_value="demo.ring@okaxis",
                evidence_tag="observed",
                extraction_method="regex+validator",
                is_valid_format=True,
                confidence=0.95,
            ),
            Indicator(
                case_id=case.id,
                conversation_id=conv_wa.id,
                evidence_message_id=msg_wa.id,
                indicator_type="upi_id",
                raw_value="demo.ring@okaxis",
                normalized_value="demo.ring@okaxis",
                evidence_tag="observed",
                extraction_method="regex+validator",
                is_valid_format=True,
                confidence=0.95,
            ),
        ]
    )
    await db_session.commit()

    scan = await run_correlation_scan(db_session)
    assert scan["exact_matches"] == 1
    assert scan["new_link_candidates"] == 1

    cand = (await db_session.execute(select(AccountLinkCandidate))).scalar_one()
    assert cand.status == "pending"  # Never auto-merged!

    # Approve via API
    login_res = await client.post(
        "/api/auth/login",
        json={"email": "investigator@test.local", "password": "InvPass!123"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}
    dec_res = await client.post(
        f"/api/correlations/links/{cand.id}/decide",
        json={"decision": "approved", "review_notes": "Confirmed shared UPI handle."},
        headers=headers,
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == "approved"
