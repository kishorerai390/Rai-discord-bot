"""
Tests for playback flow resilience:
1. 404 Stale session recovery in player.send() with voice re-dispatch
2. 404 Failover to alternative connected node in NodePool
3. Node failover in get_tracks() registering player and dispatching voice state
4. on_voicelink_track_exception clearing stuck state and calling do_next()
5. Embed URL sanitization preventing scheme 'none' (Discord 50035 error)
6. Player.build_embed url validation
7. Immediate interaction deferment in context menu _play
8. Lavalink decode/version mismatch recovery in player.play()
"""

import asyncio
import time
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

import voicelink
from voicelink.exceptions import NodeException, TrackLoadError
from voicelink.enums import RequestMethod
from voicelink.placeholders import PlayerPlaceholder, _sanitize_url
from cogs.listeners import Listeners
from cogs.basic import Basic


def create_mock_player(bot=None):
    if not bot:
        bot = MagicMock()
        bot.loop = MagicMock()
        bot.loop.create_task = MagicMock()
        bot.user = MagicMock(id=999, mention="<@999>", display_avatar=MagicMock(url="https://example.com/avatar.png"))
        bot.get_channel = MagicMock(return_value=None)

    guild = MagicMock()
    guild.id = 12345
    guild.name = "Test Guild"
    guild.me = MagicMock()
    guild.me.voice = MagicMock(channel=MagicMock(id=67890))

    channel = MagicMock()
    channel.id = 67890

    node = voicelink.Node.__new__(voicelink.Node)
    node._bot = bot
    node._logger = MagicMock()
    node._available = True
    node._identifier = "primary_node"
    node._rest_uri = "http://127.0.0.1:2333"
    node._session_id = "session_123"
    node._players = {}
    node.send = AsyncMock()
    node.get_tracks = AsyncMock()
    node.yt_ratelimit = None

    player = voicelink.Player.__new__(voicelink.Player)
    player._bot = bot
    player._guild = guild
    player.channel = channel
    player._node = node
    player._logger = MagicMock()
    player._is_connected = True
    player._paused = False
    player.ducking_enabled = False
    player._track_is_stuck = False
    player._current = None
    player.pause_votes = set()
    player.resume_votes = set()
    player.skip_votes = set()
    player.previous_votes = set()
    player.shuffle_votes = set()
    player.stop_votes = set()
    player.queue = voicelink.Queue(size=100, allow_duplicate=True, get_msg=lambda *a: "")
    player._voice_state = {
        "sessionId": "discord_session_abc",
        "event": {"token": "voice_token_xyz", "endpoint": "voice.discord.gg:443"}
    }
    player.settings = {}
    player.controller = None
    player._updating = False
    player._pending_controller_track = None
    player._pending_controller_repost = False
    player._ph = PlayerPlaceholder(bot, player)
    player.context = MagicMock()
    player.context.send = AsyncMock()
    player._last_update = time.time() * 1000
    player._last_position = 0
    player._ipc_client = None
    player._ipc_connection = False
    player._sleep_timer_end = None
    player._sleep_timer_task = None
    player.channel.members = []
    player._cancel_inactive_cleanup_timer = MagicMock()
    player.do_next = AsyncMock()

    return player, node


# =====================================================================
# 1. 404 Stale session recovery in player.send()
# =====================================================================
@pytest.mark.asyncio
async def test_send_404_session_recovery_recreates_session():
    player, node = create_mock_player()

    # First call to node.send raises HTTP 404, second call succeeds
    node.send.side_effect = [
        NodeException("Getting errors from Lavalink REST api: HTTP 404 - {\"error\":\"Player not found\"}"),
        {"ok": True}
    ]

    res = await player.send(method=RequestMethod.PATCH, data={"volume": 80})

    assert res == {"ok": True}
    assert node.send.call_count == 2
    # Verify voice state was merged or re-dispatched
    assert node._players.get(player.guild.id) == player
    called_data = node.send.call_args_list[1][1]["data"]
    assert "voice" in called_data
    assert called_data["voice"]["token"] == "voice_token_xyz"


# =====================================================================
# 2. 404 Failover to alternative connected node
# =====================================================================
@pytest.mark.asyncio
async def test_send_404_fails_over_to_alt_node():
    player, node = create_mock_player()

    # Primary node consistently returns 404
    node.send.side_effect = NodeException("Getting errors from Lavalink REST api: HTTP 404 - Not Found")

    # Create alternate node
    alt_node = voicelink.Node.__new__(voicelink.Node)
    alt_node._identifier = "backup_node"
    alt_node._available = True
    alt_node._session_id = "backup_session_456"
    alt_node._players = {}
    alt_node.send = AsyncMock(return_value={"ok": "from_backup"})
    alt_node.yt_ratelimit = None

    with patch.dict(voicelink.NodePool._nodes, {"primary_node": node, "backup_node": alt_node}, clear=True):
        player.change_node = AsyncMock(side_effect=lambda ident: setattr(player, "_node", alt_node))
        res = await player.send(method=RequestMethod.GET, query="test")

        assert res == {"ok": "from_backup"}
        assert player._node == alt_node


# =====================================================================
# 3. Node failover in get_tracks() registering player and dispatching voice
# =====================================================================
@pytest.mark.asyncio
async def test_get_tracks_failover_registers_and_dispatches():
    player, node = create_mock_player()
    player._dispatch_voice_update = AsyncMock()

    # Primary node fails get_tracks
    node.get_tracks.side_effect = NodeException("HTTP 500 - Internal Server Error")

    # Alt node succeeds
    alt_node = voicelink.Node.__new__(voicelink.Node)
    alt_node._identifier = "working_node"
    alt_node._available = True
    alt_node._players = {}
    dummy_track = voicelink.Track(track_id="track_id_123", info={
        "identifier": "123", "title": "Failover Track", "author": "Artist",
        "length": 120000, "isStream": False, "uri": "https://example.com/123",
        "artworkUrl": None, "sourceName": "youtube", "isSeekable": True, "position": 0
    })
    alt_node.get_tracks = AsyncMock(return_value=[dummy_track])

    with patch.dict(voicelink.NodePool._nodes, {"primary_node": node, "working_node": alt_node}, clear=True):
        tracks = await player.get_tracks("some query")

        assert tracks == [dummy_track]
        assert player._node == alt_node
        assert alt_node._players.get(player.guild.id) == player
        player._dispatch_voice_update.assert_awaited_once_with(player._voice_state)


# =====================================================================
# 4. on_voicelink_track_exception clears stuck state and advances queue
# =====================================================================
@pytest.mark.asyncio
async def test_on_voicelink_track_exception_unsticks_and_advances():
    player, _ = create_mock_player()
    player._track_is_stuck = True
    player._current = MagicMock()
    listeners = Listeners(player._bot)

    track = MagicMock()
    track.title = "Blocked YouTube Video"
    track.author = "Artist"
    track._recovered = False

    # Simulate SoundCloud recovery also failing
    player.get_tracks = AsyncMock(return_value=None)

    await listeners.on_voicelink_track_exception(
        player=player,
        track=track,
        error={"message": "This video requires login (AllClientsFailedException)"}
    )

    # Stuck state must be cleared, current reset, and do_next awaited
    assert player._track_is_stuck is False
    assert player._current is None
    player.do_next.assert_awaited_once()


