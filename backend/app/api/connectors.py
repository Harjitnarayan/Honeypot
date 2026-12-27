from fastapi import APIRouter, Depends

from app.connectors.registry import get_connector_registry_status
from app.models.auth import User
from app.schemas import ConnectorStatusResponse
from app.security.rbac import get_current_user

router = APIRouter(prefix="/api/connectors", tags=["connectors"])


@router.get("", response_model=list[ConnectorStatusResponse])
async def list_connectors(
    current_user: User = Depends(get_current_user),
) -> list[ConnectorStatusResponse]:
    return get_connector_registry_status()
