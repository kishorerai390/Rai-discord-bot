from unittest.mock import AsyncMock, MagicMock

import pytest

from voicelink.player import Player
from voicelink.pool import NodePool


def _player():
    player = Player.__new__(Player)
    player._guild = MagicMock()
    player.guild.id = 12345
    player.guild.name = "Test"
    player.guild.me.voice.channel = MagicMock()
    player.channel = MagicMock()
    player._node = MagicMock(_identifier="CURRENT", _players={})
    player._node._players[player.guild.id] = player
    player._current = MagicMock(title="Song", position=0)
    player._last_position = 42700
    player._last_update = 0
    player._ping = -1
    player._is_connected = True
    player._lavalink_connected = False
    player._paused = False
    player._disconnected_update_streak = 8
    player._voice_failover_in_progress = False
    player._last_voice_failover_ts = 0.0
    player._voice_state = {"sessionId": "session", "event": {"token": "token", "endpoint": "endpoint"}}
    player._logger = MagicMock()
    player._dispatch_voice_update = AsyncMock()
    player.play = AsyncMock()
    player._ipc_client = None
    player._ipc_connection = False
    return player


@pytest.mark.asyncio
async def test_discord_presence_does_not_mask_lavalink_disconnected():
    player = _player()

    await Player._update_state(player, {"state": {"connected": False, "position": 42700, "ping": -1}})

    assert player._is_connected is True  # Discord voice is still present.
    assert player._lavalink_connected is False
    # _is_connected alone would incorrectly make is_playing true.
    assert player.is_playing is True


@pytest.mark.asyncio
async def test_no_alternate_node_replays_current_track_with_initialized_position(monkeypatch):
    player = _player()
    monkeypatch.setattr(NodePool, "_nodes", {player._node._identifier: player._node})
    monkeypatch.setattr("voicelink.player.asyncio.sleep", AsyncMock())

    await Player._failover_disconnected_node(player)

    player._dispatch_voice_update.assert_awaited_once_with(player._voice_state)
    player.play.assert_awaited_once_with(player._current, start=42700)


@pytest.mark.asyncio
async def test_no_alternate_node_does_not_replay_when_lavalink_recovered(monkeypatch):
    player = _player()
    monkeypatch.setattr(NodePool, "_nodes", {player._node._identifier: player._node})
    monkeypatch.setattr("voicelink.player.asyncio.sleep", AsyncMock())

    async def mark_connected(_voice_state):
        player._lavalink_connected = True

    player._dispatch_voice_update.side_effect = mark_connected

    await Player._failover_disconnected_node(player)

    player.play.assert_not_awaited()
    assert player._disconnected_update_streak == 0
