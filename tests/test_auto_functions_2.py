"""Tests for auto-quarantine, pending-request expiry and Render cold-start wake."""

import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import voicelink
from voicelink.exceptions import VoicelinkException
from voicelink.node_status import PendingPlaybackRegistry
from voicelink.player import connect_channel
from voicelink.pool import NodePool


class _NodeStub(SimpleNamespace):
    __hash__ = object.__hash__


def _node(identifier, *, host="node.example.net"):
    return _NodeStub(
        _identifier=identifier,
        _host=host,
        _available=True,
        is_connected=True,
        is_healthy=True,
        _last_error_time=0.0,
        _retry_after=0.0,
        latency_ms=50.0,
        players={},
        _voice_drop_events=0,
        _last_voice_drop_ts=0.0,
        _voice_quarantine_until=0.0,
    )


@pytest.mark.asyncio
async def test_voice_drop_streak_auto_quarantines_flapping_node():
    player = voicelink.Player.__new__(voicelink.Player)
    player._guild = SimpleNamespace(
        id=42, name="Guild",
        me=SimpleNamespace(voice=SimpleNamespace(channel=SimpleNamespace(id=99))),
    )
    player._logger = MagicMock()
    player._current = MagicMock(length=100_000)
    player._paused = False
    player._last_position = 0
    player._ping = 287
    player._ipc_client = None
    player._ipc_connection = False
    player._disconnected_update_streak = 0
    player._voice_failover_in_progress = False
    player._voice_state = {}

    flapping = _node("FLAPPING")
    alternate = _node("ALTERNATE")
    player._node = flapping
    NodePool._nodes.clear()
    NodePool._nodes[flapping._identifier] = flapping
    NodePool._nodes[alternate._identifier] = alternate

    def create_task(coro):
        coro.close()
        return MagicMock()

    with patch("voicelink.player.asyncio.create_task", side_effect=create_task):
        for _ in range(15):
            await player._update_state({"state": {"connected": False, "position": 0, "ping": 287}})

    assert flapping.is_healthy is False
    assert flapping._voice_quarantine_until > time.time()
    assert flapping._voice_drop_events >= 2
    assert NodePool.get_node() is alternate
    NodePool._nodes.clear()


def test_pending_playback_requests_expire():
    registry = PendingPlaybackRegistry(max_age_seconds=30)
    assert registry.add(guild_id=42, requester_id=7, query="Old Song") is True
    key = next(iter(registry._added_at))
    registry._added_at[key] -= 60

    assert registry.size() == 0
    assert registry.guild_ids() == []
    assert registry.drain(42) == []


@pytest.mark.asyncio
async def test_play_preflight_wakes_render_node():
    bot = MagicMock()
    listeners = MagicMock()
    listeners.ensure_nodes_connected = MagicMock()
    listeners._ping_render_nodes = MagicMock()
    bot.get_cog.return_value = listeners

    created = []

    def create_task(coro):
        created.append(coro)
        if hasattr(coro, "close"):
            coro.close()
        return MagicMock()

    bot.loop.create_task.side_effect = create_task

    ctx = MagicMock(bot=bot, client=bot)
    ctx.guild.id = 42
    channel = MagicMock()
    channel.permissions_for.return_value.connect = True
    channel.permissions_for.return_value.speak = True

    async def no_sleep(_seconds):
        return None

    with patch.object(NodePool, "has_available_node", return_value=False), \
         patch("voicelink.player.LangHandler.get_lang", new_callable=AsyncMock, return_value=("No channel", "No permission")), \
         patch("voicelink.player.asyncio.sleep", side_effect=no_sleep):
        with pytest.raises(VoicelinkException):
            await connect_channel(ctx, channel)

    # Both the node-connection task and the Render wake ping were scheduled.
    assert len(created) == 2
