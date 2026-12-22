"""Tests for faster voice-session recovery and degraded-node quarantine."""

import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import voicelink
from voicelink.exceptions import NoNodesAvailable
from voicelink.pool import NodePool


def _player():
    player = voicelink.Player.__new__(voicelink.Player)
    player._guild = SimpleNamespace(
        id=42, name="Test Guild",
        me=SimpleNamespace(voice=SimpleNamespace(channel=SimpleNamespace(id=99))),
    )
    player._logger = MagicMock()
    player._current = MagicMock(length=100_000)
    player._last_position = 0
    player._paused = False
    player._voice_state = {}
    player._disconnected_update_streak = 0
    player._voice_failover_in_progress = False
    player._last_voice_failover_ts = 0.0
    player._ipc_client = None
    player._ipc_connection = False
    player._node = None
    return player


class _NodeStub(SimpleNamespace):
    __hash__ = object.__hash__


def _node(identifier, *, healthy=True, quarantined=False):
    return _NodeStub(
        _identifier=identifier,
        _host=f"{identifier.lower()}.example.net",
        _available=True,
        is_connected=True,
        is_healthy=healthy,
        _last_error_time=0.0,
        _retry_after=0.0,
        latency_ms=50.0,
        _players={},
        players={},
        _voice_quarantine_until=time.time() + 90 if quarantined else 0.0,
        send=AsyncMock(return_value={"players": 0}),
    )


@pytest.mark.asyncio
async def test_connected_false_streak_schedules_faster_recovery():
    player = _player()
    old_node = _node("OLD_NODE")
    player._node = old_node
    player._voice_state = {"sessionId": "s", "event": {"token": "t", "endpoint": "e"}}
    player._dispatch_voice_update = AsyncMock()

    scheduled = []

    def create_task(coro):
        scheduled.append(coro.cr_code.co_name)
        coro.close()
        return MagicMock()

    with patch("voicelink.player.asyncio.create_task", side_effect=create_task):
        for _ in range(5):
            await player._update_state({"state": {"connected": False, "position": 0, "ping": 287}})

    assert scheduled.count("_same_node_reregister") >= 1
    assert scheduled.count("_failover_disconnected_node") >= 1
    assert player._disconnected_update_streak == 5


@pytest.mark.asyncio
async def test_failover_quarantines_voice_degraded_node():
    player = _player()
    old_node = _node("OLD_NODE")
    new_node = _node("NEW_NODE")
    player._node = old_node
    player._current = None
    NodePool._nodes.clear()
    NodePool._nodes[old_node._identifier] = old_node
    NodePool._nodes[new_node._identifier] = new_node

    await player._failover_disconnected_node()

    assert player._node is new_node
    assert old_node.is_healthy is False
    assert old_node._voice_quarantine_until > time.time()
    assert NodePool._is_voice_quarantined(old_node) is True
    assert NodePool.get_node() is new_node

    # REST /stats must not clear a voice quarantine before it expires.
    assert await NodePool.probe_node_health(old_node) is False
    assert old_node.is_healthy is False
    NodePool._nodes.clear()


def test_quarantined_nodes_are_excluded_from_pool_selection(monkeypatch):
    quarantined = _node("QUARANTINED", quarantined=True)
    healthy = _node("HEALTHY")
    NodePool._nodes.clear()
    NodePool._nodes[quarantined._identifier] = quarantined
    NodePool._nodes[healthy._identifier] = healthy

    assert NodePool.has_available_node() is True
    assert NodePool.get_node() is healthy

    quarantined.is_healthy = False  # still degraded after its quarantine lapsed
    healthy._voice_quarantine_until = time.time() + 90
    assert NodePool.has_available_node() is False
    with pytest.raises(NoNodesAvailable):
        NodePool.get_node()
    NodePool._nodes.clear()
