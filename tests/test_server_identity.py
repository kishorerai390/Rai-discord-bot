"""
Automated tests for Rem Per-Server Dynamic Identity Manager:
- Separate identities across multiple servers
- Server owner & admin authorization (Discord + Web API)
- Unauthorized user rejection & cross-server protection
- Website and Discord synchronization via shared IdentityService
- Avatar & banner upload validation (magic bytes, size, base64)
- Reset functionality
- Discord API failure & unsupported field handling
- Database persistence (server_identities)
- Global identity protection (bot.user.edit never called)
"""

from __future__ import annotations

import base64
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest
import pytest_asyncio
from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from cogs.identity import IdentityCog, _is_authorized_for_identity
from database.database import Database
from services.identity_service import IdentityService, MAX_IMAGE_BYTES
from web.identity_api import IdentityApiRouter

VALID_PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
VALID_JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 32


class FakeBotMember:
    def __init__(self):
        self.id = 999
        self.guild_avatar = None
        self.edit = AsyncMock()


class FakeGuild:
    def __init__(self, guild_id: int, name: str, *, owner_id: int = 100):
        self.id = guild_id
        self.name = name
        self.owner_id = owner_id
        self.icon = None
        self.member_count = 42
        self.me = FakeBotMember()
        self._members = {}

    def get_member(self, user_id: int):
        return self._members.get(user_id)


@pytest_asyncio.fixture
async def temp_db(tmp_path):
    db = Database(db_path=tmp_path / "identity_test.db")
    await db.connect()
    try:
        yield db
    finally:
        await db.close()


def _make_bot(db, guilds):
    bot = MagicMock()
    bot.app_db = db
    bot.guilds = guilds
    bot.get_guild = lambda gid: next((g for g in guilds if g.id == gid), None)
    bot.user = MagicMock(
        id=999,
        display_avatar=MagicMock(url="https://cdn.example.com/global_rem.png"),
        edit=AsyncMock(),
    )
    return bot


@pytest.mark.asyncio
async def test_separate_identities_across_multiple_servers_and_global_protection(temp_db, tmp_path):
    g1 = FakeGuild(1001, "Server One", owner_id=10)
    g2 = FakeGuild(1002, "Server Two", owner_id=20)
    bot = _make_bot(temp_db, [g1, g2])
    svc = IdentityService(db=temp_db, asset_root=tmp_path / "assets")

    res1 = await svc.update_identity(bot, 1001, actor_id=10, avatar_bytes=VALID_PNG, bio="Server One Bio")
    res2 = await svc.update_identity(bot, 1002, actor_id=20, avatar_bytes=VALID_JPG, bio="Server Two Bio")

    assert res1.success is True
    assert res2.success is True
    assert res1.identity["bio"] == "Server One Bio"
    assert res2.identity["bio"] == "Server Two Bio"
    assert "/1001/avatar.png" in res1.identity["avatar_url"]
    assert "/1002/avatar.jpg" in res2.identity["avatar_url"]

    # Global bot identity must NEVER be touched
    bot.user.edit.assert_not_awaited()
    g1.me.edit.assert_awaited_once()
    g2.me.edit.assert_awaited_once()


