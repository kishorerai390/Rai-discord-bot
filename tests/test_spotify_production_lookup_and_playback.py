"""
Comprehensive Regression Test Suite for Spotify Production Lookup & Playback:
1. Spotify track import with a valid requester.
2. Spotify playlist import with multiple tracks.
3. Missing requester handling (defaults to guild.me / bot.user without raising TypeError).
4. Spotify direct-load failure followed by metadata-based fallback.
5. One unavailable playlist track while the remaining tracks continue.
6. Invalid Spotify URLs.
7. Failed Lavalink track loading with proper error reporting.
8. Voice playback confirmation.
9. Queue consistency after failure.
10. No false 'Playing' notification prior to verified playback.
"""

import asyncio
import urllib.parse
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

import voicelink
from voicelink.exceptions import TrackLoadError
from music_bot.services.spotify_service import SpotifyTrack, SpotifyCollection, SpotifyItemType
from cogs.basic import announce_track


def create_mock_node(bot=None):
    node = voicelink.Node.__new__(voicelink.Node)
    node._bot = bot
    node._logger = MagicMock()
    node._available = True
    node._identifier = "test_node"
    node._rest_uri = "http://127.0.0.1:2333"
    node._session = MagicMock()
    node._websocket = MagicMock()
    node._websocket.closed = False
    node._session_id = "test_session_id"
    return node


def make_mock_track_payload(title="Sample Track", author="Sample Artist", identifier="abc123", encoded="encoded_abc123", uri=None):
    return {
        "encoded": encoded,
        "info": {
            "identifier": identifier,
            "title": title,
            "author": author,
            "length": 180000,
            "isStream": False,
            "uri": uri or f"https://www.youtube.com/watch?v={identifier}",
            "artworkUrl": "https://example.com/artwork.jpg",
            "sourceName": "youtube",
            "isSeekable": True,
            "position": 0,
        }
    }


# =====================================================================
# 1. Spotify track import with a valid requester
# =====================================================================
@pytest.mark.asyncio
async def test_spotify_track_import_with_valid_requester():
    node = create_mock_node()
    requester = MagicMock()
    requester.id = 123456789
    requester.name = "TestUser"
    requester.bot = False

    sp_track = SpotifyTrack(
        id="4cOdK2wGLETKBW3PvgPWqT",
        title="Never Gonna Give You Up",
        artist="Rick Astley",
        url="https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT",
        thumbnail_url="https://i.scdn.co/image/rick.jpg",
        duration_seconds=213,
    )

    with patch("music_bot.services.spotify_service.SpotifyService.resolve_url", new=AsyncMock(return_value=sp_track)):
        # Node returns loadType error on raw Spotify URL, triggering internal fallback
        async def mock_send(method, endpoint):
            raw_ep = urllib.parse.unquote(endpoint)
            if "open.spotify.com" in raw_ep:
                return {"loadType": "error", "data": {"message": "Something went wrong while looking up the track.", "severity": "fault"}}
            elif "ytsearch:" in raw_ep:
                return {
                    "loadType": "search",
                    "data": [make_mock_track_payload("Never Gonna Give You Up", "Rick Astley", "dQw4w9WgXcQ")]
                }
            return {"loadType": "empty", "data": {}}

        node.send = AsyncMock(side_effect=mock_send)

        tracks = await node.get_tracks("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT", requester=requester)
        assert tracks is not None
        assert len(tracks) == 1
        t = tracks[0]
        assert t.title == "Never Gonna Give You Up"
        assert t.author == "Rick Astley"
        assert t.uri == "https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT"
        assert t.thumbnail == "https://i.scdn.co/image/rick.jpg"
        assert t.requester == requester


