import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch
from voicelink import Player
from voicelink.enums import RequestMethod


@pytest.mark.asyncio
async def test_player_crossfade_initialization_and_configuration():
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

    with patch("voicelink.pool.NodePool.get_node", return_value=mock_node):
        player = Player(client=mock_bot, channel=mock_channel, ctx=None, settings={"crossfade": {"enabled": True, "duration": 4.0, "style": "scratch"}})
        
        assert player.crossfade_enabled is True
        assert player.crossfade_duration == 4.0
        assert player.dj_transition_style == "scratch"

        # Update crossfade settings
        with patch("voicelink.MongoDBHandler.update_settings", new_callable=AsyncMock):
            res = await player.set_crossfade(enabled=True, duration=5.0, style="riser")
            assert res["enabled"] is True
            assert res["duration"] == 5.0
            assert res["style"] == "riser"
            assert player.crossfade_duration == 5.0
            assert player.dj_transition_style == "riser"


@pytest.mark.asyncio
async def test_player_fade_out_and_fade_in_execution():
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

    with patch("voicelink.pool.NodePool.get_node", return_value=mock_node):
        player = Player(client=mock_bot, channel=mock_channel, ctx=None, settings={})
        player.send = AsyncMock(return_value={})
        player._is_connected = True
        player._current = MagicMock()
        player._current.length = 180000
        player._target_volume = 100
        player._volume = 100
        player.crossfade_duration = 0.5  # Fast test duration

        # Test Fade-Out
        await player._start_fade_out()
        assert player.send.call_count >= 3
        assert player._crossfading_out is True

        # Test Fade-In
        await player._start_fade_in()
        assert player._fading_in is False
        assert player._crossfading_out is False
        assert player._volume == 100


@pytest.mark.asyncio
async def test_music_api_set_crossfade_action():
    from web.music_api import MusicApiRouter
    from aiohttp import web

    mock_auth = MagicMock()
    mock_bot = MagicMock()
    mock_guild = MagicMock()
    mock_guild.id = 999888777
    mock_bot.get_guild.return_value = mock_guild

    class MockPlayer(MagicMock):
        pass

    mock_player = MockPlayer()
    mock_player.set_crossfade = AsyncMock(return_value={"enabled": True, "duration": 3.5, "style": "smooth"})
    mock_player.set_pause = AsyncMock()
    mock_player.current = None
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

    request = MagicMock(spec=web.Request)
    request.json = AsyncMock(return_value={
        "guild_id": "999888777",
        "action": "SET_CROSSFADE",
        "payload": {
            "enabled": True,
            "duration": 3.5,
            "style": "smooth"
        }
    })
    request.headers = {}
    router._get_current_user = AsyncMock(return_value={"id": 111, "is_owner": True, "guilds": []})

    response = await router.dispatch_control(request)
    assert response.status == 200
    mock_player.set_crossfade.assert_called_once_with(True, 3.5, "smooth")
