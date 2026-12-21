"""Regression tests for Lavalink reconnection and playback recovery.

These tests use in-memory stubs only: they never open a real WebSocket and
never touch a real Lavalink node.
"""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest

from cogs.basic import Basic
from cogs.listeners import Listeners
from voicelink.exceptions import NodeConnectionFailure, NodeNotAvailable
from voicelink.node_status import (
    NODE_AUTH_FAILED,
    NODE_RECONNECTING,
    NODE_RECOVERED,
    NODE_UNAVAILABLE,
    classify_node_error,
    message_for_node_error,
    pending_playback,
    safe_error_detail,
)
from voicelink.pool import Node, NodePool


def _make_node(*, password="secret", host="node.example.net", port=443) -> Node:
    bot = MagicMock()
    bot.user.id = 123
    # Node.connect() starts a _listen() task; close the coroutine so no real
    # background task or un-awaited coroutine warning leaks between tests.
    bot.loop.create_task.side_effect = lambda coro: (coro.close(), MagicMock())[1]
    session = MagicMock()
    logger = MagicMock()
    node = Node(
        pool=MagicMock(), bot=bot, host=host, port=port, password=password,
        identifier="TEST_NODE", secure=True, logger=logger, session=session,
    )
    node.send = AsyncMock(return_value={
        "players": 0,
        "version": {"semver": "4.0.0", "major": 4, "minor": 0, "patch": 0},
        "buildTime": 0,
        "jvm": "test",
        "lavaplayer": "test",
        "plugins": [],
    })
    return node


class _FakePlayer:
    def __init__(self, *, playing=False):
        self.guild = SimpleNamespace(id=4242)
        self.queue = SimpleNamespace(count=3)
        self.current = SimpleNamespace(length=100_000)
        self._last_position = 1_000
        self._voice_state = {}
        self.is_paused = False
        self.is_playing = playing
        self._lavalink_connected = True
        self.node = None
        self.context = MagicMock()
        self.play = AsyncMock(side_effect=NodeNotAvailable("node is unavailable"))
        self.set_pause = AsyncMock()
        self._dispatch_voice_update = AsyncMock()
        self.add_track = AsyncMock()
        self.do_next = AsyncMock()
        self.get_tracks = AsyncMock(return_value=[SimpleNamespace(title="Song")])
        self.teardown = AsyncMock()


@pytest.mark.asyncio
async def test_initial_lavalink_connection_and_health_gate():
    """A new node connects, but is only selectable after its REST health probe."""
    node = _make_node()
    node._session.ws_connect = AsyncMock(return_value=MagicMock(closed=False, close=AsyncMock()))
    NodePool._nodes.clear()
    NodePool._nodes[node._identifier] = node

    await node.connect()

    assert node._available is True
    assert node.is_connected is False  # no `ready` payload yet
    assert node.is_healthy is False
    assert NodePool.has_available_node() is False
    assert any("event=node_connected" in str(c) for c in node._logger.info.call_args_list)
    assert "resume=true" in node._websocket_uri

    # Lavalink's ready event plus a successful /stats probe makes it selectable.
    await node._handle_payload({"op": "ready", "sessionId": "session-1"})
    assert node.is_connected is True
    assert node.is_healthy is True
    assert NodePool.has_available_node() is True
    assert NodePool.get_recovery_status() == "ready"


@pytest.mark.asyncio
async def test_temporary_node_disconnection_marks_node_down_and_schedules_once():
    node = _make_node()
    node._available = True
    node._session_id = "session-1"
    node._websocket = SimpleNamespace(
        receive=AsyncMock(return_value=SimpleNamespace(type=aiohttp.WSMsgType.CLOSED))
    )
    node._schedule_reconnect = MagicMock()

    await node._listen()

    assert node._available is False
    assert node.is_healthy is False
    assert node._last_error
    node._schedule_reconnect.assert_called_once_with()
    assert any(
        "event=node_disconnected" in str(c)
        for c in node._logger.warning.call_args_list
    )