# =====================================================================
# 2. Spotify playlist import with multiple tracks
# =====================================================================
@pytest.mark.asyncio
async def test_spotify_playlist_import_with_multiple_tracks():
    node = create_mock_node()
    requester = MagicMock()
    requester.id = 987654321

    t1 = SpotifyTrack(id="t1", title="Song One", artist="Artist A", url="https://open.spotify.com/track/t1")
    t2 = SpotifyTrack(id="t2", title="Song Two", artist="Artist B", url="https://open.spotify.com/track/t2")
    t3 = SpotifyTrack(id="t3", title="Song Three", artist="Artist C", url="https://open.spotify.com/track/t3")

    collection = SpotifyCollection(
        type=SpotifyItemType.PLAYLIST,
        id="p123",
        title="Top Hits",
        author_or_artist="Spotify Curator",
        url="https://open.spotify.com/playlist/p123",
        total_tracks=3,
        tracks=[t1, t2, t3],
    )

    with patch("music_bot.services.spotify_service.SpotifyService.resolve_url", new=AsyncMock(return_value=collection)):
        async def mock_send(method, endpoint):
            raw_ep = urllib.parse.unquote(endpoint)
            if "open.spotify.com" in raw_ep:
                return {"loadType": "error", "data": {"message": "Something went wrong while looking up the track.", "severity": "fault"}}
            elif "Song One" in raw_ep:
                return {"loadType": "search", "data": [make_mock_track_payload("Song One", "Artist A", "id1")]}
            elif "Song Two" in raw_ep:
                return {"loadType": "search", "data": [make_mock_track_payload("Song Two", "Artist B", "id2")]}
            elif "Song Three" in raw_ep:
                return {"loadType": "search", "data": [make_mock_track_payload("Song Three", "Artist C", "id3")]}
            return {"loadType": "empty", "data": {}}

        node.send = AsyncMock(side_effect=mock_send)

        res = await node.get_tracks("https://open.spotify.com/playlist/p123", requester=requester)
        assert isinstance(res, voicelink.Playlist)
        assert res.name == "Top Hits"
        assert len(res.tracks) == 3
        assert res.tracks[0].title == "Song One"
        assert res.tracks[1].title == "Song Two"
        assert res.tracks[2].title == "Song Three"
        for trk in res.tracks:
            assert trk.requester == requester


# =====================================================================
# 3. Missing requester handling
# =====================================================================
@pytest.mark.asyncio
async def test_missing_requester_handling():
    mock_bot = MagicMock()
    mock_bot.user = MagicMock()
    mock_bot.user.id = 999
    node = create_mock_node(bot=mock_bot)

    node.send = AsyncMock(return_value={
        "loadType": "track",
        "data": make_mock_track_payload("Song X", "Artist X", "x123")
    })

    # Call node.get_tracks with NO requester passed
    tracks = await node.get_tracks("https://www.youtube.com/watch?v=x123")
    assert tracks is not None
    assert tracks[0].requester == mock_bot.user

    # In Player:
    player = voicelink.Player.__new__(voicelink.Player)
    mock_guild = MagicMock()
    mock_guild.me = MagicMock()
    player._guild = mock_guild
    player._bot = mock_bot
    player._node = node
    player._logger = MagicMock()

    # Call player.get_tracks with NO requester passed
    player_tracks = await player.get_tracks("https://www.youtube.com/watch?v=x123")
    assert player_tracks is not None
    assert player_tracks[0].requester == mock_guild.me


# =====================================================================
# 4. Spotify direct-load failure followed by metadata-based fallback
# =====================================================================
@pytest.mark.asyncio
async def test_spotify_direct_load_failure_followed_by_metadata_fallback():
    node = create_mock_node()
    requester = MagicMock()

    sp_track = SpotifyTrack(
        id="track_direct_fail",
        title="Blinding Lights",
        artist="The Weeknd",
        url="https://open.spotify.com/track/track_direct_fail",
    )

    with patch("music_bot.services.spotify_service.SpotifyService.resolve_url", new=AsyncMock(return_value=sp_track)):
        # Node returns loadType "error" severity "fault" for Spotify URL
        async def mock_send(method, endpoint):
            raw_ep = urllib.parse.unquote(endpoint)
            if "open.spotify.com" in raw_ep:
                return {"loadType": "error", "data": {"message": "Something went wrong while looking up the track.", "severity": "fault"}}
            if "Blinding Lights" in raw_ep:
                return {"loadType": "search", "data": [make_mock_track_payload("Blinding Lights", "The Weeknd", "4NRXx6U8ABQ")]}
            return {"loadType": "empty", "data": {}}

        node.send = AsyncMock(side_effect=mock_send)

        # Must not raise TrackLoadError; must smoothly fallback and return track
        tracks = await node.get_tracks("https://open.spotify.com/track/track_direct_fail", requester=requester)
        assert tracks is not None
        assert len(tracks) == 1
        assert tracks[0].title == "Blinding Lights"
        assert tracks[0].author == "The Weeknd"


