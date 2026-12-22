"""Tests for automatic keep-alive, session snapshots and interaction ack."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from cogs.listeners import Listeners
from voicelink.views.controller import InteractiveController


def _listeners():
    listeners = Listeners.__new__(Listeners)
    listeners.bot = MagicMock()
    listeners._last_render_keepalive = 0.0
    listeners._last_session_save = 0.0
    listeners._last_track_snapshot_ts = 0.0
    return listeners


@pytest.mark.asyncio
async def test_session_snapshot_preserved_when_queue_finishes():
    listeners = _listeners()
    with patch("voicelink.NodePool._nodes", {}), \
         patch("cogs.listeners.os.path.exists", return_value=True), \
         patch("cogs.listeners.os.remove") as remove:
        listeners.save_last_session_players(prune_when_empty=False)
        remove.assert_not_called()

        listeners.save_last_session_players(prune_when_empty=True)
        remove.assert_called_once()


@pytest.mark.asyncio
async def test_session_snapshot_is_throttled():
    listeners = _listeners()
    created = []

    def create_task(coro):
        created.append(coro)
        coro.close()
        return MagicMock()

    listeners.bot.loop.create_task.side_effect = create_task
    listeners._schedule_session_snapshot()
    listeners._schedule_session_snapshot()

    assert len(created) == 1


@pytest.mark.asyncio
async def test_controller_interaction_check_defers_immediately():
    player = MagicMock()
    player.node._available = True
    player.channel.members = []
    player.settings = {}
    player.guild.me.voice.channel = player.channel

    user = MagicMock(id=7)
    user.voice.channel = player.channel
    interaction = MagicMock()
    interaction.user = user
    interaction.response.is_done.return_value = False
    interaction.response.defer = AsyncMock()

    with patch("voicelink.views.controller.Config") as cfg:
        cfg.return_value.controller = {}
        controller = InteractiveController(player=player)
        allowed = await controller.interaction_check(interaction)

    assert allowed is True
    interaction.response.defer.assert_awaited_once()


def test_keepalive_interval_configured_for_short_cold_starts():
    import inspect
    import cogs.listeners as listeners_mod

    source = inspect.getsource(listeners_mod.Listeners.self_healing_watchdog)
    assert ">= 150" in source