@pytest.mark.asyncio
async def test_automatic_reconnection_uses_backoff_and_logs_retry_count(monkeypatch):
    node = _make_node()
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)

    monkeypatch.setattr("voicelink.pool.asyncio.sleep", fake_sleep)

    calls = []

    async def flaky_connect():
        calls.append(1)
        if len(calls) == 1:
            raise NodeConnectionFailure("Node is temporarily unavailable")
        node._available = True

    node.connect = flaky_connect
    node._reconnecting = True
    await node._reconnect_loop()

    assert len(calls) == 2
    assert sleeps and all(0 <= s <= 60 for s in sleeps)
    assert node._reconnecting is False
    assert any(
        "event=reconnection_successful" in str(c) and "attempt=2" in str(c)
        for c in node._logger.info.call_args_list
    )
    assert any(
        "event=reconnection_failed" in str(c) and "attempt=1" in str(c)
        for c in node._logger.error.call_args_list
    )


@pytest.mark.asyncio
async def test_invalid_password_is_classified_as_auth_failure_and_not_retried():
    node = _make_node(password="")
    node._session.ws_connect = AsyncMock()

    with pytest.raises(NodeConnectionFailure, match="authentication failed"):
        await node.connect()

    node._session.ws_connect.assert_not_awaited()
    assert classify_node_error(str(NodeConnectionFailure(NODE_AUTH_FAILED))) == "auth"
    assert message_for_node_error(NodeConnectionFailure("HTTP 401 Unauthorized")) == NODE_AUTH_FAILED
    assert any(
        "event=authentication_failed" in str(c)
        for c in node._logger.error.call_args_list
    )


def test_node_pool_reports_auth_failure_status_without_exposing_credentials():
    node = _make_node(password="")
    node._last_error = "Audio server authentication failed. Contact the bot owner. (HTTP 401)"
    NodePool._nodes.clear()
    NodePool._nodes[node._identifier] = node

    assert classify_node_error(node._last_error) == "auth"
    assert NodePool.get_recovery_status() == "auth_failed"
    assert message_for_node_error(node._last_error) == NODE_AUTH_FAILED
    NodePool._nodes.clear()


@pytest.mark.asyncio
async def test_connection_timeout_is_reported_safely_without_logging_secrets():
    node = _make_node(password="super-secret-value")
    node._session.ws_connect = AsyncMock(side_effect=asyncio.TimeoutError("timed out"))

    with pytest.raises(asyncio.TimeoutError):
        await node.connect()

    assert node._available is False
    assert node._last_error
    assert "super-secret-value" not in node._last_error
    assert all("super-secret-value" not in str(c) for c in node._logger.warning.call_args_list)
    assert safe_error_detail("Authorization: super-secret-value") == "Authorization=[REDACTED]"


@pytest.mark.asyncio
async def test_multiple_simultaneous_reconnect_calls_create_one_scheduler():
    node = _make_node()
    for _ in range(5):
        node._schedule_reconnect()

    assert node._bot.loop.create_task.call_count == 1
    assert node._reconnecting is True

    node._session.ws_connect = AsyncMock()
    assert await node.connect() is node
    node._session.ws_connect.assert_not_awaited()


@pytest.mark.asyncio
async def test_play_during_reconnection_holds_song_without_duplicate_queue_entries():
    cog = Basic(bot=MagicMock())
    ctx = MagicMock(interaction=None)
    ctx.guild = MagicMock(id=9001)
    ctx.author = MagicMock(id=777)

    pending_playback.clear_guild(9001)
    with patch.object(NodePool, "has_available_node", return_value=False), \
         patch.object(NodePool, "get_recovery_status", return_value="reconnecting"), \
         patch("cogs.basic.dispatch_message", new_callable=AsyncMock) as dispatch:
        await cog.play.callback(cog, ctx, query="Never Gonna Give You Up", start="0", end="0")
        await cog.play.callback(cog, ctx, query="never gonna give you up", start="0", end="0")

    assert pending_playback.size() == 1
    assert NODE_RECONNECTING in dispatch.call_args_list[0].args[1]
    assert "already waiting" in dispatch.call_args_list[1].args[1]

    with patch.object(NodePool, "has_available_node", return_value=False), \
         patch.object(NodePool, "get_recovery_status", return_value="unavailable"), \
         patch("cogs.basic.dispatch_message", new_callable=AsyncMock) as dispatch_unavailable:
        await cog.play.callback(cog, ctx, query="Another Song", start="0", end="0")
    assert NODE_UNAVAILABLE in dispatch_unavailable.call_args.args[1]
    pending_playback.clear_guild(9001)