# =====================================================================
# 5. One unavailable playlist track while the remaining tracks continue
# =====================================================================
@pytest.mark.asyncio
async def test_one_unavailable_playlist_track_while_remaining_tracks_continue():
    node = create_mock_node()
    requester = MagicMock()

    t1 = SpotifyTrack(id="t1", title="Available Song 1", artist="Artist 1")
    t2 = SpotifyTrack(id="t2", title="Deleted Regional Song", artist="Artist 2")
    t3 = SpotifyTrack(id="t3", title="Available Song 3", artist="Artist 3")

    collection = SpotifyCollection(
        type=SpotifyItemType.PLAYLIST,
        id="plist_partial",
        title="Resilient Playlist",
        author_or_artist="DJ",
        total_tracks=3,
        tracks=[t1, t2, t3],
    )

    with patch("music_bot.services.spotify_service.SpotifyService.resolve_url", new=AsyncMock(return_value=collection)):
        async def mock_send(method, endpoint):
            raw_ep = urllib.parse.unquote(endpoint)
            if "open.spotify.com" in raw_ep:
                return {"loadType": "error", "data": {"message": "Something went wrong while looking up the track.", "severity": "fault"}}
            elif "Available Song 1" in raw_ep:
                return {"loadType": "search", "data": [make_mock_track_payload("Available Song 1", "Artist 1", "s1")]}
            elif "Deleted Regional Song" in raw_ep:
                # Returns empty search - unresolvable audio source
                return {"loadType": "empty", "data": []}
            elif "Available Song 3" in raw_ep:
                return {"loadType": "search", "data": [make_mock_track_payload("Available Song 3", "Artist 3", "s3")]}
            return {"loadType": "empty", "data": {}}

        node.send = AsyncMock(side_effect=mock_send)

        res = await node.get_tracks("https://open.spotify.com/playlist/plist_partial", requester=requester)
        assert isinstance(res, voicelink.Playlist)
        # Playlist should have 2 tracks (t1, t3), t2 gracefully omitted without error
        assert len(res.tracks) == 2
        assert res.tracks[0].title == "Available Song 1"
        assert res.tracks[1].title == "Available Song 3"


# =====================================================================
# 6. Invalid Spotify URLs
# =====================================================================
@pytest.mark.asyncio
async def test_invalid_spotify_urls():
    node = create_mock_node()
    requester = MagicMock()

    # Mock SpotifyService returning None for invalid URL
    with patch("music_bot.services.spotify_service.SpotifyService.resolve_url", new=AsyncMock(return_value=None)):
        node.send = AsyncMock(return_value={
            "loadType": "error",
            "data": {"message": "Something went wrong while looking up the track.", "severity": "fault"}
        })

        with pytest.raises(TrackLoadError) as exc_info:
            await node.get_tracks("https://open.spotify.com/track/invalid_nonexistent_id", requester=requester)
        assert "Could not resolve Spotify URL" in str(exc_info.value)


# =====================================================================
# 7. Failed Lavalink track loading with proper error reporting
# =====================================================================
@pytest.mark.asyncio
async def test_failed_lavalink_track_loading():
    node = create_mock_node()
    requester = MagicMock()

    # When query is NOT a Spotify URL and Lavalink returns loadType error
    node.send = AsyncMock(return_value={
        "loadType": "error",
        "data": {"message": "Audio stream copyright blocked", "severity": "common"}
    })

    with pytest.raises(TrackLoadError) as exc_info:
        await node.get_tracks("https://www.youtube.com/watch?v=blocked_track", requester=requester)
    assert "Audio stream copyright blocked" in str(exc_info.value)
    assert "[common]" in str(exc_info.value)


