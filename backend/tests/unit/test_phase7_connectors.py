import pytest

from app.connectors.instagram import InstagramConnector
from app.connectors.messenger import MessengerConnector
from app.connectors.x_twitter import XTwitterConnector


@pytest.mark.asyncio
async def test_phase7_connectors_report_honest_restricted_status_without_credentials():
    messenger = MessengerConnector(page_access_token="")
    instagram = InstagramConnector(access_token="")
    x_conn = XTwitterConnector(user_access_token="")

    m_status = await messenger.status()
    i_status = await instagram.status()
    x_status = await x_conn.status()

    assert m_status.status == "restricted"
    assert i_status.status == "restricted"
    assert x_status.status == "restricted"

    assert len(messenger.restrictions()) >= 3
    assert len(instagram.restrictions()) >= 3
    assert len(x_conn.restrictions()) >= 3