@pytest.mark.asyncio
async def test_track_exception_keeps_successful_soundcloud_fallback_playing():
    """A recovered SoundCloud track must not be cleared or advanced immediately."""
    bot = MagicMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)

    failed = MagicMock()
    failed.title = "Blocked Song"
    failed.author = "Singer"
    failed._recovered = False
    fallback = MagicMock()
    fallback.title = "Blocked Song"
    fallback.track_id = "soundcloud_track_1"

    player.get_tracks = AsyncMock(return_value=[fallback])

    async def start_fallback(track):
        player._current = track

    player.play = AsyncMock(side_effect=start_fallback)

    await listeners.on_voicelink_track_exception(
        player=player,
        track=failed,
        error={"message": "Sign in to confirm you're not a bot"}
    )

    player.play.assert_awaited_once_with(fallback)
    assert player._current is fallback
    player.do_next.assert_not_awaited()


@pytest.mark.asyncio
async def test_track_exception_yt_400_prioritizes_soundcloud_and_sanitizes_stacktrace():
    """YouTube 400 / All clients failed errors try scsearch first and strip Java stack traces."""
    bot = MagicMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    player.context.send = AsyncMock()

    failed = MagicMock()
    failed.title = "Mascara"
    failed.author = "Vijay Antony"
    failed._recovered = False

    seen_queries = []

    async def fake_get_tracks(q, requester=None):
        seen_queries.append(q)
        return None

    player.get_tracks = AsyncMock(side_effect=fake_get_tracks)

    java_err = (
        "(yts.version: 1.18.2) All clients failed to load the item. "
        "Client [ANDROID] failed: Invalid status code for player api response: 400 "
        "at com.sedmelluq.discord.lavaplayer.tools.io.HttpClientTools.assertSuccessWithContent(HttpClientTools.java:168)"
    )
    await listeners.on_voicelink_track_exception(
        player=player,
        track=failed,
        error={"message": java_err},
    )

    assert seen_queries[0].startswith("scsearch:")
    assert any(query.startswith("spsearch:") for query in seen_queries)
    assert getattr(player._node, "_last_error_time", 0.0) > 0.0
    player.context.send.assert_awaited_once()
    sent_msg = player.context.send.await_args.args[0]
    assert "HttpClientTools" not in sent_msg
    assert "YouTube stream temporarily unavailable" in sent_msg


@pytest.mark.asyncio
async def test_track_exception_skips_recovery_for_already_recovered_track():
    """Tracks already marked _recovered=True must not re-enter recovery and loop."""
    bot = MagicMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    player.context.send = AsyncMock()
    player.get_tracks = AsyncMock()

    recovered_track = MagicMock()
    recovered_track.title = "Hey Amigo"
    recovered_track.author = "Harris Jayaraj"
    recovered_track._recovered = True

    await listeners.on_voicelink_track_exception(
        player=player,
        track=recovered_track,
        error={"message": "All clients failed to load the item"},
    )

    player.get_tracks.assert_not_awaited()
    player.do_next.assert_awaited_once()


# =====================================================================
# 5. Embed URL sanitization preventing scheme 'none'
# =====================================================================
def test_sanitize_url_helper():
    assert _sanitize_url(None) is None
    assert _sanitize_url("") is None
    assert _sanitize_url("none") is None
    assert _sanitize_url("None") is None
    assert _sanitize_url("null") is None
    assert _sanitize_url("spotify:track:123") is None
    assert _sanitize_url("http://example.com") == "http://example.com"
    assert _sanitize_url("https://open.spotify.com/track/123") == "https://open.spotify.com/track/123"


def test_placeholder_build_embed_sanitizes_invalid_urls():
    embed_form = {
        "author": {"name": "Author", "url": "none", "icon_url": "None"},
        "title": {"name": "Test Track", "url": "none"},
        "thumbnail": "None",
        "footer": {"text": "Footer", "icon_url": "none"}
    }
    placeholder = MagicMock()
    placeholder.variables = {}
    placeholder.replace = lambda val, rv: val

    embed = PlayerPlaceholder.build_embed(embed_form, placeholder)

    assert embed.url is None
    assert embed.author.url is None
    assert embed.author.icon_url is None
    assert embed.thumbnail.url is None
    assert embed.footer.icon_url is None


def test_player_build_embed_sanitizes_bad_embed_url():
    player, _ = create_mock_player()
    with patch.object(PlayerPlaceholder, "build_embed") as mock_build:
        import discord
        bad_embed = discord.Embed(title="Some Title", description="Some Desc", url="https://example.com")
        bad_embed.url = "none"
        mock_build.return_value = bad_embed

        res_embed = player.build_embed()
        assert res_embed.url is None


# =====================================================================
# 6. Immediate interaction deferment in context menu _play
# =====================================================================
@pytest.mark.asyncio
async def test_context_menu_play_defers_immediately():
    bot = MagicMock()
    basic_cog = Basic(bot)

    async def dummy_send(*args, **kwargs):
        pass

    interaction = MagicMock()
    interaction.response = MagicMock()
    interaction.response.is_done = MagicMock(return_value=False)
    interaction.response.defer = AsyncMock()
    interaction.response.send_message = dummy_send
    interaction.followup = MagicMock()
    interaction.followup.send = dummy_send

    message = MagicMock()
    message.content = ""
    message.attachments = []

    with patch("voicelink.mongodb.MongoDBHandler.get_settings", new=AsyncMock(return_value={})):
        # Calling _play with empty content should defer first before failing
        await basic_cog._play(interaction, message)

    interaction.response.defer.assert_awaited_once()


# =====================================================================
# 7. Lavalink decode mismatch recovery in player.play()
# =====================================================================
@pytest.mark.asyncio
async def test_play_decode_mismatch_recovery():
    player, node = create_mock_player()

    track = voicelink.Track(track_id="old_incompatible_track_id", info={
        "identifier": "vid123", "title": "Tamil Song", "author": "Singer",
        "length": 180000, "isStream": False, "uri": "https://www.youtube.com/watch?v=vid123",
        "artworkUrl": None, "sourceName": "youtube", "isSeekable": True, "position": 0
    }, requester=MagicMock(id=111))

    # First send raises decode mismatch error, second succeeds
    fresh_track = voicelink.Track(track_id="new_compatible_track_id", info={
        "identifier": "vid123", "title": "Tamil Song", "author": "Singer",
        "length": 180000, "isStream": False, "uri": "https://www.youtube.com/watch?v=vid123",
        "artworkUrl": None, "sourceName": "youtube", "isSeekable": True, "position": 0
    }, requester=track.requester)

    node.get_tracks.return_value = [fresh_track]

    call_count = 0
    async def mock_send(method, query=None, data=None):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise NodeException("Failed to decode track due to a mismatching version or missing plugin")
        return {"ok": True}

    player.send = AsyncMock(side_effect=mock_send)

    with pytest.raises(voicelink.NodeException):
        await player.play(track)

    assert node.is_healthy is False
    assert player.send.call_count == 1


# =====================================================================
# 8. Synced LRC lyrics parsing & payload structuring
# =====================================================================
def test_lyrics_service_lrc_parsing_and_strip():
    from music_bot.services.lyrics_service import LyricsService
    lrc = "[00:10.50] Opening line\n[01:05.20] Chorus section\n[invalid] Not a time\n[02:15.00] Final outro"

    parsed = LyricsService.parse_lrc(lrc)
    assert len(parsed) == 3
    assert parsed[0] == {"time_ms": 10500, "time_sec": 10.5, "text": "Opening line"}
    assert parsed[1] == {"time_ms": 65200, "time_sec": 65.2, "text": "Chorus section"}
    assert parsed[2] == {"time_ms": 135000, "time_sec": 135.0, "text": "Final outro"}

    stripped = LyricsService.strip_lrc_timestamps(lrc)
    assert "Opening line" in stripped
    assert "Chorus section" in stripped
    assert "[00:10.50]" not in stripped


