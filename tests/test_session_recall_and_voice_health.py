"""Tests for session recall entry points and voice-health based node ranking."""

import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from cogs.listeners import Listeners
from voicelink.pool import NodePool
from voicelink.session_recall import recall_session_for_player
from voicelink.views.controller import BUTTON_TYPE, ReplayLast


class _FakeQueue:
    def __init__(self):
        self._queue = []
        self._position = 0

    @property
    def is_empty(self):
        return not self._queue


def _fake_player():
    player = MagicMock()
    player.guild = SimpleNamespace(id=42, get_member=MagicMock())
    player.channel = SimpleNamespace(id=99)
    player.current = None
    player.queue = _FakeQueue()
    player.do_next = AsyncMock()
    player.set_volume = AsyncMock()
    player.set_pause = AsyncMock()
    player.seek = AsyncMock()
    return player


@pytest.mark.asyncio
async def test_recall_session_restores_snapshot_track_and_queue():
    snapshot = {
        "guild_id": 42,
        "channel_id": 99,
        "dj": 7,
        "current_track_id": "ENC_CURRENT",
        "queue": {"tracks": [
            {"track_id": "ENC_CURRENT", "requester_id": 7},
            {"track_id": "ENC_NEXT", "requester_id": 7},
        ]},
        "volume": 95,
    }
    player = _fake_player()

    with patch("voicelink.session_recall._load_snapshot", return_value=snapshot), \
         patch("voicelink.Track.decode", return_value={"title": "Song"}):
        ok = await recall_session_for_player(player, requester=MagicMock())

    assert ok is True
    assert [t.track_id for t in player.queue._queue] == ["ENC_CURRENT", "ENC_NEXT"]
    assert player.queue._position == -1
    player.do_next.assert_awaited_once()


@pytest.mark.asyncio
async def test_auto_recall_on_join_schedules_restore_once():
    listeners = Listeners.__new__(Listeners)
    listeners.bot = MagicMock()
    scheduled = []

    def create_task(coro):
        scheduled.append(coro.cr_code.co_name)
        coro.close()
        return MagicMock()

    listeners.bot.loop.create_task.side_effect = create_task
    player = _fake_player()
    member = MagicMock(id=777)

    snapshot = {"guild_id": 42, "channel_id": 99, "current_track_id": "ENC_X"}
    with patch("voicelink.session_recall._load_snapshot", return_value=snapshot):
        await listeners._maybe_auto_recall_on_join(player, member)
        await listeners._maybe_auto_recall_on_join(player, member)

    assert len(scheduled) == 1
    assert player._vc_recall_attempted_at > 0


@pytest.mark.asyncio
async def test_replay_last_controller_button_is_available():
    assert BUTTON_TYPE["replay-last"] is ReplayLast

    player = _fake_player()
    button = ReplayLast(player=player, btn_data={"emoji": "🎵", "label": "Replay Last"}, row=3)
    interaction = MagicMock()
    interaction.response.is_done.return_value = False
    interaction.response.defer = AsyncMock()
    interaction.followup.send = AsyncMock()

    with patch("voicelink.session_recall.recall_session_for_player", new_callable=AsyncMock, return_value=True):
        await button.callback(interaction)

    interaction.followup.send.assert_awaited_once()
    assert "Previous session recalled" in interaction.followup.send.call_args.args[0]


def test_voice_drop_events_penalise_node_selection():
    class _NodeStub(SimpleNamespace):
        __hash__ = object.__hash__

    flapping = _NodeStub(
        _identifier="FLAPPING", _host="flapping.example.net",
        _available=True, is_connected=True, is_healthy=True,
        _last_error_time=0.0, _retry_after=0.0, latency_ms=10.0,
        players={}, _last_voice_drop_ts=time.time(), _voice_drop_events=5,
    )
    stable = _NodeStub(
        _identifier="STABLE", _host="stable.example.net",
        _available=True, is_connected=True, is_healthy=True,
        _last_error_time=0.0, _retry_after=0.0, latency_ms=80.0,
        players={}, _last_voice_drop_ts=0.0, _voice_drop_events=0,
    )
    NodePool._nodes.clear()
    NodePool._nodes[flapping._identifier] = flapping
    NodePool._nodes[stable._identifier] = stable

    assert NodePool.get_node() is stable
    NodePool._nodes.clear()
