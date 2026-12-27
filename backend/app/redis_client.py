import json
from typing import Any, Optional

import redis.asyncio as aioredis

from app.config import get_settings

GLOBAL_KILL_SWITCH_KEY = "control:global_kill_switch"
CASE_MODE_KEY_TEMPLATE = "control:case:{case_id}:mode"
EVENTS_CHANNEL = "honeypot:events"

_redis_client: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    global _redis_client
    if _redis_client is None:
        settings = get_settings()
        _redis_client = aioredis.from_url(settings.redis_url, decode_responses=True)
    return _redis_client


def set_redis_client(client: Optional[aioredis.Redis]) -> None:
    """Allows tests to inject fakeredis or reset the singleton cleanly."""
    global _redis_client
    _redis_client = client


async def close_redis() -> None:
    global _redis_client
    if _redis_client is not None:
        await _redis_client.aclose()
        _redis_client = None


async def is_global_kill_switch_active(r: aioredis.Redis) -> bool:
    val = await r.get(GLOBAL_KILL_SWITCH_KEY)
    return val == "1"


async def set_global_kill_switch(r: aioredis.Redis, active: bool) -> None:
    await r.set(GLOBAL_KILL_SWITCH_KEY, "1" if active else "0")


async def get_case_control_mode(r: aioredis.Redis, case_id: str) -> Optional[str]:
    return await r.get(CASE_MODE_KEY_TEMPLATE.format(case_id=case_id))


async def set_case_control_mode(r: aioredis.Redis, case_id: str, mode: str) -> None:
    await r.set(CASE_MODE_KEY_TEMPLATE.format(case_id=case_id), mode)


async def publish_event(r: aioredis.Redis, event_type: str, data: dict[str, Any]) -> None:
    payload = json.dumps({"type": event_type, "data": data}, default=str)
    await r.publish(EVENTS_CHANNEL, payload)