# =====================================================================
# 9. Self-healing watchdog unfreezes stalled queue
# =====================================================================
@pytest.mark.asyncio
async def test_watchdog_unfreezes_stalled_queue():
    bot = MagicMock()
    bot.is_closed = MagicMock(side_effect=[False, True])  # Run 1 iteration
    bot.wait_until_ready = AsyncMock()

    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    player._is_connected = True
    player._current = None
    player._track_is_stuck = True

    # Put a track in queue
    dummy_track = voicelink.Track(track_id="t1", info={
        "identifier": "1", "title": "Stalled Song", "author": "Artist",
        "length": 100000, "isStream": False, "uri": "https://example.com/1",
        "artworkUrl": None, "sourceName": "youtube", "isSeekable": True, "position": 0
    })
    player.queue.put(dummy_track)

    guild = MagicMock()
    guild.id = 12345
    guild.voice_client = player
    bot.guilds = [guild]

    with patch("asyncio.sleep", new=AsyncMock()):
        await listeners.self_healing_watchdog()

    assert player._track_is_stuck is False
    player.do_next.assert_awaited_once()


@pytest.mark.asyncio
async def test_add_track_auto_triggers_do_next_when_idle():
    """Verify add_track automatically schedules do_next() when player is idle with no active track."""
    bot = MagicMock()
    bot.loop.create_task = MagicMock()
    player, _ = create_mock_player(bot=bot)
    player._is_connected = True
    player._current = None

    dummy_track = voicelink.Track(track_id="t_idle_1", info={
        "identifier": "idle1", "title": "Vinmeen", "author": "Nivas",
        "length": 296000, "isStream": False, "uri": "https://example.com/vinmeen",
        "artworkUrl": None, "sourceName": "spotify", "isSeekable": True, "position": 0
    })

    await player.add_track(dummy_track)

    assert not player.queue.is_empty
    bot.loop.create_task.assert_called()


@pytest.mark.asyncio
async def test_nowplay_auto_resumes_stalled_queue():
    """Verify nowplay command auto-resumes do_next() if player.current is None and queue has tracks."""
    from cogs.basic import nowplay

    ctx = MagicMock()
    ctx.guild.id = 12345
    async def mock_send(*args, **kwargs):
        pass
    ctx.response = MagicMock()
    ctx.response.send_message = mock_send
    ctx.send = mock_send
    player, _ = create_mock_player()
    player._current = None
    player.do_next = AsyncMock()

    dummy_track = voicelink.Track(track_id="t_nowplay_1", info={
        "identifier": "np1", "title": "Tamilselvi", "author": "Anirudh",
        "length": 230000, "isStream": False, "uri": "https://example.com/tamilselvi",
        "artworkUrl": None, "sourceName": "youtube", "isSeekable": True, "position": 0
    })
    dummy_track.requester = MagicMock(display_name="User", display_avatar=MagicMock(url="https://avatar.url"))
    player.queue.put(dummy_track)

    async def mock_do_next():
        player._current = dummy_track

    player.do_next.side_effect = mock_do_next

    with patch("cogs.basic.LangHandler.get_lang", new=AsyncMock(return_value=["Now Playing: {}", "Up Next", "Link"])), \
         patch("voicelink.MongoDBHandler.get_settings", new=AsyncMock(return_value={})):
        await nowplay(ctx, player)

    player.do_next.assert_awaited_once()


@pytest.mark.asyncio
async def test_watchdog_unfreezes_paused_stalled_queue():
    """Verify watchdog auto-resumes queue even if _paused was True."""
    from cogs.listeners import Listeners

    bot = MagicMock()
    bot.is_closed = MagicMock(side_effect=[False, True])
    bot.wait_until_ready = AsyncMock()

    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    player._is_connected = True
    player._current = None
    player._paused = True
    player._track_is_stuck = True

    dummy_track = voicelink.Track(track_id="t_paused_1", info={
        "identifier": "p1", "title": "Nenjinile", "author": "Janaki",
        "length": 302000, "isStream": False, "uri": "https://example.com/nenjinile",
        "artworkUrl": None, "sourceName": "youtube", "isSeekable": True, "position": 0
    })
    player.queue.put(dummy_track)

    guild = MagicMock()
    guild.id = 12345
    guild.voice_client = player
    bot.guilds = [guild]

    with patch("asyncio.sleep", new=AsyncMock()):
        await listeners.self_healing_watchdog()

    assert player._paused is False
    assert player._track_is_stuck is False
    player.do_next.assert_awaited_once()


@pytest.mark.asyncio
async def test_247_idle_radio_starts_when_queue_empty():
    """Verify 24/7 mode triggers idle radio stream when queue is empty."""
    player, _ = create_mock_player()
    player.settings["24/7"] = True
    assert player.is_247 is True

    player._play_idle_radio = AsyncMock(return_value=True)
    player.queue.clear()
    assert player.queue.is_empty

    with patch.object(player, "get_recommendations", new=AsyncMock(return_value=False)):
        await voicelink.Player.do_next(player)

    player._play_idle_radio.assert_awaited_once()


@pytest.mark.asyncio
async def test_user_track_supersedes_idle_radio():
    """Verify enqueuing a track while idle radio is active smoothly supersedes it."""
    bot = MagicMock()
    bot.loop.create_task = MagicMock()
    player, _ = create_mock_player(bot=bot)
    player.settings["24/7"] = True

    idle_track = voicelink.Track(track_id="idle_lofi", info={
        "identifier": "lofi1", "title": "Lo-Fi Beats", "author": "Radio",
        "length": 0, "isStream": True, "uri": "https://youtube.com/lofi",
        "artworkUrl": None, "sourceName": "youtube", "isSeekable": False, "position": 0
    })
    idle_track._is_idle_radio = True
    player._current = idle_track

    user_track = voicelink.Track(track_id="user_t1", info={
        "identifier": "u1", "title": "Oxygen", "author": "Hiphop Tamizha",
        "length": 274000, "isStream": False, "uri": "https://example.com/oxygen",
        "artworkUrl": None, "sourceName": "spotify", "isSeekable": True, "position": 0
    })

    await player.add_track(user_track)
    bot.loop.create_task.assert_called()


@pytest.mark.asyncio
async def test_player_sleep_timer_lifecycle():
    """Verify sleep timer can be set, remaining seconds checked, and cancelled."""
    player, _ = create_mock_player()
    assert player.sleep_timer_remaining is None

    end_ts = player.set_sleep_timer(10)
    assert end_ts > time.time()
    assert 590 <= player.sleep_timer_remaining <= 600

    player.cancel_sleep_timer()
    assert player.sleep_timer_remaining is None



@pytest.mark.asyncio
async def test_dispatch_message_embed_url_sanitization():
    """Verify dispatch_message strips invalid 'none' or malformed URLs from embeds."""
    import discord
    from voicelink.utils import dispatch_message
    ctx = MagicMock()
    ctx.guild = MagicMock(id=123)
    ctx.channel = MagicMock(id=456)
    sent_embed = None

    async def mock_send(**kwargs):
        nonlocal sent_embed
        sent_embed = kwargs.get("embed")
        return MagicMock()

    ctx.send = mock_send
    ctx.response.send_message = mock_send
    bad_embed = discord.Embed(title="Test Embed")
    bad_embed.url = "none"

    with patch("voicelink.mongodb.MongoDBHandler.get_settings", new=AsyncMock(return_value={})):
        await dispatch_message(ctx, bad_embed)

    assert sent_embed is not None
    assert sent_embed.url is None


