import pytest
from aiohttp.test_utils import AioHTTPTestCase
from unittest.mock import MagicMock, AsyncMock
from aiohttp import web
from web.server import RaiCommunityOSServer

class TestOwnerAndPremiumEndpoints(AioHTTPTestCase):
    async def get_application(self):
        self.mock_bot = MagicMock()
        self.mock_bot.is_ready.return_value = True
        self.mock_bot.latency = 0.042
        self.mock_bot.started_at = 1700000000.0

        mock_guild_1 = MagicMock(id=1525030316845301781, icon=None, member_count=120)
        mock_guild_1.name = "THOR APEX ⚡"
        mock_guild_2 = MagicMock(id=9999999999999999999, icon=None, member_count=15)
        mock_guild_2.name = "Private Unshared Server"

        self.mock_bot.guilds = [mock_guild_1, mock_guild_2]
        self.mock_bot.get_guild.side_effect = lambda gid: mock_guild_1 if gid == 1525030316845301781 else mock_guild_2

        mock_db = MagicMock()
        mock_db.is_connected = True
        mock_db.connect = AsyncMock()
        mock_db.close = AsyncMock()
        mock_db.fetch_pending_sync_events = AsyncMock(return_value=[])

        self.mock_bot.db = mock_db
        self.rai_server = RaiCommunityOSServer(bot=self.mock_bot, db=mock_db, port=8199)
        app = web.Application()
        self.rai_server.setup_routes(app)
        auth = self.rai_server.api_router.auth

        # Create normal non-owner session (only belongs to THOR APEX)
        self.user_session_id = await auth.create_session_for_user(
            discord_user={"id": 123456789, "username": "MusicFan", "global_name": "Music Fan"},
            is_admin_override=False,
            user_guilds=[{"id": "1525030316845301781", "name": "THOR APEX ⚡"}],
        )

        # Create owner session
        self.owner_session_id = await auth.create_session_for_user(
            discord_user={"id": 1457380609641938981, "username": "BotOwner", "global_name": "Bot Owner"},
            is_admin_override=True,
            user_guilds=[{"id": "1525030316845301781", "name": "THOR APEX ⚡"}],
        )

        return app

    async def test_01_unauthenticated_guilds_returns_empty(self):
        """Unauthenticated visitor receives empty guilds list."""
        resp = await self.client.get("/api/music/guilds")
        assert resp.status == 200
        data = await resp.json()
        assert data["success"] is True
        assert data["data"]["guilds"] == []
        assert data["data"]["authenticated"] is False

    async def test_02_authenticated_user_only_sees_mutual_guilds(self):
        """User only sees the servers they are actually in, not all 9 bot servers."""
        resp = await self.client.get("/api/music/guilds", cookies={"rai_session": self.user_session_id})
        assert resp.status == 200
        data = await resp.json()
        assert data["success"] is True
        guild_ids = [g["id"] for g in data["data"]["guilds"]]
        assert "1525030316845301781" in guild_ids
        assert "9999999999999999999" not in guild_ids

    async def test_03_non_owner_forbidden_from_owner_endpoints(self):
        """Non-owner user is rejected with 403 Forbidden from owner endpoints."""
        for endpoint in ["/api/owner/overview", "/api/owner/health", "/api/owner/guilds", "/api/owner/audit-logs"]:
            resp = await self.client.get(endpoint, cookies={"rai_session": self.user_session_id})
            assert resp.status in (401, 403), f"Endpoint {endpoint} should be forbidden for regular user"

    async def test_04_owner_can_access_owner_endpoints(self):
        """Authorized owner receives 200 OK and truthful telemetry."""
        resp = await self.client.get("/api/owner/overview", cookies={"rai_session": self.owner_session_id})
        assert resp.status == 200
        data = await resp.json()
        assert data["success"] is True
        assert data["data"]["bot_status"] == "ONLINE"
        assert data["data"]["active_guilds"] == 2

    async def test_05_premium_plans_and_status(self):
        """Premium plans and status endpoints return verified data."""
        resp = await self.client.get("/api/premium/plans")
        assert resp.status == 200
        data = await resp.json()
        assert data["success"] is True
        assert "features" in data["data"]
        assert len(data["data"]["features"]) >= 10
        assert data["data"]["is_student_mode"] is True

        resp_status = await self.client.get("/api/premium/status", cookies={"rai_session": self.user_session_id})
        assert resp_status.status == 200
        status_data = await resp_status.json()
        assert status_data["success"] is True
        assert status_data["data"]["authenticated"] is True