@pytest.mark.asyncio
async def test_discord_and_web_authorization_rejects_unauthorized_and_cross_server(temp_db, tmp_path):
    g1 = FakeGuild(2001, "Guild A", owner_id=500)
    g2 = FakeGuild(2002, "Guild B", owner_id=600)
    # User 777 is regular member in Guild A, admin in Guild B
    g1._members[777] = SimpleNamespace(id=777, guild_permissions=discord.Permissions.none())
    g2._members[777] = SimpleNamespace(id=777, guild_permissions=discord.Permissions(administrator=True))

    bot = _make_bot(temp_db, [g1, g2])

    # Discord command check
    ok_regular, err = _is_authorized_for_identity(SimpleNamespace(guild=g1, user=g1._members[777]))
    assert ok_regular is False
    assert "Server Owner" in err

    owner_user = SimpleNamespace(id=500, guild_permissions=discord.Permissions.none())
    ok_owner, _ = _is_authorized_for_identity(SimpleNamespace(guild=g1, user=owner_user))
    assert ok_owner is True

    # Bot owner (1457380609641938981) has access even without server roles
    bot_owner_user = SimpleNamespace(id=1457380609641938981, guild_permissions=discord.Permissions.none())
    ok_bot_owner, _ = _is_authorized_for_identity(SimpleNamespace(guild=g1, user=bot_owner_user))
    assert ok_bot_owner is True

    # Web API authorization check (cross-server rejected)
    auth = MagicMock()

    async def fake_require_guild_admin(request, guild_id):
        if guild_id == 2001:
            raise web.HTTPForbidden(text='{"success": false}', content_type="application/json")
        return {"discord_user_id": 777}

    auth.require_guild_admin = fake_require_guild_admin
    router = IdentityApiRouter(bot=bot, db=temp_db, auth=auth)

    req_forbidden = make_mocked_request("GET", "/api/identity?guild_id=2001")
    with pytest.raises(web.HTTPForbidden):
        await router.get_identity(req_forbidden)

    req_allowed = make_mocked_request("GET", "/api/identity?guild_id=2002")
    resp = await router.get_identity(req_allowed)
    assert resp.status == 200