@pytest.mark.asyncio
async def test_failed_recovery_preserves_player_and_queue(monkeypatch):
    node = _make_node()
    node._available = True
    node._session_id = "session-1"
    node.is_healthy = True
    player = _FakePlayer()
    node._players[player.guild.id] = player

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr("voicelink.pool.asyncio.sleep", fake_sleep)
    await node.reconnect()

    assert player in node.players.values()
    assert player.queue.count == 3
    player.teardown.assert_not_awaited()
    assert any(
        "event=playback_recovery_failed" in str(c)
        for c in node._logger.warning.call_args_list
    )
    assert any(
        "event=playback_recovery" in str(c) and "failed=1" in str(c)
        for c in node._logger.info.call_args_list
    )


@pytest.mark.asyncio
async def test_recovery_after_reconnection_replays_pending_play_once():
    pending_playback.clear_guild(4242)
    pending_playback.add(
        guild_id=4242, requester_id=5, query="Saved Song", start="0", end="0"
    )

    node = _make_node()
    node.is_healthy = True
    node.reconnect = AsyncMock()
    player = _FakePlayer()
    player.node = node
    player.current = None
    node._players[player.guild.id] = player

    listeners = Listeners.__new__(Listeners)
    listeners.bot = MagicMock()
    listeners.bot.get_guild.return_value = MagicMock()
    listeners.bot.get_guild.return_value.get_member.return_value = MagicMock()
    listeners._node_recovery_notified_at = {}

    with patch(
        "voicelink.utils.dispatch_message", new_callable=AsyncMock
    ) as dispatch:
        await listeners._on_node_recovered(node)

    player.add_track.assert_awaited_once()
    player.do_next.assert_awaited_once()
    assert pending_playback.size() == 0
    assert dispatch.call_args.args[1] == NODE_RECOVERED
    pending_playback.clear_guild(4242)


@pytest.mark.asyncio
async def test_resumed_lavalink_session_does_not_restart_the_song(monkeypatch):
    node = _make_node()
    node._available = True
    node._session_id = "session-1"
    node.is_healthy = True
    node._resumed = True
    player = _FakePlayer(playing=True)
    node._players[player.guild.id] = player

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr("voicelink.pool.asyncio.sleep", fake_sleep)
    await node.reconnect(force=True)

    player.play.assert_not_awaited()
    assert any(
        "skipped_reason=session_resumed" in str(c)
        for c in node._logger.info.call_args_list
    )


@pytest.mark.asyncio
async def test_health_flap_does_not_replay_an_actively_playing_song(monkeypatch):
    node = _make_node()
    node._available = True
    node._session_id = "session-1"
    node.is_healthy = True
    player = _FakePlayer(playing=True)
    node._players[player.guild.id] = player

    async def fake_sleep(seconds):
        return None

    monkeypatch.setattr("voicelink.pool.asyncio.sleep", fake_sleep)
    await node.reconnect()

    player.play.assert_not_awaited()
    assert any(
        "event=playback_recovery" in str(c) and "skipped=1" in str(c)
        for c in node._logger.info.call_args_list
    )


@pytest.mark.asyncio
async def test_node_recovery_skips_replay_when_song_is_still_healthy():
    node = _make_node()
    node.is_healthy = True
    player = _FakePlayer(playing=True)
    player.node = node
    node._players[player.guild.id] = player
    node.reconnect = AsyncMock()

    listeners = Listeners.__new__(Listeners)
    listeners.bot = MagicMock()
    listeners._node_recovery_notified_at = {}

    with patch("voicelink.utils.dispatch_message", new_callable=AsyncMock):
        await listeners._on_node_recovered(node)

    node.reconnect.assert_not_awaited()
