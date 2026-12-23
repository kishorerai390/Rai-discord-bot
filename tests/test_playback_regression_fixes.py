"""Regression tests for silent playback and stuck-track recovery."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import voicelink

from cogs.listeners import Listeners


def make_listener():
    """Build only the listener state used by these tests, without starting background tasks."""
    listeners = Listeners.__new__(Listeners)
    listeners._stuck_recovery_attempted = {}
    return listeners


def make_track(track_id, identifier, uri, title="Test Song"):
    return voicelink.Track(
        track_id=track_id,
        info={
            "identifier": identifier,
            "title": title,
            "author": "Test Artist",
            "length": 180000,
            "isStream": False,
            "uri": uri,
            "artworkUrl": None,
            "sourceName": "youtube",
            "isSeekable": True,
            "position": 0,
        },
    )


@pytest.mark.asyncio
async def test_node_ignores_player_event_without_guild_id():
    """Plugin/session events without guildId must not crash the websocket task."""
    node = voicelink.Node.__new__(voicelink.Node)
    node._players = {}
    node._logger = MagicMock()

    await node._handle_payload({"op": "event", "type": "PlayerConnectedEvent"})


@pytest.mark.asyncio
async def test_stuck_recovery_does_not_replay_same_source_with_new_encoded_id():
    """A new Lavalink encoding of the same YouTube video is not a real fallback."""
    listeners = make_listener()

    player = MagicMock()
    player.guild.id = 12345
    player._node = MagicMock()
    player._track_is_stuck = True
    player._current = None
    player.position = 10000
    player.get_tracks = AsyncMock()
    player.play = AsyncMock()
    player.change_node = AsyncMock()
    player.do_next = AsyncMock()

    original = make_track(
        "encoded-original", "same-video-id",
        "https://www.youtube.com/watch?v=same-video-id",
    )
    same_source_new_encoding = make_track(
        "encoded-refreshed", "same-video-id",
        "https://www.youtube.com/watch?v=same-video-id",
    )
    player._current = original
    player.get_tracks.return_value = [same_source_new_encoding]

    with patch.dict(voicelink.NodePool._nodes, {}, clear=True), patch(
        "music_bot.services.resolver_service.AudioResolver.search",
        new=AsyncMock(return_value=[]),
    ):
        await listeners.on_voicelink_track_stuck(player, original)

    player.play.assert_not_awaited()
    player.do_next.assert_awaited_once()
    assert player._current is None
    assert player._track_is_stuck is False


@pytest.mark.asyncio
async def test_stuck_recovery_accepts_a_different_source_candidate():
    """A genuinely different media identifier may be used for one recovery attempt."""
    listeners = make_listener()

    player = MagicMock()
    player.guild.id = 12345
    player._node = MagicMock()
    player._track_is_stuck = True
    player.position = 10000
    player.change_node = AsyncMock()
    player.do_next = AsyncMock()

    original = make_track(
        "encoded-original", "original-video",
        "https://www.youtube.com/watch?v=original-video",
    )
    player._current = original
    alternative = make_track(
        "encoded-alternative", "alternative-video",
        "https://www.youtube.com/watch?v=alternative-video",
        title="Alternative Song",
    )
    player.get_tracks = AsyncMock(side_effect=[[original], [alternative]])
    player.play = AsyncMock()

    with patch.dict(voicelink.NodePool._nodes, {}, clear=True), patch(
        "music_bot.services.resolver_service.AudioResolver.search",
        new=AsyncMock(return_value=[]),
    ):
        await listeners.on_voicelink_track_stuck(player, original)

    player.play.assert_awaited_once_with(alternative, start=0)
    player.do_next.assert_not_awaited()
    assert player._track_is_stuck is False



@pytest.mark.asyncio
async def test_stale_stuck_event_does_not_clear_newer_track():
    """A delayed event for an old track must not interrupt the current track."""
    listeners = make_listener()
    player = MagicMock()
    player.guild.id = 12345
    player._track_is_stuck = True
    player.do_next = AsyncMock()
    player.get_tracks = AsyncMock()
    player.play = AsyncMock()

    old_track = make_track(
        "old-encoded", "old-video",
        "https://www.youtube.com/watch?v=old-video",
    )
    current_track = make_track(
        "current-encoded", "current-video",
        "https://www.youtube.com/watch?v=current-video",
    )
    player._current = current_track

    await listeners.on_voicelink_track_stuck(player, old_track)

    assert player._current is current_track
    assert player._track_is_stuck is False
    player.do_next.assert_not_awaited()
    player.get_tracks.assert_not_awaited()

@pytest.mark.asyncio
async def test_do_next_skips_a_track_that_failed_to_start():
    """A failed play() must not fall through and be announced as Now Playing."""
    bot = MagicMock()
    player = voicelink.Player.__new__(voicelink.Player)
    player._bot = bot
    player._guild = MagicMock()
    player._guild.id = 12345
    player._guild.name = "Test Guild"
    player._guild.me.voice = MagicMock(channel=MagicMock())
    player.channel = MagicMock()
    player._node = MagicMock()
    player._logger = MagicMock()
    player._is_connected = True
    player._paused = False
    player._current = None
    player._track_is_stuck = False
    player._processing_next = False
    player._volume = 80
    player.settings = {}
    player.queue = voicelink.Queue(size=10, allow_duplicate=True, get_msg=lambda *args: "")
    player.pause_votes = set()
    player.resume_votes = set()
    player.skip_votes = set()
    player.previous_votes = set()
    player.shuffle_votes = set()
    player.stop_votes = set()
    player._ipc_client = None
    player._ipc_connection = False
    player.context = MagicMock()
    player.context.send = AsyncMock()
    player.invoke_controller = AsyncMock()
    player.start_progress_ticker = MagicMock()
    player.update_voice_status = AsyncMock()

    requester = MagicMock()
    requester.bot = True
    failed_track = make_track("failed", "failed-id", "https://example.com/failed")
    next_track = make_track("next", "next-id", "https://example.com/next")
    failed_track.requester = requester
    next_track.requester = requester
    player.queue.put(failed_track)
    player.queue.put(next_track)

    async def play_side_effect(track, **kwargs):
        if track is failed_track:
            raise RuntimeError("Lavalink returned HTTP 500")
        player._current = track
        return track

    player.play = AsyncMock(side_effect=play_side_effect)

    await voicelink.Player.do_next(player)

    assert player.play.await_count == 2
    assert player._current is next_track
    # Controller publication is owned by the TrackStart event, not do_next().
    player.invoke_controller.assert_not_awaited()


@pytest.mark.asyncio
async def test_player_play_sends_clean_lavalink_v4_payload():
    """Verify Player.play sends standard v4 payload track.encoded and never dual encodedTrack."""
    player = voicelink.Player.__new__(voicelink.Player)
    player._node = MagicMock()
    player._voice_state = {}
    player.channel = None
    player._guild = MagicMock()
    player._guild.me.voice = None
    player.loudness_enabled = False
    player.send = AsyncMock()
    player._logger = MagicMock()

    track = make_track("encoded-track-abc", "abc", "https://example.com/abc")

    await player.play(track)

    player.send.assert_awaited_once()
    _, kwargs = player.send.call_args
    sent_data = kwargs.get("data", {})
    assert "track" in sent_data, "Lavalink v4 requires 'track' object in PATCH payload"
    assert sent_data["track"] == {"encoded": "encoded-track-abc"}
    assert "encodedTrack" not in sent_data, "Cannot specify both 'track' and 'encodedTrack' or Lavalink v4 rejects with 400 Bad Request"

