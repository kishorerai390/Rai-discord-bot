"""
Phase 0.2 Music API Authorization & Cross-Server Isolation Regression Tests.
"""

import pytest
import pytest_asyncio
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from unittest.mock import MagicMock

from database.database import Database
from web.server import RaiCommunityOSServer


@pytest_asyncio.fixture
async def music_api_client(tmp_path):
    db = Database(str(tmp_path / "phase0_2.db"))
    await db.connect()

    # Build a mock bot with two independent guilds: Guild A (111111111111111111) and Guild B (222222222222222222)
    mock_bot = MagicMock()
    guild_a = MagicMock()
    guild_a.id = 111111111111111111
    guild_a.name = "Guild Alpha"
    guild_a.voice_channels = []
    guild_a.get_member = MagicMock(return_value=None)

    guild_b = MagicMock()
    guild_b.id = 222222222222222222
    guild_b.name = "Guild Beta"
    guild_b.voice_channels = []
    guild_b.get_member = MagicMock(return_value=None)

    mock_bot.guilds = [guild_a, guild_b]
    mock_bot.get_guild = MagicMock(side_effect=lambda gid: guild_a if int(gid) == 111111111111111111 else (guild_b if int(gid) == 222222222222222222 else None))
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
async def test_anonymous_requests_rejected_across_mutating_and_guild_endpoints(music_api_client):
    """Anonymous callers must receive 401 on all protected music endpoints (including sleep-timer)."""
    client, _, _ = music_api_client
    gid = 111111111111111111

    post_endpoints = [
        ("/api/music/sleep-timer", {"guild_id": gid, "minutes": 15}),
        ("/api/music/guild-settings/247", {"guild_id": gid, "enabled": True}),
        ("/api/music/autodj/settings", {"guild_id": gid, "enabled": True}),
        ("/api/music/history/clear", {"guild_id": gid}),
        ("/api/music/control", {"guild_id": gid, "action": "PAUSE"}),
        ("/api/music/enqueue", {"guild_id": gid, "query": "test"}),
        ("/api/music/reaction", {"guild_id": gid, "emoji": "🔥"}),
    ]
    for path, payload in post_endpoints:
        resp = await client.post(path, json=payload)
        assert resp.status == 401, f"Expected 401 for anonymous POST {path}, got {resp.status}"

    get_endpoints = [
        f"/api/music/sleep-timer?guild_id={gid}",
        f"/api/music/session?guild_id={gid}",
        f"/api/music/queue?guild_id={gid}",
        f"/api/music/history?guild_id={gid}",
        f"/api/music/analytics?guild_id={gid}",
        f"/api/music/autodj?guild_id={gid}",
        f"/api/music/voice-channels?guild_id={gid}",
    ]
    for path in get_endpoints:
        resp = await client.get(path)
        assert resp.status == 401, f"Expected 401 for anonymous GET {path}, got {resp.status}"


@pytest.mark.asyncio
async def test_spoofed_headers_and_guest_tokens_rejected(music_api_client):
    """Spoofed X-Owner-Id / X-Discord-User-Id headers and guest_listener_ tokens must be rejected."""
    client, server, _ = music_api_client
    gid = 111111111111111111

    # Seed an owner session in _memory_sessions to ensure invalid Authorization doesn't steal it
    await server.api_router.auth.create_session_for_user(
        discord_user={"id": "1457380609641938981", "username": "kishorerai390", "guilds": []},
    )

    spoof_headers = {
        "X-Owner-Id": "1457380609641938981",
        "X-Discord-User-Id": "1457380609641938981",
        "X-Rai-Discord-User": "1457380609641938981",
        "Authorization": "Bearer invalid_or_revoked_token",
    }
    resp = await client.post("/api/music/sleep-timer", json={"guild_id": gid, "minutes": 10}, headers=spoof_headers)
    assert resp.status == 401

    guest_headers = {"Authorization": "Bearer guest_listener_bypass_attempt"}
    resp_guest = await client.post("/api/music/sleep-timer", json={"guild_id": gid, "minutes": 10}, headers=guest_headers)
    assert resp_guest.status == 401

    # Extractor update must reject unauthenticated/spoofed owner headers
    resp_ext = await client.post("/api/music/extractor-update", headers=spoof_headers)
    assert resp_ext.status in (401, 403)


@pytest.mark.asyncio
async def test_cross_server_isolation_even_for_guild_admin_and_community_guild(music_api_client):
    """A user who is admin in Guild A must receive 403 when accessing Guild B or hardcoded community guild."""
    client, server, _ = music_api_client
    auth = server.api_router.auth

    # User is admin in Guild A (111111111111111111), NOT a member of Guild B (222222222222222222) or 1525030316845301781
    sid = await auth.create_session_for_user(
        discord_user={"id": "777777777777777777", "username": "GuildAAdmin", "guilds": [{"id": "111111111111111111"}]},
        is_admin_override=True,
        user_guilds=[{"id": "111111111111111111"}],
    )
    cookies = {"rai_session": sid}

    # Allowed on Guild A
    resp_a = await client.post("/api/music/sleep-timer", json={"guild_id": 111111111111111111, "minutes": 10}, cookies=cookies)
    assert resp_a.status == 200

    # Forbidden (403) on Guild B
    resp_b = await client.post("/api/music/sleep-timer", json={"guild_id": 222222222222222222, "minutes": 10}, cookies=cookies)
    assert resp_b.status == 403

    # Forbidden (403) on previously hardcoded community guild
    resp_comm = await client.post("/api/music/sleep-timer", json={"guild_id": 1525030316845301781, "minutes": 10}, cookies=cookies)
    assert resp_comm.status == 403

    # Forbidden (403) on Guild B voice channels (no cross-guild fallback)
    resp_vc = await client.get("/api/music/voice-channels?guild_id=222222222222222222", cookies=cookies)
    assert resp_vc.status == 403

    # Ordinary user / Guild A admin rejected from owner-only extractor-update (403)
    resp_ext = await client.post("/api/music/extractor-update", cookies=cookies)
    assert resp_ext.status == 403


@pytest.mark.asyncio
async def test_invalid_guild_id_and_unsupported_http_methods(music_api_client):
    """Invalid guild IDs return 400 and unsupported HTTP methods return 405."""
    client, server, _ = music_api_client
    sid = await server.api_router.auth.create_session_for_user(
        discord_user={"id": "1457380609641938981", "username": "kishorerai390", "guilds": []},
    )
    cookies = {"rai_session": sid}

    resp_bad = await client.post("/api/music/sleep-timer", json={"guild_id": "not_a_number", "minutes": 5}, cookies=cookies)
    assert resp_bad.status == 400

    resp_method = await client.delete("/api/music/sleep-timer", cookies=cookies)
    assert resp_method.status == 405
