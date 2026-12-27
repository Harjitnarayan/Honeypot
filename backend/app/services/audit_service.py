from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog
from app.security.hashing import GENESIS_HASH, compute_audit_entry_hash


def _canonical_entry_payload(
    timestamp: datetime,
    actor_id: Optional[UUID],
    actor_role: str,
    action: str,
    entity_type: str,
    entity_id: str,
    payload_json: dict[str, Any],
) -> dict[str, Any]:
    # Normalize timestamp to UTC ISO string for cross-DB (Postgres/SQLite) hash stability
    ts_utc = timestamp.astimezone(timezone.utc) if timestamp.tzinfo else timestamp.replace(tzinfo=timezone.utc)
    return {
        "timestamp": ts_utc.isoformat(),
        "actor_id": str(actor_id) if actor_id else None,
        "actor_role": actor_role,
        "action": action,
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "payload_json": payload_json,
    }


async def append_audit_log(
    db: AsyncSession,
    *,
    action: str,
    entity_type: str,
    entity_id: str = "",
    payload_json: Optional[dict[str, Any]] = None,
    actor_id: Optional[UUID] = None,
    actor_role: str = "system",
) -> AuditLog:
    """Append an immutable, SHA-256 hash-chained entry to audit_logs."""
    payload = payload_json or {}
    now = datetime.now(timezone.utc)

    latest_res = await db.execute(select(AuditLog).order_by(desc(AuditLog.id)).limit(1))
    latest = latest_res.scalar_one_or_none()
    prev_hash = latest.entry_hash if latest is not None else GENESIS_HASH

    entry_data = _canonical_entry_payload(
        timestamp=now,
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        payload_json=payload,
    )
    entry_hash = compute_audit_entry_hash(prev_hash, entry_data)

    record = AuditLog(
        timestamp=now,
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        payload_json=payload,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
    )
    db.add(record)
    await db.flush()
    return record


async def verify_audit_chain(db: AsyncSession) -> dict[str, Any]:
    """Recompute every entry hash from genesis and verify chain continuity."""
    res = await db.execute(select(AuditLog).order_by(AuditLog.id.asc()))
    rows = res.scalars().all()

    expected_prev = GENESIS_HASH
    for row in rows:
        if row.prev_hash != expected_prev:
            return {
                "valid": False,
                "total_entries": len(rows),
                "broken_at_id": row.id,
                "reason": "prev_hash mismatch (missing or reordered entry)",
            }
        entry_data = _canonical_entry_payload(
            timestamp=row.timestamp,
            actor_id=row.actor_id,
            actor_role=row.actor_role,
            action=row.action,
            entity_type=row.entity_type,
            entity_id=row.entity_id,
            payload_json=row.payload_json or {},
        )
        recomputed = compute_audit_entry_hash(row.prev_hash, entry_data)
        if row.entry_hash != recomputed:
            return {
                "valid": False,
                "total_entries": len(rows),
                "broken_at_id": row.id,
                "reason": "entry_hash mismatch (entry payload was tampered with)",
            }
        expected_prev = row.entry_hash

    return {
        "valid": True,
        "total_entries": len(rows),
        "broken_at_id": None,
        "reason": None,
    }
