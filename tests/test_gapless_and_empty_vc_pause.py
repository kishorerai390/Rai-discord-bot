"""Tests for gapless track transitions and auto-pause when the VC is empty."""

import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import voicelink
from cogs.listeners import Listeners


def _listeners():
    listeners = Listeners.__new__(Listeners)
    listeners.bot = MagicMock()
    listeners._jumpin_cooldowns = {}
    listeners._node_auth_failures = set()
    listeners._node_connecting = set()
    listeners._node_retry_after = {}
    listeners._node_health_state = {}
    listeners._node_recovery_notified_at = {}
    listeners._recovery_attempted = set()
    listeners._stuck_recovery_attempted = {}
    return listeners


@pytest.mark.asyncio
async def test_track_end_schedules_next_track_immediately():
    listeners = _listeners()
    scheduled = []

    def create_task(coro):
        scheduled.append(coro.cr_code.co_name)
        coro.close()
        return MagicMock()

    listeners.bot.loop.create_task.side_effect = create_task
    player = MagicMock()
    player.queue.is_empty = False
    player.guild.id = 42
    player.do_next = AsyncMock()

    await listeners.on_voicelink_track_end(player, MagicMock(), "finished")

    assert len(scheduled) == 1  # do_next() scheduled without post-playback delays


@pytest.mark.asyncio
async def test_auto_pause_when_no_human_listeners_remain():
    listeners = _listeners()
    bot_member = SimpleNamespace(bot=True)
    player = MagicMock()
    player.is_playing = True
    player._paused = False
    player._paused_by_empty_vc = False
    player.channel.members = [bot_member]
    player.guild.id = 42
    player.set_pause = AsyncMock()

    assert await listeners._auto_pause_if_empty(player) is True
    player.set_pause.assert_awaited_once_with(True)
    assert player._paused_by_empty_vc is True
    player._cancel_inactive_cleanup_timer.assert_called_once()


@pytest.mark.asyncio
async def test_no_auto_pause_while_a_human_is_in_voice():
    listeners = _listeners()
    human = SimpleNamespace(bot=False)
    player = MagicMock()
    player.is_playing = True
    player._paused = False
    player.channel.members = [human]
    player.set_pause = AsyncMock()

    assert await listeners._auto_pause_if_empty(player) is False
    player.set_pause.assert_not_awaited()


@pytest.mark.asyncio
async def test_auto_resume_when_a_human_returns():
    listeners = _listeners()
    human = SimpleNamespace(bot=False, id=777)
    listeners._jumpin_cooldowns[(42, 777)] = time.time()

    player = MagicMock()
    player.channel.id = 88
    player.channel.members = [human]
    player.guild.id = 42
    player.settings = {}
    player._paused_by_empty_vc = True
    player.is_paused = True
    player.is_ipc_connected = False
    player.dj = human
    player.set_pause = AsyncMock()
    human.guild = SimpleNamespace(id=42, voice_client=player)

    before = SimpleNamespace(channel=None)
    after = SimpleNamespace(channel=SimpleNamespace(id=88))

    await listeners.on_voice_state_update(human, before, after)

    player.set_pause.assert_awaited_once()
    assert player.set_pause.call_args.args[0] is False
    assert player._paused_by_empty_vc is False


@pytest.mark.asyncio
async def test_leave_then_rejoin_pauses_and_resumes_the_song():
    listeners = _listeners()
    bot_member = SimpleNamespace(bot=True, voice=SimpleNamespace(self_deaf=True))
    human = SimpleNamespace(bot=False, id=777)
    human.guild = SimpleNamespace(id=42)

    player = MagicMock()
    player.is_playing = True
    player._paused = False
    player._paused_by_empty_vc = False
    player.channel.id = 88
    player.channel.members = [bot_member]
    player.guild.id = 42
    player.settings = {}
    player.is_ipc_connected = False
    player.ducking_enabled = False
    player.dj = human
    player.set_pause = AsyncMock()
    human.guild.voice_client = player

    # Last human leaves -> auto-pause.
    before_join = SimpleNamespace(channel=SimpleNamespace(id=88))
    left = SimpleNamespace(channel=None)
    await listeners.on_voice_state_update(human, before_join, left)
    assert player.set_pause.await_count == 1
    assert player.set_pause.call_args.args[0] is True
    assert player._paused_by_empty_vc is True

    # Human returns -> resume the paused song.
    listeners._jumpin_cooldowns[(42, 777)] = time.time()
    player.channel.members = [human]
    await listeners.on_voice_state_update(human, left, before_join)
    assert player.set_pause.await_count == 2
    assert player.set_pause.call_args.args[0] is False
    assert player._paused_by_empty_vc is False


@pytest.mark.asyncio
async def test_manual_pause_is_not_overridden_when_someone_joins():
    listeners = _listeners()
    human = SimpleNamespace(bot=False, id=777)
    human.guild = SimpleNamespace(id=42)

    player = MagicMock()
    player.channel.id = 88
    player.channel.members = [human]
    player.guild.id = 42
    player.settings = {}
    player.is_paused = True
    player._paused_by_empty_vc = False
    player.is_ipc_connected = False
    player.dj = human
    player.set_pause = AsyncMock()
    human.guild.voice_client = player
    listeners._jumpin_cooldowns[(42, 777)] = time.time()

    await listeners.on_voice_state_update(
        human, SimpleNamespace(channel=None), SimpleNamespace(channel=SimpleNamespace(id=88))
    )

    player.set_pause.assert_not_awaited()


@pytest.mark.asyncio
async def test_explicit_set_pause_clears_empty_vc_flag():
    player = voicelink.Player.__new__(voicelink.Player)
    player._paused = True
    player._paused_by_empty_vc = True
    player._guild = SimpleNamespace(name="Test Guild", id=42)
    player._logger = MagicMock()
    player.pause_votes = set()
    player.resume_votes = set()
    player._ipc_client = None
    player._ipc_connection = False
    player.send = AsyncMock()
    player.start_progress_ticker = MagicMock()
    player.stop_progress_ticker = MagicMock()

    await voicelink.Player.set_pause(player, False)

    assert player._paused_by_empty_vc is False
    assert player._paused is False


@pytest.mark.asyncio
async def test_volume_fade_in_is_opt_in_only():
    player = voicelink.Player.__new__(voicelink.Player)
    player.settings = {}
    player._volume = 100
    player._guild = SimpleNamespace(me=SimpleNamespace(voice=SimpleNamespace(channel=None)))
    player._is_connected = True
    player._current = object()
    player._paused = False
    player.set_volume = AsyncMock()

    await voicelink.Player._fade_in_playback(player)
    player.set_volume.assert_not_awaited()

    player.settings = {"crossfade": True}
    await voicelink.Player._fade_in_playback(player)
    assert player.set_volume.await_count >= 1
