import pytest
from aiohttp.test_utils import AioHTTPTestCase
from unittest.mock import MagicMock, AsyncMock
from aiohttp import web
from web.server import RaiCommunityOSServer

class TestTruthfulPlaybackAndAuthGate(AioHTTPTestCase):
    async def get_application(self):
        self.mock_bot = MagicMock()
        self.mock_bot.is_ready.return_value = True
        self.mock_bot.latency = 0.042
        self.mock_bot.started_at = 1700000000.0

        self.mock_guild_1 = MagicMock(id=1525030316845301781, member_count=120)
        self.mock_guild_1.name = "THOR APEX ⚡"
        self.mock_guild_2 = MagicMock(id=9999999999999999999, member_count=15)
        self.mock_guild_2.name = "Forbidden Server"

        # Setup voice channel on guild 1
        mock_vc = MagicMock(id=888888888, members=[])
        mock_vc.name = "❄️ . Fun Time !"
        self.mock_guild_1.voice_channels = [mock_vc]
        self.mock_guild_1.get_channel.return_value = mock_vc

        # Voice state
        self.mock_bot_member = MagicMock()
        self.mock_bot_member.voice = MagicMock(channel=mock_vc)
        self.mock_guild_1.me = self.mock_bot_member
        self.mock_guild_1.voice_client = None

        self.mock_bot.guilds = [self.mock_guild_1, self.mock_guild_2]
        self.mock_bot.get_guild.side_effect = lambda gid: self.mock_guild_1 if int(gid) == 1525030316845301781 else (self.mock_guild_2 if int(gid) == 9999999999999999999 else None)

        mock_db = MagicMock()
        mock_db.is_connected = True
        mock_db.connect = AsyncMock()
        mock_db.close = AsyncMock()
        mock_db.fetch_pending_sync_events = AsyncMock(return_value=[])
        mock_db.get_session = AsyncMock(return_value=None)
        mock_db.get_queue = AsyncMock(return_value=[])

        self.mock_bot.db = mock_db
        self.rai_server = RaiCommunityOSServer(bot=self.mock_bot, db=mock_db, port=8198)
        app = web.Application()
        self.rai_server.setup_routes(app)
        auth = self.rai_server.api_router.auth

        # Normal user session (member of THOR APEX only)
        self.user_session_id = await auth.create_session_for_user(
            discord_user={"id": 123456789, "username": "MemberOne", "global_name": "Member One"},
            is_admin_override=False,
            user_guilds=[{"id": "1525030316845301781", "name": "THOR APEX ⚡"}],
        )

        # Owner session
        self.owner_session_id = await auth.create_session_for_user(
            discord_user={"id": 1457380609641938981, "username": "BotOwner", "global_name": "Bot Owner"},
            is_admin_override=True,
            user_guilds=[{"id": "1525030316845301781", "name": "THOR APEX ⚡"}],
        )

        return app

    async def test_01_unauthenticated_request_rejected(self):
        """Unauthenticated requests to session, queue, and control are rejected with 401."""
        r1 = await self.client.get("/api/music/session?guild_id=1525030316845301781")
        assert r1.status == 401

        r2 = await self.client.get("/api/music/queue?guild_id=1525030316845301781")
        assert r2.status == 401

        r3 = await self.client.post("/api/music/control", json={"guild_id": 1525030316845301781, "action": "PLAY"})
        assert r3.status == 401

    async def test_02_missing_guild_id_rejected(self):
        """Requesting player session without specifying guild_id returns 400 Bad Request."""
        r = await self.client.get("/api/music/session", cookies={"rai_session": self.user_session_id})
        assert r.status == 400
        data = await r.json()
        assert data["error"]["code"] == "MISSING_GUILD"

    async def test_03_unauthorized_server_forbidden(self):
        """User is forbidden with 403 when requesting a server they do not belong to."""
        r = await self.client.get("/api/music/session?guild_id=9999999999999999999", cookies={"rai_session": self.user_session_id})
        assert r.status == 403

    async def test_04_truthful_playback_disconnected(self):
        """When bot is not in a voice channel, state is truthfully reported as DISCONNECTED with is_playing=False."""
        self.mock_bot_member.voice = None
        self.mock_guild_1.voice_client = None

        r = await self.client.get("/api/music/session?guild_id=1525030316845301781", cookies={"rai_session": self.user_session_id})
        assert r.status == 200
        data = await r.json()
        assert data["success"] is True
        assert data["data"]["state"] == "DISCONNECTED"
        assert data["data"]["is_playing"] is False
        assert data["data"]["current_track"] is None

    async def test_05_truthful_playback_starting_and_playing(self):
        """Playback state truthfully distinguishes between STARTING, PLAYING, and PAUSED."""
        mock_vc = MagicMock(id=888888888, members=[])
        mock_vc.name = "❄️ . Fun Time !"
        self.mock_bot_member.voice = MagicMock(channel=mock_vc)

        mock_player = MagicMock()
        mock_track = MagicMock(title="Radhimaa", author="Sai Abhyankkar", uri="https://youtube.com/watch?v=123", length=180000)
        mock_player.current = mock_track
        mock_player.position = 0
        mock_player.is_playing.return_value = False
        mock_player.is_paused.return_value = False
        mock_player.volume = 80
        self.mock_guild_1.voice_client = mock_player

        # 1. Track loaded but audio not yet playing -> STARTING
        r1 = await self.client.get("/api/music/session?guild_id=1525030316845301781", cookies={"rai_session": self.user_session_id})
        assert r1.status == 200
        d1 = await r1.json()
        assert d1["data"]["state"] == "STARTING"
        assert d1["data"]["is_playing"] is False

        # 2. Audio packets streaming and advancing -> PLAYING
        mock_player.position = 12000
        mock_player.is_playing.return_value = True
        r2 = await self.client.get("/api/music/session?guild_id=1525030316845301781", cookies={"rai_session": self.user_session_id})
        d2 = await r2.json()
        assert d2["data"]["state"] == "PLAYING"
        assert d2["data"]["is_playing"] is True

        # 3. Stream paused -> PAUSED
        mock_player.is_paused.return_value = True
        r3 = await self.client.get("/api/music/session?guild_id=1525030316845301781", cookies={"rai_session": self.user_session_id})
        d3 = await r3.json()
        assert d3["data"]["state"] == "PAUSED"
        assert d3["data"]["is_playing"] is False
