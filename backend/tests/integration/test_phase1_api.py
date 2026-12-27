import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_phase1_case_approval_kill_switch_and_audit_chain(
    client: AsyncClient, db_session: AsyncSession
):
    inv_token = await _login(client, "investigator@test.local", "InvPass!123")
    analyst_token = await _login(client, "analyst@test.local", "AnalystPass!123")
    auditor_token = await _login(client, "auditor@test.local", "AuditorPass!123")

    inv_headers = {"Authorization": f"Bearer {inv_token}"}
    analyst_headers = {"Authorization": f"Bearer {analyst_token}"}
    auditor_headers = {"Authorization": f"Bearer {auditor_token}"}

    # 1. RBAC: Analyst cannot create a case or view audit logs
    denied_case = await client.post(
        "/api/cases",
        json={"title": "Unauthorized Case", "description": "Should fail"},
        headers=analyst_headers,
    )
    assert denied_case.status_code == 403

    denied_audit = await client.get("/api/audit", headers=analyst_headers)
    assert denied_audit.status_code == 403

    # 2. Investigator creates a case
    create_res = await client.post(
        "/api/cases",
        json={
            "title": "UPI Fake Marketplace Probe",
            "description": "Consenting test account investigation",
            "fraud_category": "upi_fraud",
        },
        headers=inv_headers,
    )
    assert create_res.status_code == 201
    case_id = create_res.json()["id"]
    assert create_res.json()["case_number"].startswith("TN-HP-")

    # 3. Safety rule: Cannot switch to auto mode before investigator approval
    blocked_auto = await client.post(
        f"/api/controls/cases/{case_id}/mode",
        json={"mode": "auto", "reason": "Premature start"},
        headers=inv_headers,
    )
    assert blocked_auto.status_code == 403

    # 4. Request & approve scope
    req_res = await client.post(
        f"/api/cases/{case_id}/approvals",
        json={
            "objective": "Collect UPI IDs and payment instructions from consenting test chat.",
            "scope_summary": "Telegram test bot only, max 10 replies, no payment actions.",
            "approved_account_ids": ["tg_test_bot_01"],
            "approved_target_identifiers": ["@consenting_test_user"],
        },
        headers=inv_headers,
    )
    assert req_res.status_code == 201
    approval_id = req_res.json()["id"]

    dec_res = await client.post(
        f"/api/cases/{case_id}/approvals/{approval_id}/decide",
        json={"decision": "approved", "decision_notes": "Scope verified for hackathon demo."},
        headers=inv_headers,
    )
    assert dec_res.status_code == 200
    assert dec_res.json()["status"] == "approved"

    # 5. Now auto mode is allowed
    auto_res = await client.post(
        f"/api/controls/cases/{case_id}/mode",
        json={"mode": "auto", "reason": "Approved start"},
        headers=inv_headers,
    )
    assert auto_res.status_code == 200
    assert auto_res.json()["control_mode"] == "auto"

    # 6. Global kill switch immediately kills active case & blocks resuming auto
    kill_res = await client.post(
        "/api/controls/kill-switch",
        json={"active": True, "reason": "Emergency test stop"},
        headers=inv_headers,
    )
    assert kill_res.status_code == 200
    assert kill_res.json()["global_kill_switch"] is True

    case_after_kill = await client.get(f"/api/cases/{case_id}", headers=inv_headers)
    assert case_after_kill.json()["status"] == "killed"
    assert case_after_kill.json()["control_mode"] == "killed"

    blocked_after_kill = await client.post(
        f"/api/controls/cases/{case_id}/mode",
        json={"mode": "auto", "reason": "Should be blocked"},
        headers=inv_headers,
    )
    assert blocked_after_kill.status_code == 409

    # 7. Connectors registry reports honest statuses (no faked live external APIs)
    conn_res = await client.get("/api/connectors", headers=inv_headers)
    assert conn_res.status_code == 200
    by_platform = {c["platform"]: c for c in conn_res.json()}
    assert by_platform["telegram"]["status"] == "pending_approval"
    assert by_platform["whatsapp"]["status"] == "pending_approval"
    assert by_platform["web"]["is_simulator"] is True
    assert by_platform["messenger"]["status"] == "restricted"
    assert by_platform["instagram"]["status"] == "restricted"
    assert by_platform["x"]["status"] == "restricted"

    # 8. Auditor verifies intact hash-chained audit log
    verify_ok = await client.get("/api/audit/verify", headers=auditor_headers)
    assert verify_ok.status_code == 200
    assert verify_ok.json()["valid"] is True
    assert verify_ok.json()["total_entries"] >= 6

    # 9. Tampering directly with DB row is detected by chain verifier
    await db_session.execute(
        text("UPDATE audit_logs SET action = 'TAMPERED_ACTION' WHERE id = 1")
    )
    await db_session.commit()

    verify_broken = await client.get("/api/audit/verify", headers=auditor_headers)
    assert verify_broken.status_code == 200
    assert verify_broken.json()["valid"] is False
    assert verify_broken.json()["broken_at_id"] == 1
