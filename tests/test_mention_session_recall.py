"""Tests for '@Rem play' restoring the previous session's song and queue."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from cogs.listeners import Listeners


class _FakeQueue:
    def __init__(self):
        self._queue = []
        self._position = 0

    @property
    def is_empty(self):
        return not self._queue


@pytest.mark.asyncio
async def test_mention_play_calls_session_recall():
    from main import Rem

    bot = MagicMock()
    bot.user.id = 123
    voice_channel = MagicMock(id=99)
    listeners = MagicMock()
    listeners.recall_last_session = AsyncMock(return_value=True)
    bot.get_cog.return_value = listeners
    ctx = MagicMock()
    bot.get_context = AsyncMock(return_value=ctx)

    message = MagicMock()
    message.author.bot = False
    message.guild = MagicMock(id=42)
    message.content = "<@123> play"
    message.mention_everyone = False
    message.author.voice.channel = voice_channel
    message.channel.send = AsyncMock()

    await Rem.on_message(bot, message)

    listeners.recall_last_session.assert_awaited_once_with(ctx, voice_channel)
    message.channel.send.assert_not_awaited()


@pytest.mark.asyncio
async def test_mention_play_without_voice_prompts_to_join():
    from main import Rem

    bot = MagicMock()
    bot.user.id = 123
    listeners = MagicMock()
    listeners.recall_last_session = AsyncMock()
    bot.get_cog.return_value = listeners

    message = MagicMock()
    message.author.bot = False
    message.guild = MagicMock(id=42)
    message.content = "<@!123> play"
    message.mention_everyone = False
    message.author.voice = None
    message.channel.send = AsyncMock()

    await Rem.on_message(bot, message)

    listeners.recall_last_session.assert_not_awaited()
    assert "Join a voice channel" in message.channel.send.call_args.args[0]


@pytest.mark.asyncio
async def test_recall_restores_current_track_and_queue_from_snapshot():
    listeners = Listeners.__new__(Listeners)
    snapshot = {
        "guild_id": 42,
        "channel_id": 99,
        "dj": 7,
        "current_track_id": "ENC_CURRENT",
        "queue": {"tracks": [
            {"track_id": "ENC_CURRENT", "requester_id": 7},
            {"track_id": "ENC_NEXT", "requester_id": 7},
        ]},
        "volume": 90,
        "is_paused": False,
        "position": 0,
    }
    player = MagicMock()
    player.current = None
    player.queue = _FakeQueue()
    player.is_playing = False
    player.do_next = AsyncMock()
    player.set_volume = AsyncMock()
    player.set_pause = AsyncMock()

    ctx = MagicMock()
    ctx.author = MagicMock()
    target = MagicMock(id=99)
    target.guild = MagicMock(id=42)
    target.guild.voice_client = None
    target.guild.get_member.return_value = ctx.author

    with patch("cogs.listeners.func.open_json", return_value=[snapshot]), \
         patch("cogs.listeners.voicelink.Track.decode", return_value={"title": "x"}), \
         patch("cogs.listeners.voicelink.connect_channel", new_callable=AsyncMock, return_value=player):
        ok = await listeners.recall_last_session(ctx, target)

    assert ok is True
    assert [t.track_id for t in player.queue._queue] == ["ENC_CURRENT", "ENC_NEXT"]
    assert player.queue._position == -1
    player.do_next.assert_awaited_once()


@pytest.mark.asyncio
async def test_recall_falls_back_to_guild_playback_history():
    listeners = Listeners.__new__(Listeners)
    player = MagicMock()
    player.current = None
    player.queue = _FakeQueue()
    player.is_playing = False
    player.do_next = AsyncMock()
    player.set_volume = AsyncMock()
    player.set_pause = AsyncMock()

    ctx = MagicMock()
    ctx.author = MagicMock()
    target = MagicMock(id=99)
    target.guild = MagicMock(id=42)
    target.guild.voice_client = player
    player.channel = target

    history_entry = {"title": "Last Song", "artist": "Last Artist", "url": "https://example.com/last"}
    fake_db = MagicMock()
    fake_db.get_history = AsyncMock(return_value=[history_entry])
    track = MagicMock()
    player.get_tracks = AsyncMock(return_value=[track])
    player.add_track = AsyncMock()

    with patch("cogs.listeners.func.open_json", return_value=[]), \
         patch("music_bot.database.db.MusicDatabase", return_value=fake_db):
        ok = await listeners.recall_last_session(ctx, target)

    assert ok is True
    player.get_tracks.assert_awaited_once()
    player.add_track.assert_awaited_once_with(track)
    player.do_next.assert_awaited_once()
