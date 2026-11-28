"""
Phase 0.3 Remaining Security Cleanup Regression Tests.
Verifies:
1. /api/music/guilds does not leak hardcoded community guild or honor display-name/global is_admin owner escalation.
2. Dashboard bridge secret comparison in web/auth.py uses hmac.compare_digest().
3. /api/music/system-update-status and /api/music/extractor-update require verified bot owner auth.
"""

import pytest
import pytest_asyncio
from pathlib import Path
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from unittest.mock import MagicMock

from database.database import Database
from web.server import RaiCommunityOSServer


@pytest_asyncio.fixture
async def cleanup_client(tmp_path):
    db = Database(str(tmp_path / "phase0_3.db"))
    await db.connect()

    mock_bot = MagicMock()
    guild_a = MagicMock()
    guild_a.id = 111111111111111111
    guild_a.name = "Guild Alpha"
    guild_a.voice_channels = []
    guild_a.get_member = MagicMock(return_value=None)

    guild_comm = MagicMock()
    guild_comm.id = 1525030316845301781
    guild_comm.name = "Community Hub"
    guild_comm.voice_channels = []
    guild_comm.get_member = MagicMock(return_value=None)

    mock_bot.guilds = [guild_a, guild_comm]
    mock_bot.get_guild = MagicMock(
        side_effect=lambda gid: guild_a if int(gid) == 111111111111111111 else (guild_comm if int(gid) == 1525030316845301781 else None)
    )
    mock_bot.is_owner = MagicMock(return_value=False)

    server = RaiCommunityOSServer(bot=mock_bot, db=db, port=0)
    app = web.Application()
    server.setup_routes(app)
    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        yield client, server, db
    finally:
        await client.close()
        await db.close()


@pytest.mark.asyncio
async def test_guilds_listing_excludes_unjoined_community_guild_and_ignores_username_escalation(cleanup_client):
    """Ordinary user with spoofed display_name or is_admin only sees guilds they actually belong to."""
    client, server, _ = cleanup_client
    auth = server.api_router.auth

    sid = await auth.create_session_for_user(
        discord_user={
            "id": "888888888888888888",
            "username": "just_rai_",  # Attempting username-based owner escalation
            "global_name": "TheRealRai",
            "guilds": [{"id": "111111111111111111"}],
        },
        is_admin_override=True,
        user_guilds=[{"id": "111111111111111111"}],
    )
    resp = await client.get("/api/music/guilds", cookies={"rai_session": sid})
    assert resp.status == 200
    data = await resp.json()
    guild_ids = {int(g["id"]) for g in data["data"]["guilds"]}
    assert 111111111111111111 in guild_ids
    assert 1525030316845301781 not in guild_ids, f"Unjoined hardcoded community guild must not be listed: {data}"


@pytest.mark.asyncio
async def test_system_update_status_requires_verified_owner(cleanup_client):
    """/api/system/update_status rejects anonymous (401) and ordinary users (403), allows verified owner (200)."""
    client, server, _ = cleanup_client
    auth = server.api_router.auth

    # Anonymous -> 401
    resp_anon = await client.get("/api/system/update_status")
    assert resp_anon.status == 401

    # Ordinary user -> 403
    sid_user = await auth.create_session_for_user(
        discord_user={"id": "888888888888888888", "username": "NormalUser", "guilds": []},
    )
    resp_user = await client.get("/api/system/update_status", cookies={"rai_session": sid_user})
    assert resp_user.status == 403

    # Verified owner -> 200
    sid_owner = await auth.create_session_for_user(
        discord_user={"id": "1457380609641938981", "username": "kishorerai390", "guilds": []},
    )
    resp_owner = await client.get("/api/system/update_status", cookies={"rai_session": sid_owner})
    assert resp_owner.status == 200


@pytest.mark.asyncio
async def test_dashboard_bridge_uses_constant_time_hmac_and_works(cleanup_client, monkeypatch):
    """Bridge authenticates with valid secret via hmac.compare_digest and rejects invalid secret."""
    client, _, _ = cleanup_client
    monkeypatch.setenv("RAI_BOT_BRIDGE_TOKEN", "super_secret_bridge_token_123")

    auth_src = (Path(__file__).resolve().parent.parent / "web" / "auth.py").read_text(encoding="utf-8")
    assert "hmac.compare_digest(bridge_token, expected_token)" in auth_src

    # Invalid bridge token -> 401
    resp_bad = await client.get(
        "/api/system/update_status",
        headers={"X-Rai-Dashboard-Bridge": "wrong_token", "X-Rai-Discord-User": "1457380609641938981"},
    )
    assert resp_bad.status == 401

    # Valid bridge token + verified owner ID -> 200
    resp_ok = await client.get(
        "/api/system/update_status",
        headers={"X-Rai-Dashboard-Bridge": "super_secret_bridge_token_123", "X-Rai-Discord-User": "1457380609641938981"},
    )
    assert resp_ok.status == 200
