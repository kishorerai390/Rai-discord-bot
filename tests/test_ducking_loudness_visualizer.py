import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch
from voicelink import Player
from voicelink.enums import RequestMethod
from web.music_api import MusicApiRouter
from aiohttp import web

class MockPlayer(MagicMock):
    pass

@pytest.mark.asyncio
async def test_player_ducking_and_loudness_initialization():
    mock_bot = MagicMock()
    mock_bot.ipc_client = None
    mock_channel = MagicMock()
    mock_guild = MagicMock()
    mock_guild.id = 123456789
    mock_channel.guild = mock_guild

    mock_node = MagicMock()
    mock_node.is_connected = True
    mock_node._available = True
    mock_node.latency_ms = 45.0
    mock_node.send = AsyncMock(return_value={})

    settings = {
        "ducking": {"enabled": True, "level": 0.20},
        "loudness_leveling": {"enabled": True, "profile": "studio"}
    }

    with patch("voicelink.pool.NodePool.get_node", return_value=mock_node):
        player = Player(client=mock_bot, channel=mock_channel, ctx=None, settings=settings)

        assert player.ducking_enabled is True
        assert abs(player.ducking_level - 0.20) < 0.01
        assert player.ducking_active is False
        assert player.loudness_enabled is True
        assert player.loudness_profile == "studio"


@pytest.mark.asyncio
async def test_player_duck_audio_transition():
    mock_bot = MagicMock()
    mock_bot.ipc_client = None
    mock_channel = MagicMock()
    mock_guild = MagicMock()
    mock_guild.id = 123456789
    mock_channel.guild = mock_guild

    mock_node = MagicMock()
    mock_node.is_connected = True
    mock_node._available = True
    mock_node.latency_ms = 45.0
    mock_node.send = AsyncMock(return_value={})

    settings = {"ducking": {"enabled": True, "level": 0.25}}

    with patch("voicelink.pool.NodePool.get_node", return_value=mock_node):
        player = Player(client=mock_bot, channel=mock_channel, ctx=None, settings=settings)
        player._volume = 100
        player._target_volume = 100
        player._is_connected = True
        player._current = MagicMock()
        player._node = mock_node
        player.send = AsyncMock(return_value={})

        # Duck audio to 25%
        await player.duck_audio(True, duration=0.04)
        if player._duck_task:
            await player._duck_task

        assert player.ducking_active is True
        assert player._volume == 25
        assert player.send.call_count >= 1

        # Restore audio back to 100%
        await player.duck_audio(False, duration=0.04)
        if player._duck_task:
            await player._duck_task

        assert player.ducking_active is False
        assert player._volume == 100


@pytest.mark.asyncio
async def test_player_source_loudness_compensation():
    mock_bot = MagicMock()
    mock_bot.ipc_client = None
    mock_channel = MagicMock()
    mock_guild = MagicMock()
    mock_guild.id = 123456789
    mock_channel.guild = mock_guild

    mock_node = MagicMock()
    mock_node.is_connected = True
    mock_node._available = True
    mock_node.latency_ms = 45.0
    mock_node.send = AsyncMock(return_value={})

    settings = {"loudness_leveling": {"enabled": True, "profile": "studio"}}

    with patch("voicelink.pool.NodePool.get_node", return_value=mock_node):
        player = Player(client=mock_bot, channel=mock_channel, ctx=None, settings=settings)

        yt_track = MagicMock()
        yt_track.source = "youtube"
        yt_track.uri = "https://youtube.com/watch?v=123"

        sc_track = MagicMock()
        sc_track.source = "soundcloud"
        sc_track.uri = "https://soundcloud.com/artist/track"

        sp_track = MagicMock()
        sp_track.source = "spotify"
        sp_track.uri = "https://open.spotify.com/track/456"

        # Studio profile (-14 LUFS)
        assert abs(player.get_source_loudness_compensation(yt_track) - 0.88) < 0.05
        assert abs(player.get_source_loudness_compensation(sc_track) - 0.92) < 0.05
        assert abs(player.get_source_loudness_compensation(sp_track) - 1.00) < 0.05

        # Club profile (-11 LUFS)
        with patch("voicelink.MongoDBHandler.update_settings", new_callable=AsyncMock):
            await player.set_loudness_leveling(True, profile="club")
            assert abs(player.get_source_loudness_compensation(yt_track) - (0.88 * 1.15)) < 0.05

        # Night profile (-20 LUFS)
        with patch("voicelink.MongoDBHandler.update_settings", new_callable=AsyncMock):
            await player.set_loudness_leveling(True, profile="night")
            assert abs(player.get_source_loudness_compensation(yt_track) - (0.88 * 0.65)) < 0.05


@pytest.mark.asyncio
async def test_music_api_ducking_and_loudness_actions():
    mock_auth = MagicMock()
    mock_bot = MagicMock()
    mock_guild = MagicMock()
    mock_guild.id = 999888777
    mock_bot.get_guild.return_value = mock_guild

    mock_player = MockPlayer()
    mock_player.set_ducking = AsyncMock(return_value={"enabled": True, "level": 0.20})
    mock_player.duck_audio = AsyncMock()
    mock_player.set_loudness_leveling = AsyncMock(return_value={"enabled": True, "profile": "club"})
    mock_guild.voice_client = mock_player

    router = MusicApiRouter(mock_auth, mock_bot)
    router.db = MagicMock()
    router.db.connect = AsyncMock()
    router.db.submit_web_action = AsyncMock(return_value="action_test_123")
    router.db.record_web_action = AsyncMock(return_value="action_test_123")
    router.db.mark_web_action_completed = AsyncMock()
    router._db_connected = True
    router._require_authenticated_user = AsyncMock(return_value={"id": 111, "user_id": 111, "is_owner": True, "guilds": []})
    router._verify_guild_access = AsyncMock()
    router._get_current_user = AsyncMock(return_value={"id": 111, "is_owner": True, "guilds": []})

    # 1. SET_DUCKING
    req_duck = MagicMock(spec=web.Request)
    req_duck.headers = {}
    req_duck.json = AsyncMock(return_value={
        "guild_id": "999888777",
        "action": "SET_DUCKING",
        "payload": {
            "enabled": True,
            "level": 0.20
        }
    })
    resp_duck = await router.dispatch_control(req_duck)
    assert resp_duck.status == 200
    mock_player.set_ducking.assert_called_once_with(True, 0.20)

    # 2. TRIGGER_DUCKING
    req_trig = MagicMock(spec=web.Request)
    req_trig.headers = {}
    req_trig.json = AsyncMock(return_value={
        "guild_id": "999888777",
        "action": "TRIGGER_DUCKING",
        "payload": {
            "active": True,
            "duration": 0.25
        }
    })
    resp_trig = await router.dispatch_control(req_trig)
    assert resp_trig.status == 200
    mock_player.duck_audio.assert_called_once_with(True, duration=0.25)

    # 3. SET_LOUDNESS
    req_loud = MagicMock(spec=web.Request)
    req_loud.headers = {}
    req_loud.json = AsyncMock(return_value={
        "guild_id": "999888777",
        "action": "SET_LOUDNESS",
        "payload": {
            "enabled": True,
            "profile": "club"
        }
    })
    resp_loud = await router.dispatch_control(req_loud)
    assert resp_loud.status == 200
    mock_player.set_loudness_leveling.assert_called_once_with(True, "club")
