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


@pytest.mark.asyncio
async def test_change_node_re_resolves_current_track_on_target(monkeypatch):
    player = _player()
    current = player._current
    current.title = "Mannaru"
    current.author = "Santhosh Narayanan"
    current.uri = "https://www.youtube.com/watch?v=LWpLcDhcNNs"
    current.requester = None
    current.length = 202000

    target = MagicMock(_identifier="SERENETIA_V4", _players={})
    target._players[player.guild.id] = None
    replacement = MagicMock(title="Mannaru")
    replacement.track_id = "soundcloud_track"

    monkeypatch.setattr(NodePool, "get_node", lambda identifier=None: target)
    re_resolve = AsyncMock(return_value=replacement)
    monkeypatch.setattr("voicelink.player._re_resolve_track_for_node", re_resolve)

    await Player.change_node(player, "SERENETIA_V4")

    re_resolve.assert_awaited_once_with(target, current)
    assert player._node is target
    assert player.play.await_args.args[0] is replacement
    assert isinstance(player.play.await_args.kwargs["start"], int | float)


@pytest.mark.asyncio
async def test_re_resolve_accepts_only_matching_soundcloud_title(monkeypatch):
    from voicelink.player import _re_resolve_track_for_node

    node = MagicMock()
    matching = MagicMock(track_id="right")
    matching.title = "Mannaru"
    unrelated = MagicMock(track_id="wrong")
    unrelated.title = "Empologoma"
    node.get_tracks = AsyncMock(side_effect=[[unrelated, matching]])
    track = MagicMock(uri="", requester=None, track_id="old")
    track.title = "Mannaru"
    track.author = "Santhosh Narayanan"

    selected = await _re_resolve_track_for_node(node, track)

    assert selected is matching
    assert node.get_tracks.await_args_list[0].args[0] == "scsearch:Mannaru Santhosh Narayanan"
    assert node.get_tracks.await_args_list[0].kwargs["requester"] is None