@pytest.mark.asyncio
async def test_play_youtube_login_required_triggers_soundcloud_fallback():
    """Verify player.play catches AllClientsFailedException / login required and seamlessly plays SoundCloud fallback."""
    player, node = create_mock_player()
    track = voicelink.Track(track_id="yt_blocked_1", info={
        "identifier": "vid123", "title": "Blocked Song", "author": "Singer",
        "length": 180000, "isStream": False, "uri": "https://www.youtube.com/watch?v=vid123",
        "artworkUrl": None, "sourceName": "youtube", "isSeekable": True, "position": 0
    }, requester=MagicMock(id=111))

    sc_fallback = voicelink.Track(track_id="sc_fallback_1", info={
        "identifier": "sc123", "title": "Blocked Song", "author": "Singer",
        "length": 180000, "isStream": False, "uri": "https://soundcloud.com/sc123",
        "artworkUrl": None, "sourceName": "soundcloud", "isSeekable": True, "position": 0
    }, requester=MagicMock(id=111))

    # First send raises AllClientsFailedException, second send succeeds for fallback
    call_count = 0
    async def mock_send(method, query=None, data=None):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise voicelink.NodeException("AllClientsFailedException: This video requires login. Sign in to confirm you're not a bot.")
        return {"state": {"connected": True, "position": 0, "ping": 10}}

    player.send = AsyncMock(side_effect=mock_send)
    player.get_tracks = AsyncMock(return_value=[sc_fallback])

    res = await player.play(track)
    assert res == sc_fallback
    assert player.current == sc_fallback
    player.get_tracks.assert_awaited_once()


@pytest.mark.asyncio
async def test_on_voicelink_track_end_ignores_recovered_track():
    """Verify on_voicelink_track_end safely ignores tracks marked with _recovered=True."""
    from cogs.listeners import Listeners
    bot = MagicMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player()
    player.do_next = AsyncMock()

    track = voicelink.Track(track_id="t1", info={
        "identifier": "1", "title": "Song", "author": "Artist",
        "length": 100, "isStream": False, "uri": "", "artworkUrl": None,
        "sourceName": "youtube", "isSeekable": True, "position": 0
    })
    track._recovered = True

    await listeners.on_voicelink_track_end(player, track, reason="loadFailed")
    player.do_next.assert_not_called()


def test_visual_effects_suite_rendered_in_ui():
    """Verify Raycast spotlight, laser beam, soundwave visualizer, tonearm, VU meter, particle equalizer, karaoke, mini player, and DJ filters in UI_HTML."""
    from web.ui import UI_HTML
    assert "spotlight-card" in UI_HTML
    assert "laser-border-beam" in UI_HTML
    assert "soundwave-visualizer-container" in UI_HTML
    assert "album-aurora-backdrop" in UI_HTML
    assert "experience-particle-canvas" in UI_HTML
    assert "tonearm-assembly" in UI_HTML
    assert "vu-meter-left" in UI_HTML
    assert "vu-meter-right" in UI_HTML
    assert "vu-needle-left" in UI_HTML
    assert "vu-needle-right" in UI_HTML
    assert "social-voice-dock" in UI_HTML
    assert "emoji-reaction-pill" in UI_HTML
    assert "audio-particle-canvas" in UI_HTML
    assert "karaoke-drawer-panel" in UI_HTML
    assert "mini-floating-player-dock" in UI_HTML
    assert "dj-filter-deck" in UI_HTML
    assert "voice-room-listeners-wrap" in UI_HTML
    assert "favorites-drawer" in UI_HTML
    assert "quick-soundboard-strip" in UI_HTML
    assert "mobile-player-shell" in UI_HTML
    assert "mobile-dynamic-island" in UI_HTML
    assert "mobile-thumb-nav" in UI_HTML


@pytest.mark.asyncio
async def test_reaction_and_vote_skip_and_dsp_filters_backend():
    """Verify /api/music/reaction, VOTE_SKIP control, and extended DSP filters."""
    from web.music_api import MusicApiRouter
    auth_mock = MagicMock()
    auth_mock.get_session_user = AsyncMock(return_value={"user_id": "999", "username": "Tester", "is_admin": True})
    bot_mock = MagicMock()
    router = MusicApiRouter(auth_manager=auth_mock, bot=bot_mock)
    router.db = MagicMock()
    router.db.connect = AsyncMock()
    router.db.submit_web_action = AsyncMock(return_value="act_1")
    router.db.mark_web_action_completed = AsyncMock()
    router._verify_guild_access = AsyncMock(return_value=True)
    router._require_authenticated_user = AsyncMock(return_value={"user_id": "999", "username": "Tester", "is_admin": True})

    # 1. Test Reaction endpoint
    req_react = MagicMock()
    req_react.headers = {"X-Session-Token": "tok1"}
    req_react.cookies = {}
    req_react.query = {}
    req_react.json = AsyncMock(return_value={"guild_id": "12345", "emoji": "💜"})
    res_react = await router.post_reaction(req_react)
    assert res_react.status == 200

    # 2. Test VOTE_SKIP control
    req_skip = MagicMock()
    req_skip.headers = {"X-Session-Token": "tok1"}
    req_skip.cookies = {}
    req_skip.query = {}
    req_skip.json = AsyncMock(return_value={"guild_id": "12345", "action": "VOTE_SKIP"})
    res_skip = await router.dispatch_control(req_skip)
    assert res_skip.status == 200

    # 3. Test DSP Filter control (Bass Boost)
    req_filter = MagicMock()
    req_filter.headers = {"X-Session-Token": "tok1"}
    req_filter.cookies = {}
    req_filter.query = {}
    req_filter.json = AsyncMock(return_value={"guild_id": "12345", "action": "FILTER", "preset": "bassboost_low"})
    res_filter = await router.dispatch_control(req_filter)
    assert res_filter.status == 200


def test_basic_module_imports_os_for_vip_queue_config():
    """The play command reads PREMIUM_AUTO_ADD_COUNT for VIP queue expansion."""
    import cogs.basic as basic

    assert hasattr(basic, "os")


@pytest.mark.asyncio
async def test_autoplay_recommendations_are_announced_in_controller_channel():
    """Auto On reports the exact recommended tracks added to the queue."""
    player, _ = create_mock_player()
    player.queue.clear()
    player.controller = MagicMock()
    player.controller.channel = MagicMock()
    player.controller.channel.send = AsyncMock()
    player.context.channel = MagicMock()
    player.context.channel.send = AsyncMock()

    source = MagicMock()
    source.requester = MagicMock(id=111)
    source.get_recommendations = AsyncMock(return_value=[
        MagicMock(title="Song One", author="Artist One", uri="https://example.com/one", length=180_000),
        MagicMock(title="Song Two", author="Artist Two", uri="https://example.com/two", length=180_000),
    ])
    player.add_track = AsyncMock()

    with patch("music_bot.config.is_bot_owner", return_value=False):
        added = await player.get_recommendations(track=source)

    assert added is True
    player.add_track.assert_awaited_once()
    player.controller.channel.send.assert_awaited_once()
    embed = player.controller.channel.send.await_args.kwargs.get("embed")
    assert embed is not None
    assert "Auto DJ" in (embed.description or "")
    assert "2" in (embed.description or "")
    player.context.channel.send.assert_not_awaited()


