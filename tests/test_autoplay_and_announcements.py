from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from cogs.basic import announce_track
from voicelink.player import Player


@pytest.mark.asyncio
async def test_idle_track_is_announced_as_now_playing_before_playback():
    track = SimpleNamespace(
        title="Kalyani",
        uri="https://www.youtube.com/watch?v=example",
        author="ARJN",
        formatted_length="04:12",
    )
    ctx = object()

    with patch("cogs.basic.dispatch_message", new_callable=AsyncMock, return_value="sent") as send:
        result = await announce_track(ctx, track, queued=False)

    assert result == "sent"
    assert "🎶 **Now Playing:**" in send.await_args.args[1]
    assert track._now_playing_announced is True


@pytest.mark.asyncio
async def test_queued_track_uses_up_next_without_preannouncement_marker():
    track = SimpleNamespace(
        title="Next Song",
        uri="https://www.youtube.com/watch?v=next",
        author="Artist",
        formatted_length="03:00",
    )

    with patch("cogs.basic.dispatch_message", new_callable=AsyncMock) as send:
        await announce_track(object(), track, queued=True)

    assert "🎵 **Up Next:**" in send.await_args.args[1]
    assert not hasattr(track, "_now_playing_announced")


@pytest.mark.asyncio
async def test_autoplay_adds_only_one_non_duplicate_recommendation():
    player = Player.__new__(Player)
    player.queue = SimpleNamespace(count=0, _queue=[])
    player._guild = SimpleNamespace(id=123, name="Test Guild")
    player._node = object()
    player._bot = None
    player._logger = Mock()
    player.add_track = AsyncMock(return_value=0)

    current = SimpleNamespace(
        uri="current-uri",
        requester=None,
        get_recommendations=AsyncMock(return_value=[
            SimpleNamespace(uri="current-uri", title="Current"),
            SimpleNamespace(uri="next-uri", title="Recommended"),
            SimpleNamespace(uri="another-uri", title="Another"),
        ]),
    )

    result = await player.get_recommendations(track=current)

    assert result is True
    player.add_track.assert_awaited_once()
    args, kwargs = player.add_track.await_args
    assert args[0].uri == "next-uri"
    assert kwargs == {"duplicate": False}
