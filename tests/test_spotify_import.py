import pytest
from aiohttp.test_utils import AioHTTPTestCase
from unittest.mock import MagicMock, AsyncMock, patch
from aiohttp import web
from web.music_api import MusicApiRouter

class TestSpotifyImport(AioHTTPTestCase):
    async def get_application(self):
        self.bot = MagicMock()
        self.bot.user = MagicMock(name="RemBot")
        self.auth = MagicMock()
        self.router = MusicApiRouter(bot=self.bot, auth_manager=self.auth)
        self.router.db = MagicMock()
        self.router.db.is_connected = True
        self.router.db.connect = AsyncMock()
        self.router.db.close = AsyncMock()
        self.router._db_connected = True
        
        app = web.Application()
        app.router.add_post("/api/music/spotify/import", self.router.import_spotify_playlist)
        return app

    async def test_01_unauthenticated_request_rejected(self):
        self.auth.get_user_from_request = AsyncMock(return_value=None)
        resp = await self.client.post("/api/music/spotify/import", json={
            "guild_id": 1525030316845301781,
            "url": "https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M"
        })
        assert resp.status == 401
        data = await resp.json()
        assert data["success"] is False
        assert data["error"]["code"] == "UNAUTHORIZED"

    async def test_02_invalid_spotify_url_rejected(self):
        with patch.object(self.router, "_require_authenticated_user", new=AsyncMock(return_value={"user_id": 999999, "is_admin": True})), \
             patch.object(self.router, "_verify_guild_access", new=AsyncMock(return_value=True)):
            resp = await self.client.post("/api/music/spotify/import", json={
                "guild_id": 1525030316845301781,
                "url": "https://youtube.com/watch?v=123"
            })
            assert resp.status == 400
            data = await resp.json()
            assert data["success"] is False
            assert data["error"]["code"] == "INVALID_SPOTIFY_URL"