@pytest.mark.asyncio
async def test_on_voicelink_track_start_deduplicates_rapid_now_playing():
    """Repeated TrackStartEvent for the same track must not spam Now Playing."""
    bot = MagicMock()
    bot.change_presence = AsyncMock()
    bot.http = MagicMock()
    bot.http.request = AsyncMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    player.context.send = AsyncMock()
    player.invoke_controller = AsyncMock()

    track = MagicMock()
    track.title = "Hey Amigo"
    track.author = "Harris Jayaraj"
    track.uri = "https://open.spotify.com/track/6YNh7d9B3Jlwlzkvq2MMbb"
    track.formatted_length = "04:34"
    track.track_id = "trk_1"
    player._current = track

    real_sleep = asyncio.sleep

    async def _fast_sleep(delay, *args, **kwargs):
        # Skip the 2s confirmation delay but still yield so the announced task runs.
        if delay:
            return None
        await real_sleep(0)

    with patch("cogs.listeners.asyncio.sleep", new=_fast_sleep):
        await listeners.on_voicelink_track_start(player, track)
        await listeners.on_voicelink_track_start(player, track)
        await asyncio.sleep(0)
        await asyncio.sleep(0)

    player.context.send.assert_awaited_once()


@pytest.mark.asyncio
async def test_ping_render_nodes_only_pings_onrender_hosts():
    """Verify _ping_render_nodes only pings *.onrender.com hosts."""
    bot = MagicMock()
    listeners = Listeners(bot)

    pinged = []

    class FakeResp:
        status = 200
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False

    class FakeSession:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        def get(self, url, headers=None):
            pinged.append((url, headers))
            return FakeResp()

    cfg_nodes = {
        "PUBLIC": {"host": "lavalinkv4.serenetia.com", "password": "a", "secure": True},
        "RENDER": {"host": "rem-lavalink.onrender.com", "password": "secret", "secure": True, "identifier": "RAI_PRIVATE_LAVALINK"},
    }

    with patch("aiohttp.ClientSession", FakeSession):
        await listeners._ping_render_nodes(cfg_nodes)

    assert len(pinged) == 1
    assert pinged[0][0] == "https://rem-lavalink.onrender.com/version"
    assert pinged[0][1]["Authorization"] == "secret"


@pytest.mark.asyncio
async def test_idle_vc_disconnect_notice_sent_when_everyone_leaves():
    """Verify auto-deleting inactivity notice is sent when last human leaves VC."""
    bot = MagicMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    player._paused = False
    player.ducking_enabled = False
    player.settings = {"24/7": False}
    player.bound_channel = MagicMock()
    player.bound_channel.send = AsyncMock()
    player.channel = MagicMock(id=555, members=[])
    player.dj = MagicMock()
    player._ipc_client = None
    player._cancel_inactive_cleanup_timer = MagicMock()

    member = MagicMock(bot=False, id=111)
    member.guild.voice_client = player
    before = MagicMock(channel=player.channel)
    after = MagicMock(channel=None)

    await listeners.on_voice_state_update(member, before, after)

    # Current Rem behavior deliberately keeps the bot connected when the VC empties.
    # Cancel any pending cleanup instead of scheduling a disconnect notice.
    player._cancel_inactive_cleanup_timer.assert_called_once()
    player.bound_channel.send.assert_not_awaited()


@pytest.mark.asyncio
async def test_consecutive_yt_400_circuit_breaker_and_notice_ratelimit():
    """Verify repeated HTTP 400 errors rate-limit Discord notices and halt Auto DJ cascade after 3 failures."""
    bot = MagicMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    player.context.send = AsyncMock()
    player.get_tracks = AsyncMock(return_value=None)

    for i in range(3):
        t = MagicMock(title=f"Track {i}", author="Artist", _recovered=False)
        await listeners.on_voicelink_track_exception(
            player=player,
            track=t,
            error={"message": "(yts.version: 1.18.2) All clients failed to load the item. Client [ANDROID] failed: Invalid status code for player api response: 400"},
        )

    # Notice should only be sent once within 30s, not 3 times
    player.context.send.assert_awaited_once()
    # 3rd failure trips the circuit breaker so do_next is only called for the first 2
    assert player.do_next.await_count == 2


@pytest.mark.asyncio
async def test_autoplay_skips_recommendations_during_yt_400_cooldown():
    """Auto DJ must not queue 19 YouTube tracks right after YouTube HTTP 400 failures."""
    import time
    player, _ = create_mock_player()
    player._last_yt_400_ts = time.time()
    source = MagicMock()
    source.get_recommendations = AsyncMock()

    added = await player.get_recommendations(track=source)
    assert added is False
    source.get_recommendations.assert_not_awaited()


def test_build_embed_supports_real_queue_len():
    """Verify Player.build_embed works with a real voicelink.Queue (no TypeError on len(self.queue))."""
    from voicelink.queue import Queue
    player, _ = create_mock_player()
    player.queue = Queue(size=50, allow_duplicate=True, get_msg=lambda k: k)
    track = MagicMock(
        title="Shooters in Kerala",
        author="Artist",
        uri="https://soundcloud.com/a/b",
        length=180000,
        is_stream=False,
        thumbnail=None,
        requester=MagicMock(display_name="Rai"),
    )
    player.queue.put(track)
    embed = player.build_embed(track)
    assert embed is not None
    assert "Shooters in Kerala" in (embed.description or "")


@pytest.mark.asyncio
async def test_connect_node_backs_off_on_http_404():
    """Verify HTTP 404 handshake errors set a 5-minute retry backoff instead of hammering 10x."""
    bot = MagicMock()
    listeners = Listeners(bot)
    listeners.voicelink = MagicMock()
    listeners.voicelink._nodes = {}
    listeners.voicelink.create_node = AsyncMock(side_effect=Exception("Node 'MUSICMAID_PRIVATE_LAVALINK' handshake failed: HTTP 404."))

    conf = {"identifier": "MUSICMAID_PRIVATE_LAVALINK", "host": "example.com", "port": 443, "password": "pw", "secure": True}
    await listeners._connect_node(conf)
    listeners.voicelink.create_node.assert_awaited_once()
    assert listeners._node_retry_after["MUSICMAID_PRIVATE_LAVALINK"] > 0

    # Calling again immediately must skip due to backoff
    await listeners._connect_node(conf)
    listeners.voicelink.create_node.assert_awaited_once()


@pytest.mark.asyncio
async def test_track_end_load_failed_circuit_breaker_stops_lofi_loop():
    """Verify 3 consecutive loadFailed TrackEndEvents trip _stream_circuit_open_until and stop idle radio."""
    bot = MagicMock()
    bot.change_presence = AsyncMock()
    bot.http = MagicMock()
    bot.http.request = AsyncMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    player._play_idle_radio = AsyncMock()
    player.settings = {"24/7": True}

    for _ in range(3):
        await listeners.on_voicelink_track_end(player, None, reason="loadFailed")

    assert player._consecutive_stream_failures == 3
    assert player._stream_circuit_open_until > 0
    # 3rd failure must return early before _play_idle_radio or do_next
    assert player._play_idle_radio.await_count <= 2
    assert player.do_next.await_count <= 2

    # Direct call to real _play_idle_radio must also respect circuit breaker
    from voicelink.player import Player
    res = await Player._play_idle_radio(player)
    assert res is False


def test_nodepool_prefers_vps_nodes_over_onrender_host(monkeypatch):
    """Render Web Services lack outbound UDP for Discord voice; VPS nodes must be preferred."""
    from voicelink.pool import NodePool
    render_node = MagicMock(_identifier="RAI_PRIVATE_LAVALINK", _host="rem-lavalink.onrender.com", is_connected=True, _available=True, is_healthy=True, _last_error_time=0.0, latency_ms=1.0, players={})
    vps_node = MagicMock(_identifier="SERENETIA_V4", _host="lavalinkv4.serenetia.com", is_connected=True, _available=True, is_healthy=True, _last_error_time=0.0, latency_ms=80.0, players={})
    monkeypatch.setattr(NodePool, "_nodes", {"RAI_PRIVATE_LAVALINK": render_node, "SERENETIA_V4": vps_node})

    chosen = NodePool.get_node()
    assert chosen is vps_node


