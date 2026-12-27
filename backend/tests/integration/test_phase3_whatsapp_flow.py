import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any

import fakeredis.aioredis
import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors.whatsapp import WhatsAppConnector, verify_meta_webhook_signature
from app.llm.base import LLMProvider
from app.models.auth import User
from app.models.case import ApprovalStatus, Case, CaseStatus, ControlMode, EngagementApproval
from app.models.connector import ConnectorStatus, PlatformAccount
from app.redis_client import set_case_control_mode
from app.services.conversation_service import handle_inbound_message


class FakeLLM(LLMProvider):
    provider_name = "fake"
    model_name = "fake-wa-model"

    async def generate_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
        return "Which merchant name shows on your UPI handle?"

    async def generate_json(
        self, system_prompt: str, user_prompt: str, temperature: float = 0.2
    ) -> dict[str, Any]:
        return {
            "reply_text": "Which merchant name shows on your UPI handle?",
            "confidence": 0.9,
            "intent_summary": "clarify payment handle",
            "escalated": False,
            "escalation_reason": "",
        }


def test_whatsapp_signature_verification():
    secret = "test_meta_app_secret"
    raw = b'{"object":"whatsapp_business_account","entry":[]}'
    digest = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    assert verify_meta_webhook_signature(raw, f"sha256={digest}", secret) is True
    assert verify_meta_webhook_signature(raw, "sha256=deadbeef", secret) is False
    assert verify_meta_webhook_signature(b"{}", f"sha256={digest}", secret) is False


@pytest.mark.asyncio
async def test_whatsapp_webhook_get_verification(client: AsyncClient, monkeypatch):
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "whatsapp_verify_token", "verify-me-2026")

    ok = await client.get(
        "/api/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.challenge": "challenge_98765",
            "hub.verify_token": "verify-me-2026",
        },
    )
    assert ok.status_code == 200
    assert ok.text == "challenge_98765"

    bad = await client.get(
        "/api/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.challenge": "challenge_98765",
            "hub.verify_token": "wrong",
        },
    )
    assert bad.status_code == 403


@pytest.mark.asyncio
async def test_whatsapp_connector_receive_and_send(db_session: AsyncSession):
    inv = (await db_session.execute(select(User).where(User.email == "investigator@test.local"))).scalar_one()
    case = Case(
        case_number="TN-HP-2026-0200",
        title="WhatsApp Phase 3 Test",
        description="Test WA Cloud API",
        fraud_category="upi_fraud",
        status=CaseStatus.ACTIVE.value,
        control_mode=ControlMode.AUTO.value,
        created_by=inv.id,
    )
    db_session.add(case)
    await db_session.flush()

    db_session.add(
        EngagementApproval(
            case_id=case.id,
            objective="Verify payment handle on test WhatsApp number.",
            scope_summary="Sandbox test number only.",
            approved_account_ids=["wa_test_num_01"],
            approved_target_identifiers=["919999900001"],
            status=ApprovalStatus.APPROVED.value,
            requested_by=inv.id,
            decided_by=inv.id,
            decided_at=datetime.now(timezone.utc),
        )
    )
    account = PlatformAccount(
        case_id=case.id,
        platform="whatsapp",
        label="wa_test_num_01",
        external_account_id="wa_test_num_01",
        is_test_account=True,
        status=ConnectorStatus.LIVE.value,
    )
    db_session.add(account)
    await db_session.commit()

    sent_payloads: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/messages"):
            body = json.loads(request.content.decode("utf-8"))
            sent_payloads.append(body)
            return httpx.Response(200, json={"messages": [{"id": "wamid.HBgM123"}]})
        return httpx.Response(404, json={"error": {"message": "not mocked"}})

    connector = WhatsAppConnector(
        access_token="EAA_TEST",
        phone_number_id="wa_test_num_01",
        transport=httpx.MockTransport(handler),
    )
    webhook_payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {
                                    "from": "919999900001",
                                    "id": "wamid.IN01",
                                    "timestamp": "1700000500",
                                    "type": "text",
                                    "text": {"body": "Pay deposit to demo.fraud@okaxis"},
                                }
                            ]
                        }
                    }
                ]
            }
        ],
    }
    inbound = await connector.receive(webhook_payload)
    assert len(inbound) == 1
    assert inbound[0].body_text == "Pay deposit to demo.fraud@okaxis"

    fake_redis = fakeredis.aioredis.FakeRedis(decode_responses=True)
    await set_case_control_mode(fake_redis, str(case.id), ControlMode.AUTO.value)

    res = await handle_inbound_message(
        db_session,
        fake_redis,
        case_id=case.id,
        account=account,
        normalized=inbound[0],
        llm=FakeLLM(),
        connector=connector,
    )
    assert res["outbound_status"] == "sent"
    assert len(sent_payloads) == 1
    assert sent_payloads[0]["to"] == "919999900001"
    await fake_redis.aclose()