# =====================================================================
# 8. Voice playback confirmation
# =====================================================================
@pytest.mark.asyncio
async def test_voice_playback_confirmation():
    from cogs.listeners import Listeners
    bot = MagicMock()
    listeners_cog = Listeners(bot)

    player = MagicMock()
    player.context = AsyncMock()
    player.guild.id = 1111
    # Model a real Player state: a MagicMock's unset attributes are MagicMocks,
    # which cannot be used in the numeric announcement throttle comparison.
    player._last_announced_ts = 0.0

    track = MagicMock()
    track.title = "Verified Song"
    track.uri = "https://example.com/song"
    track.author = "Verified Artist"
    track.formatted_length = "03:45"
    player.current = track
    player.is_playing = True

    # When Lavalink sends TrackStartEvent, listener schedules the verified
    # now-playing announcement; wait for its intentional 2-second validation.
    await listeners_cog.on_voicelink_track_start(player, track)
    await asyncio.sleep(2.1)

    # Verify that the active playback confirmation is dispatched.
    player.context.send.assert_called_once()
    sent_text = player.context.send.call_args[0][0]
    assert "Now Playing" in sent_text
    assert "Verified Song" in sent_text


# =====================================================================
# 9. Queue consistency after failure
# =====================================================================
@pytest.mark.asyncio
async def test_queue_consistency_after_failure():
    player = voicelink.Player.__new__(voicelink.Player)
    mock_guild = MagicMock()
    mock_guild.name = "Test Guild"
    mock_guild.id = 5555
    mock_guild.me.voice = MagicMock()
    player._guild = mock_guild
    player.channel = MagicMock()
    player._logger = MagicMock()
    player._bot = MagicMock()
    player.context = AsyncMock()
    player._paused = False
    player._current = None
    player._is_connected = True
    player._track_is_stuck = False
    player.pause_votes = set()
    player.resume_votes = set()
    player.skip_votes = set()
    player.previous_votes = set()
    player.shuffle_votes = set()
    player.stop_votes = set()
    player.settings = {'controller': False, 'autoplay': False}
    player._ipc_client = MagicMock()
    player._ipc_client._is_connected = False
    player._ipc_connection = None
    player._volume = 100

    # Queue with 2 tracks: track 1 fails, track 2 succeeds
    track1 = MagicMock()
    track1.title = "Failing Track"
    track1.position = 0
    track1.requester.bot = True

    track2 = MagicMock()
    track2.title = "Succeeding Track"
    track2.position = 0
    track2.requester.bot = True

    player.queue = voicelink.Queue(size=100, allow_duplicate=True, get_msg=lambda *a: "")
    player.queue.put(track1)
    player.queue.put(track2)

    play_count = 0
    async def mock_play(t, start=0):
        nonlocal play_count
        play_count += 1
        if t == track1:
            raise RuntimeError("Audio codec decoding error in Lavalink")
        player._current = t

    player.play = AsyncMock(side_effect=mock_play)
    player.invoke_controller = AsyncMock()
    player.update_voice_status = AsyncMock()

    # Run do_next(): it encounters failure on track 1, notifies context, and proceeds to track 2
    await player.do_next()

    # Track 1 failed and error message was sent
    player.context.send.assert_called()
    err_text = player.context.send.call_args[0][0]
    assert "Playback Failed" in err_text
    assert "Failing Track" in err_text

    # Player proceeded to track 2 successfully
    assert player._current == track2
    assert player.queue.is_empty


# =====================================================================
# 10. No false 'Playing' notification
# =====================================================================
@pytest.mark.asyncio
async def test_no_false_playing_notification():
    ctx = MagicMock()
    track = MagicMock()
    track.title = "Premature Song"
    track.author = "Premature Artist"
    track.uri = "https://open.spotify.com/track/premature"
    track.formatted_length = "04:15"

    with patch("cogs.basic.dispatch_message", new=AsyncMock()) as mock_dispatch:
        # Case A: When queued is False (track is starting, not yet verified playing)
        result = await announce_track(ctx, track, queued=False)
        assert result is None
        mock_dispatch.assert_not_called()

    with patch("cogs.basic.dispatch_message", new=AsyncMock()) as mock_dispatch:
        # Case B: When queued is True (track is placed in queue behind another song)
        await announce_track(ctx, track, queued=True)
        mock_dispatch.assert_called_once()
        sent_msg = mock_dispatch.call_args[0][1]
        assert "**Playing:**" not in sent_msg
        assert "Queued:" in sent_msg