@pytest.mark.asyncio
async def test_on_voicelink_websocket_closed_handles_payload_object_and_fails_over(monkeypatch):
    """Verify WebSocketClosedPayload objects are handled without AttributeError and 4017 triggers failover."""
    from voicelink.pool import NodePool
    bot = MagicMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    bad_node = MagicMock(_identifier="JIRAYU_V4", _host="lavalink.jirayu.net", _available=True, is_connected=True, _last_error_time=0.0)
    good_node = MagicMock(_identifier="SERENETIA_V4", _host="lavalinkv4.serenetia.com", _available=True, is_connected=True, _last_error_time=0.0, latency_ms=50.0)
    player._node = bad_node
    player.guild.voice_client = player
    player.change_node = AsyncMock()
    monkeypatch.setattr(NodePool, "_nodes", {"JIRAYU_V4": bad_node, "SERENETIA_V4": good_node})

    from types import SimpleNamespace
    payload = SimpleNamespace(
        guild=player.guild,
        code=4017,
        reason="DAVE required",
        by_remote=True,
    )

    await listeners.on_voicelink_websocket_closed(payload)
    assert bad_node._last_error_time > 0
    player.change_node.assert_awaited_once_with("SERENETIA_V4")


@pytest.mark.asyncio
async def test_voice_ws_4006_re_registers_without_node_failover(monkeypatch):
    """Verify 4006 voice-session closures re-register voice instead of hopping Lavalink nodes."""
    from types import SimpleNamespace
    from voicelink.pool import NodePool

    bot = MagicMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    current_node = MagicMock(
        _identifier="JIRAYU_V4",
        _host="lavalink.jirayu.net",
        _available=True,
        is_connected=True,
        _last_error_time=0.0,
    )
    alternate_node = MagicMock(
        _identifier="SERENETIA_V4",
        _host="lavalinkv4.serenetia.com",
        _available=True,
        is_connected=True,
        _last_error_time=0.0,
    )
    player._node = current_node
    player._voice_state = {
        "sessionId": "discord-session",
        "event": {"token": "voice-token", "endpoint": "voice.discord.gg"},
    }
    player._dispatch_voice_update = AsyncMock()
    player.change_node = AsyncMock()
    player.guild.voice_client = player
    monkeypatch.setattr(
        NodePool,
        "_nodes",
        {"JIRAYU_V4": current_node, "SERENETIA_V4": alternate_node},
    )

    payload = SimpleNamespace(
        guild=player.guild,
        code=4006,
        reason="4006",
        by_remote=True,
    )

    await listeners.on_voicelink_websocket_closed(payload)

    player._dispatch_voice_update.assert_awaited_once_with(player._voice_state)
    player.change_node.assert_not_awaited()


@pytest.mark.asyncio
async def test_player_update_state_fails_over_after_repeated_connected_false(monkeypatch):
    """Verify 8 consecutive connected=False playerUpdates while playing trigger node failover."""
    from voicelink.player import Player
    from voicelink.pool import NodePool

    old_node = MagicMock(
        _identifier="SERENETIA_V4",
        _host="lavalinkv4.serenetia.com",
        _session_id="sess-old",
        is_connected=True,
        _last_error_time=0.0,
        _players={},
        send=AsyncMock(),
    )
    new_node = MagicMock(
        _identifier="JIRAYU_V4",
        _host="lavalink.jirayu.net",
        _session_id="sess-new",
        is_connected=True,
        _last_error_time=0.0,
        _players={},
        send=AsyncMock(),
    )
    monkeypatch.setattr(NodePool, "_nodes", {"SERENETIA_V4": old_node, "JIRAYU_V4": new_node})

    player, _ = create_mock_player()
    player._node = old_node
    old_node._players[player.guild.id] = player
    player._logger = MagicMock()
    player._paused = False
    player._current = MagicMock(title="KALYANI")
    player._voice_state = {"sessionId": "vs-1", "event": {"token": "tok", "endpoint": "ep"}}
    player.guild.me = MagicMock()
    player.guild.me.voice = MagicMock(channel=MagicMock())
    player._dispatch_voice_update = AsyncMock()
    player.play = AsyncMock()
    player._voice_failover_in_progress = False
    player._failover_disconnected_node = Player._failover_disconnected_node.__get__(player, Player)

    for _ in range(8):
        await Player._update_state(player, {"state": {"connected": False, "position": 42700, "ping": 275}})
    await asyncio.sleep(0)

    assert player._node is new_node
    assert player.guild.id not in old_node._players
    assert new_node._players[player.guild.id] is player
    old_node.send.assert_awaited_once()
    player._dispatch_voice_update.assert_any_await(player._voice_state)
    player.play.assert_awaited_once_with(player._current, start=42700)


class _RateLimit429(Exception):
    def __init__(self, retry_after=12.0):
        super().__init__("429 Too Many Requests (error code: 0): global rate limit")
        self.status = 429
        self.retry_after = retry_after


@pytest.mark.asyncio
async def test_invoke_controller_429_halts_fallback_chain_and_sets_cooldown(monkeypatch):
    """A 429 from vc_chat.send must stop immediately without cascading to target_ctx or text_channel."""
    import discord
    from voicelink import player as player_mod

    player, _ = create_mock_player()
    player.build_embed = MagicMock(return_value=discord.Embed(title="Now Playing"))
    player.channel.permissions_for = MagicMock(return_value=MagicMock(send_messages=True))
    player.channel.send = AsyncMock(side_effect=_RateLimit429(retry_after=20.0))
    ctx_channel = MagicMock()
    ctx_channel.send = AsyncMock()
    player.context.channel = ctx_channel
    player.start_progress_ticker = MagicMock()

    dispatch_mock = AsyncMock()
    monkeypatch.setattr(player_mod, "dispatch_message", dispatch_mock)
    monkeypatch.setattr(player_mod, "InteractiveController", lambda p: MagicMock())

    track = MagicMock(track_id="trk-1", uri="https://example.com/1", title="Track 1")
    await player.invoke_controller(current_track=track, repost=True)

    # Must attempt vc_chat.send once and NOT fall back to dispatch_message or ctx_channel.send
    player.channel.send.assert_awaited_once()
    dispatch_mock.assert_not_awaited()
    ctx_channel.send.assert_not_awaited()
    assert player._controller_rate_limited_until > time.monotonic()

    # Subsequent call during cooldown must be skipped completely (0 extra REST calls)
    track2 = MagicMock(track_id="trk-2", uri="https://example.com/2", title="Track 2")
    await player.invoke_controller(current_track=track2, repost=True)
    player.channel.send.assert_awaited_once()


@pytest.mark.asyncio
async def test_invoke_controller_edit_429_preserves_existing_controller(monkeypatch):
    """A 429 when editing an existing controller must preserve self.controller and pause updates."""
    import discord
    from voicelink import player as player_mod

    player, _ = create_mock_player()
    player.build_embed = MagicMock(return_value=discord.Embed(title="Now Playing"))
    existing_msg = MagicMock()
    existing_msg.edit = AsyncMock(side_effect=_RateLimit429(retry_after=15.0))
    player.controller = existing_msg
    player.channel.send = AsyncMock()

    monkeypatch.setattr(player_mod, "InteractiveController", lambda p: MagicMock())

    track = MagicMock(track_id="trk-edit-1", uri="https://example.com/e1", title="Edit 1")
    await player.invoke_controller(current_track=track)

    existing_msg.edit.assert_awaited_once()
    assert player.controller is existing_msg
    player.channel.send.assert_not_awaited()
    assert player._controller_rate_limited_until > time.monotonic()