@pytest.mark.asyncio
async def test_website_and_discord_synchronization_and_db_persistence(temp_db, tmp_path, monkeypatch):
    g1 = FakeGuild(3001, "Sync Guild", owner_id=111)
    bot = _make_bot(temp_db, [g1])
    svc = IdentityService(db=temp_db, asset_root=tmp_path / "assets")

    # 1. Update via Discord Cog
    cog = IdentityCog(bot)
    monkeypatch.setattr(cog, "_get_service", lambda: svc)

    interaction = SimpleNamespace(
        guild=g1,
        user=SimpleNamespace(id=111, guild_permissions=discord.Permissions.none()),
        response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    await cog.identity_bio.callback(cog, interaction, "Synced Bio From Discord")
    interaction.followup.send.assert_awaited_once()

    # 2. Immediately visible via Web API
    auth = MagicMock()
    auth.require_guild_admin = AsyncMock(return_value={"discord_user_id": 111})
    router = IdentityApiRouter(bot=bot, db=temp_db, auth=auth)
    monkeypatch.setattr(router, "_service", lambda: svc)

    web_req = make_mocked_request("GET", "/api/identity?guild_id=3001")
    web_resp = await router.get_identity(web_req)
    assert web_resp.status == 200
    assert b"Synced Bio From Discord" in web_resp.body

    # 3. Persisted in SQLite server_identities
    row = await temp_db.get_server_identity(3001)
    assert row is not None
    assert row["bio"] == "Synced Bio From Discord"
    assert row["updated_by"] == 111


@pytest.mark.asyncio
async def test_avatar_upload_validation_and_web_base64_upload(temp_db, tmp_path, monkeypatch):
    g1 = FakeGuild(4001, "Upload Guild", owner_id=222)
    bot = _make_bot(temp_db, [g1])
    svc = IdentityService(db=temp_db, asset_root=tmp_path / "assets")

    # Invalid magic bytes
    bad_res = await svc.update_identity(bot, 4001, actor_id=222, avatar_bytes=b"not-an-image-payload")
    assert bad_res.success is False
    assert "Unsupported avatar format" in bad_res.error
    g1.me.edit.assert_not_awaited()

    # Oversized > 8 MB
    big_res = await svc.update_identity(bot, 4001, actor_id=222, avatar_bytes=b"\x89PNG\r\n\x1a\n" + b"0" * MAX_IMAGE_BYTES)
    assert big_res.success is False
    assert "exceeds maximum size" in big_res.error

    # Valid web base64 upload
    auth = MagicMock()
    auth.require_guild_admin = AsyncMock(return_value={"discord_user_id": 222})
    router = IdentityApiRouter(bot=bot, db=temp_db, auth=auth)
    monkeypatch.setattr(router, "_service", lambda: svc)

    b64_png = "data:image/png;base64," + base64.b64encode(VALID_PNG).decode("ascii")
    req = MagicMock()
    req.content_type = "application/json"
    req.query = {}
    req.json = AsyncMock(return_value={"guild_id": "4001", "avatar_data": b64_png, "bio": "Web Avatar"})

    resp = await router.update_identity(req)
    assert resp.status == 200
    saved = await temp_db.get_server_identity(4001)
    assert saved["bio"] == "Web Avatar"
    assert (tmp_path / "assets" / "4001" / "avatar.png").exists()


@pytest.mark.asyncio
async def test_reset_functionality_and_discord_api_failure_handling(temp_db, tmp_path):
    g1 = FakeGuild(5001, "Reset Guild", owner_id=333)
    bot = _make_bot(temp_db, [g1])
    svc = IdentityService(db=temp_db, asset_root=tmp_path / "assets")

    await svc.update_identity(bot, 5001, actor_id=333, avatar_bytes=VALID_PNG, bio="Custom")
    assert (tmp_path / "assets" / "5001" / "avatar.png").exists()

    # Reset clears DB + local files + calls guild.me.edit(avatar=None, banner=None, bio=None)
    reset_res = await svc.reset_identity(bot, 5001, actor_id=333)
    assert reset_res.success is True
    assert reset_res.identity["is_customized"] is False
    assert await temp_db.get_server_identity(5001) is None
    assert not (tmp_path / "assets" / "5001").exists()

    # Discord API rejection must NOT claim success or persist DB row
    g1.me.edit = AsyncMock(side_effect=discord.HTTPException(MagicMock(status=400, reason="Bad Request"), "Banner not supported"))
    fail_res = await svc.update_identity(bot, 5001, actor_id=333, banner_bytes=VALID_PNG)
    assert fail_res.success is False
    assert "Discord rejected" in fail_res.error
    assert await temp_db.get_server_identity(5001) is None
    bot.user.edit.assert_not_awaited()


@pytest.mark.asyncio
async def test_server_nickname_startup_auto_sync_and_sync_from_guild(temp_db, tmp_path):
    g1 = FakeGuild(6001, "Thor Apex Community", owner_id=444)
    g1.me.nick = None
    g1.me.guild_banner = None
    g1.icon = SimpleNamespace(read=AsyncMock(return_value=VALID_PNG))
    g1.banner = SimpleNamespace(read=AsyncMock(return_value=VALID_JPG))
    bot = _make_bot(temp_db, [g1])
    svc = IdentityService(db=temp_db, asset_root=tmp_path / "assets")

    # 1. Sync from server icon, banner, and name
    res = await svc.sync_from_guild(bot, 6001, actor_id=444)
    assert res.success is True
    assert res.identity["nick"] == "Thor Apex Community"
    assert "/6001/avatar.png" in res.identity["avatar_url"]
    assert "/6001/banner.jpg" in res.identity["banner_url"]

    # 2. Startup auto-sync skips if live guild.me already matches
    g1.me.edit.reset_mock()
    g1.me.nick = "Thor Apex Community"
    g1.me.guild_avatar = SimpleNamespace(url="https://cdn.example.com/av.png")
    g1.me.guild_banner = SimpleNamespace(url="https://cdn.example.com/bn.jpg")
    synced_none = await svc.sync_all_identities(bot)
    assert synced_none == 0
    g1.me.edit.assert_not_awaited()

    # 3. Startup auto-sync re-applies if live guild.me drifted (e.g. nick cleared or avatar missing)
    g1.me.nick = None
    g1.me.guild_avatar = None
    synced_one = await svc.sync_all_identities(bot)
    assert synced_one == 1
    g1.me.edit.assert_awaited_once()