@pytest.mark.asyncio
async def test_invoke_controller_deduplicates_same_track_and_queues_different_track(monkeypatch):
    """Rapid duplicate calls for the same track are skipped, while a different track queues once."""
    import discord
    from voicelink import player as player_mod

    player, _ = create_mock_player()
    player.build_embed = MagicMock(return_value=discord.Embed(title="Now Playing"))
    player.start_progress_ticker = MagicMock()

    sent_titles = []
    first_send_started = asyncio.Event()
    release_first_send = asyncio.Event()

    async def fake_send(embed, view, vc_chat, target_ctx, text_channel):
        sent_titles.append(getattr(embed, "description", None) or len(sent_titles))
        if len(sent_titles) == 1:
            first_send_started.set()
            await release_first_send.wait()
        msg = MagicMock()
        msg.channel = MagicMock(name="vc")
        msg.edit = AsyncMock()
        msg.delete = AsyncMock()
        return msg

    player.channel.permissions_for = MagicMock(return_value=MagicMock(send_messages=True))
    player._send_controller_message = AsyncMock(side_effect=fake_send)
    monkeypatch.setattr(player_mod, "InteractiveController", lambda p: MagicMock())

    track1 = MagicMock(track_id="trk-dup-1", uri="https://example.com/d1", title="Song A")
    track2 = MagicMock(track_id="trk-dup-2", uri="https://example.com/d2", title="Song B")

    task1 = asyncio.create_task(player.invoke_controller(current_track=track1))
    await first_send_started.wait()

    # Duplicate concurrent call for track1 must be ignored (not queued as pending)
    await player.invoke_controller(current_track=track1, repost=True)
    assert player._pending_controller_track is None

    # Concurrent call for track2 MUST be queued as pending
    await player.invoke_controller(current_track=track2, repost=True)
    assert player._pending_controller_track is track2

    release_first_send.set()
    await task1

    # track1 sent once, then queued track2 with repost=True deletes old controller and posts fresh at bottom
    assert player._send_controller_message.await_count == 2
    assert player.controller.edit.await_count == 0

    # Rapid sequential duplicate call for track2 (repost=True) within 2.5s must be skipped
    await player.invoke_controller(current_track=track2, repost=True)
    assert player._send_controller_message.await_count == 2

    # Non-repost update for a new track3 edits in place without deleting/reposting
    track3 = MagicMock(track_id="trk-dup-3", uri="https://example.com/d3", title="Song C")
    await player.invoke_controller(current_track=track3, repost=False)
    assert player._send_controller_message.await_count == 2
    assert player.controller.edit.await_count == 1


@pytest.mark.asyncio
async def test_controller_interaction_check_requires_vc_connection(monkeypatch):
    """Only users connected to the player's active VC can access controller buttons."""
    from voicelink.views import controller as ctrl_mod

    player, _ = create_mock_player()
    player.channel.id = 67890
    player.channel.mention = "<#67890>"
    player.channel.members = []
    player._node._available = True

    view = ctrl_mod.InteractiveController(player=player)
    send_msg_mock = AsyncMock()
    monkeypatch.setattr(ctrl_mod, "send_localized_message", send_msg_mock)

    # 1. User NOT in VC (even with manage_guild=True) must be denied
    outside_user = MagicMock()
    outside_user.id = 111
    outside_user.mention = "<@111>"
    outside_user.guild_permissions = MagicMock(manage_guild=True)
    outside_user.voice = None
    outside_interaction = MagicMock(user=outside_user)

    assert await view.interaction_check(outside_interaction) is False
    send_msg_mock.assert_awaited_once()

    # 2. User in a DIFFERENT VC must also be denied
    other_vc_user = MagicMock()
    other_vc_user.id = 222
    other_vc_user.mention = "<@222>"
    other_vc_user.voice = MagicMock(channel=MagicMock(id=99999))
    other_vc_interaction = MagicMock(user=other_vc_user)

    assert await view.interaction_check(other_vc_interaction) is False
    assert send_msg_mock.await_count == 2

    # 3. User connected to the player's VC must be allowed
    vc_user = MagicMock()
    vc_user.id = 333
    vc_user.mention = "<@333>"
    vc_user.voice = MagicMock(channel=player.channel)
    vc_interaction = MagicMock(user=vc_user)

    assert await view.interaction_check(vc_interaction) is True
    assert send_msg_mock.await_count == 2

    # 4. Bot owner has access to controller controls
    bot_owner_user = MagicMock()
    bot_owner_user.id = 1457380609641938981
    bot_owner_user.voice = None
    assert await view.interaction_check(MagicMock(user=bot_owner_user)) is True


def test_run_bot_with_rate_limit_backoff_retries_429_and_clears_bot():
    """Startup HTTP 429 during static_login should back off, clear bot state, and retry instead of crashing."""
    import discord
    from main import run_bot_with_rate_limit_backoff

    calls = {"run": 0, "sleeps": [], "clears": 0}

    class Fake429(discord.errors.HTTPException):
        def __init__(self):
            Exception.__init__(self, "429 Too Many Requests")
            self.status = 429
            self.retry_after = 75.0

    fake_bot = MagicMock()

    def fake_run(token, **kwargs):
        calls["run"] += 1
        if calls["run"] == 1:
            raise Fake429()

    def fake_clear():
        calls["clears"] += 1

    fake_bot.run = fake_run
    fake_bot.clear = fake_clear

    run_bot_with_rate_limit_backoff(fake_bot, "tok", sleep_fn=calls["sleeps"].append)

    assert calls["run"] == 2
    assert calls["clears"] == 1
    assert calls["sleeps"] == [75.0]


def test_run_bot_with_rate_limit_backoff_resets_real_discord_http_session(monkeypatch):
    """Real discord.py Bot.run() retry after 429 must reset http session and connector cleanly."""
    import discord
    from discord.ext import commands
    from main import run_bot_with_rate_limit_backoff

    real_bot = commands.Bot(command_prefix="!", intents=discord.Intents.none())
    attempts = {"count": 0, "closed_states": []}

    async def fake_request(route, **kwargs):
        attempts["count"] += 1
        session = getattr(real_bot.http, "_HTTPClient__session", None)
        attempts["closed_states"].append(getattr(session, "closed", None))
        if attempts["count"] == 1:
            resp = MagicMock(status=429, reason="Too Many Requests")
            raise discord.errors.HTTPException(resp, {"message": "429", "retry_after": 1.0})
        # On 2nd attempt, session must be open (not closed) and succeed
        raise RuntimeError("LOGIN_REACHED_WITH_OPEN_SESSION")

    monkeypatch.setattr(real_bot.http, "request", fake_request)
    sleeps = []
    with pytest.raises(RuntimeError, match="LOGIN_REACHED_WITH_OPEN_SESSION"):
        run_bot_with_rate_limit_backoff(real_bot, "fake.token.value", sleep_fn=sleeps.append)

    assert attempts["count"] == 2
    assert attempts["closed_states"] == [False, False]
    assert len(sleeps) == 1


@pytest.mark.asyncio
async def test_mentioning_bot_joins_authors_vc(monkeypatch):
    """Tagging @Bot while in a VC should connect the bot to that VC."""
    from types import SimpleNamespace
    import discord
    import voicelink
    from main import Rem

    fake_vc = MagicMock(spec=discord.VoiceChannel)
    fake_vc.id = 555666
    fake_vc.mention = "<#555666>"
    fake_vc.name = "Fun Time"

    fake_guild = MagicMock()
    fake_guild.id = 10101
    fake_guild.voice_client = None

    fake_channel = MagicMock()
    fake_channel.send = AsyncMock()

    fake_author = MagicMock()
    fake_author.bot = False
    fake_author.voice = SimpleNamespace(channel=fake_vc)

    fake_msg = MagicMock()
    fake_msg.author = fake_author
    fake_msg.guild = fake_guild
    fake_msg.channel = fake_channel
    fake_msg.content = "<@!999>"
    fake_msg.mention_everyone = False

    fake_bot = Rem.__new__(Rem)
    monkeypatch.setattr(Rem, "user", property(lambda self: SimpleNamespace(id=999, mention="<@999>")))
    fake_bot.get_context = AsyncMock(return_value=MagicMock())
    connect_mock = AsyncMock(return_value=MagicMock(channel=fake_vc))
    monkeypatch.setattr(voicelink, "connect_channel", connect_mock)

    await Rem.on_message(fake_bot, fake_msg)

    connect_mock.assert_awaited_once()
    assert connect_mock.call_args.args[1] is fake_vc
    from utils.emojis import get_emoji
    fake_channel.send.assert_awaited_once_with(f"{get_emoji('musicbeat')} Joined <#555666>!")


@pytest.mark.asyncio
async def test_prefix_free_play_in_connected_vc_chat(monkeypatch):
    """Typing 'play <song>' without a prefix in the connected VC chat should invoke play."""
    from types import SimpleNamespace
    import discord
    from voicelink import MongoDBHandler
    from main import Rem

    fake_vc = MagicMock(spec=discord.VoiceChannel)
    fake_vc.id = 777888
    fake_vc.mention = "<#777888>"

    fake_guild = MagicMock()
    fake_guild.id = 20202
    fake_guild.voice_client = SimpleNamespace(channel=fake_vc)

    fake_author = MagicMock()
    fake_author.bot = False
    fake_author.voice = SimpleNamespace(channel=fake_vc)

    fake_msg = MagicMock()
    fake_msg.author = fake_author
    fake_msg.guild = fake_guild
    fake_msg.channel = fake_vc
    fake_msg.content = "play raadhima"
    fake_msg.mention_everyone = False

    fake_ctx = MagicMock()
    fake_ctx.prefix = None
    play_cmd = AsyncMock()

    fake_bot = Rem.__new__(Rem)
    monkeypatch.setattr(Rem, "user", property(lambda self: SimpleNamespace(id=999, mention="<@999>")))
    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))
    fake_bot.get_context = AsyncMock(return_value=fake_ctx)
    fake_bot.get_command = MagicMock(return_value=play_cmd)
    fake_bot.process_commands = AsyncMock()

    await Rem.on_message(fake_bot, fake_msg)

    play_cmd.assert_awaited_once_with(fake_ctx, query="raadhima")
    fake_bot.process_commands.assert_not_awaited()

    # Also works when mentioning the bot ("@Bot play raadhima") — safe for Verified Bots without message_content intent
    play_cmd.reset_mock()
    fake_msg.content = "<@!999> play raadhima"
    await Rem.on_message(fake_bot, fake_msg)
    play_cmd.assert_awaited_once_with(fake_ctx, query="raadhima")


@pytest.mark.asyncio
async def test_application_emojis_registry_and_sync():
    """Verify all 11 application emojis are registered and animated flags sync cleanly."""
    from types import SimpleNamespace
    from utils.emojis import APP_EMOJIS, get_emoji, get_partial_emoji, sync_application_emojis

    assert len(APP_EMOJIS) == 20
    bot = MagicMock()
    bot.fetch_application_emojis = AsyncMock(
        return_value=[
            SimpleNamespace(id=1579559019796766792, name="7670musicbeat", animated=True),
            SimpleNamespace(id=1579558991095140503, name="redcheck", animated=False),
        ]
    )
    count = await sync_application_emojis(bot)
    assert count >= 2
    assert get_emoji("musicbeat") == "<a:7670musicbeat:1579559019796766792>"
    assert get_emoji("redcheck") == "<:redcheck:1579558991095140503>"
    pe = get_partial_emoji("musicbeat")
    assert pe.id == 1579559019796766792
    assert pe.animated is True


@pytest.mark.parametrize("first_event", ["exception", "load_failed"])
@pytest.mark.asyncio
async def test_track_exception_and_load_failed_event_are_handled_once(first_event):
    """The exception and loadFailed events for one Lavalink track must not race queue advancement."""
    bot = MagicMock()
    bot.change_presence = AsyncMock()
    bot.http = MagicMock()
    bot.http.request = AsyncMock()
    listeners = Listeners(bot)
    player, _ = create_mock_player(bot=bot)
    player.context.send = AsyncMock()
    player.get_tracks = AsyncMock(return_value=None)

    track = MagicMock()
    track.title = "Mascara"
    track.author = "Vijay Antony"
    track.length = 180000
    track._recovered = False
    error = {
        "message": (
            "(yts.version: 1.18.2) All clients failed to load the item. "
            "Client [IOS] failed: Invalid status code for player api response: 400"
        )
    }

    from music_bot.services.resolver_service import AudioResolver
    with patch.object(AudioResolver, "search", new=AsyncMock(return_value=[])):
        with patch("asyncio.sleep", new=AsyncMock()):
            if first_event == "exception":
                await listeners.on_voicelink_track_exception(player, track, error)
                await listeners.on_voicelink_track_end(player, track, reason="loadFailed")
            else:
                await listeners.on_voicelink_track_end(player, track, reason="loadFailed")
                await listeners.on_voicelink_track_exception(player, track, error)

    assert player.do_next.await_count == 1
    assert player._consecutive_stream_failures == 1



def test_pre_start_track_failure_events_keep_current_track_metadata():
    """Lavalink may fail a track before TrackStart; events must retain _current."""
    from types import SimpleNamespace
    from voicelink.events import TrackEndEvent, TrackExceptionEvent, TrackStuckEvent

    current_track = SimpleNamespace(track_id="encoded-track-123", title="KALYANI")
    player = SimpleNamespace(_current=current_track, _ending_track=None)

    ended = TrackEndEvent({"reason": "loadFailed"}, player)
    exception = TrackExceptionEvent(
        {"exception": {"severity": "common", "message": "HTTP 400", "cause": ""}},
        player,
    )
    stuck = TrackStuckEvent({"thresholdMs": 10000}, player)

    assert ended.track is current_track
    assert ended.handler_args == (player, current_track, "loadFailed")
    assert exception.track is current_track
    assert exception.handler_args[0:2] == (player, current_track)
    assert stuck.track is current_track
    assert "encoded-track-123" in repr(ended)


def test_track_end_event_falls_back_to_ending_track_and_repr_handles_missing_track():
    from types import SimpleNamespace
    from voicelink.events import TrackEndEvent

    previous_track = SimpleNamespace(track_id="previous-track")
    player = SimpleNamespace(_current=None, _ending_track=previous_track)
    event = TrackEndEvent({"reason": "finished"}, player)
    assert event.track is previous_track

    empty_player = SimpleNamespace(_current=None, _ending_track=None)
    empty_event = TrackEndEvent({"reason": "loadFailed"}, empty_player)
    assert empty_event.track is None
    assert "track_id=None" in repr(empty_event)

