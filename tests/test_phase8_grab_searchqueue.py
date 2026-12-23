from unittest.mock import AsyncMock, MagicMock
import discord
import pytest


@pytest.mark.asyncio
async def test_grab_sends_dm_and_falls_back_when_dm_closed(monkeypatch):
    """Verify /grab sends track bookmark to DM and falls back to ephemeral embed on Forbidden."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))

    cog = Basic(bot=MagicMock())
    track = MagicMock(
        title="Midnight City",
        author="M83",
        length=243000,
        is_stream=False,
        uri="https://example.com/m83",
        thumbnail=None,
    )
    player = MagicMock(current=track)

    ctx = MagicMock()
    ctx.interaction = None
    ctx.guild = MagicMock(id=1, name="Test Guild", voice_client=player)
    ctx.author = MagicMock()
    ctx.author.send = AsyncMock()
    ctx.response.send_message = AsyncMock()

    await Basic.grab.callback(cog, ctx)
    ctx.author.send.assert_awaited_once()
    dm_embed = ctx.author.send.call_args.kwargs["embed"]
    assert isinstance(dm_embed, discord.Embed)
    assert "Midnight City" in dm_embed.description
    assert "Sent **Midnight City** to your DMs" in ctx.response.send_message.call_args.kwargs["content"]

    # Closed-DM fallback
    ctx.author.send = AsyncMock(side_effect=discord.Forbidden(MagicMock(), "Cannot send messages to this user"))
    ctx.response.send_message = AsyncMock()
    await Basic.grab.callback(cog, ctx)
    ctx.response.send_message.assert_awaited_once()
    fallback_embed = ctx.response.send_message.call_args.kwargs["embed"]
    assert isinstance(fallback_embed, discord.Embed)
    assert "Midnight City" in fallback_embed.description


@pytest.mark.asyncio
async def test_searchqueue_finds_matching_positions(monkeypatch):
    """Verify /searchqueue returns matching track positions and handles no-match queries."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))

    cog = Basic(bot=MagicMock())
    t1 = MagicMock(title="Lo-Fi Rain", author="Chillhop", length=180000, is_stream=False, uri="https://example.com/1", requester="UserA")
    t2 = MagicMock(title="Synthwave Drive", author="Kavinsky", length=210000, is_stream=False, uri="https://example.com/2", requester="UserB")
    t3 = MagicMock(title="Rainy Night", author="Nujabes", length=200000, is_stream=False, uri="https://example.com/3", requester="UserC")

    player = MagicMock()
    player.queue = MagicMock()
    player.queue._position = 0
    player.queue._queue = [t1, t2, t3]

    ctx = MagicMock()
    ctx.interaction = None
    ctx.guild = MagicMock(id=1, voice_client=player)
    ctx.response.send_message = AsyncMock()

    await Basic.searchqueue.callback(cog, ctx, query="rain")
    ctx.response.send_message.assert_awaited_once()
    embed = ctx.response.send_message.call_args.kwargs["embed"]
    assert "`#1`" in embed.description
    assert "`#3`" in embed.description
    assert "`#2`" not in embed.description

    ctx.response.send_message = AsyncMock()
    await Basic.searchqueue.callback(cog, ctx, query="nonexistent")
    assert "No tracks matching **nonexistent**" in ctx.response.send_message.call_args.kwargs["content"]


@pytest.mark.asyncio
async def test_removedupes_clears_duplicates_preserving_order(monkeypatch):
    """Verify /dedupe removes duplicate upcoming tracks and keeps the first occurrence."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))

    cog = Basic(bot=MagicMock())
    played = MagicMock(title="Played", author="A", uri="https://example.com/1", track_id="p0")
    t1 = MagicMock(title="Song One", author="Artist A", uri="https://example.com/1", track_id="t1")
    t2 = MagicMock(title="Song Two", author="Artist B", uri="https://example.com/2", track_id="t2")
    t3_dup = MagicMock(title="Song One", author="Artist A", uri="https://example.com/1", track_id="t1")

    player = MagicMock()
    player.is_privileged.return_value = True
    player.queue = MagicMock()
    player.queue._position = 1
    player.queue._queue = [played, t1, t2, t3_dup]

    ctx = MagicMock()
    ctx.interaction = None
    ctx.guild = MagicMock(id=1, voice_client=player)
    ctx.response.send_message = AsyncMock()

    await Basic.dedupe.callback(cog, ctx)
    assert player.queue._queue == [played, t1, t2]
    assert "Removed **1** duplicate track" in ctx.response.send_message.call_args.kwargs["content"]

    ctx.response.send_message = AsyncMock()
    await Basic.dedupe.callback(cog, ctx)
    assert "No duplicate tracks found" in ctx.response.send_message.call_args.kwargs["content"]


@pytest.mark.asyncio
async def test_playnext_inserts_track_at_front(monkeypatch):
    """Verify /playnext calls player.add_track with at_front=True."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))

    cog = Basic(bot=MagicMock())
    track = MagicMock(title="Priority Song", author="Artist")
    player = MagicMock()
    player.is_user_join.return_value = True
    player.is_playing = True
    player.get_tracks = AsyncMock(return_value=[track])
    player.add_track = AsyncMock(return_value=1)

    ctx = MagicMock()
    ctx.interaction = None
    ctx.guild = MagicMock(id=1, voice_client=player)
    ctx.response.send_message = AsyncMock()

    await Basic.playnext.callback(cog, ctx, query="priority song")
    player.add_track.assert_awaited_once_with(track, at_front=True)
    assert "Priority Song" in ctx.response.send_message.call_args.kwargs["content"]


@pytest.mark.asyncio
async def test_nodehealth_reports_nodes(monkeypatch):
    """Verify /nodehealth reports registered Lavalink nodes."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler
    import voicelink

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))
    node_ok = MagicMock(_identifier="SERENETIA_V4", is_connected=True, is_healthy=True, latency=42.0, _players={1: MagicMock()})
    monkeypatch.setattr(voicelink.NodePool, "_nodes", {"SERENETIA_V4": node_ok})

    cog = Basic(bot=MagicMock())
    ctx = MagicMock()
    ctx.interaction = None
    ctx.guild = MagicMock(id=1)
    ctx.response.send_message = AsyncMock()

    await Basic.nodehealth.callback(cog, ctx)
    embed = ctx.response.send_message.call_args.kwargs["embed"]
    assert "SERENETIA_V4" in embed.description
    assert "42ms" in embed.description


@pytest.mark.asyncio
async def test_play_falls_back_to_soundcloud_on_track_load_error(monkeypatch):
    """Verify /play retries with scsearch: when initial text lookup raises TrackLoadError."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler
    import voicelink

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))
    # Exercise query fallback independently of the node-health recovery gate.
    monkeypatch.setattr(voicelink.NodePool, "has_available_node", lambda: True)

    cog = Basic(bot=MagicMock())
    sc_track = MagicMock(title="Fallback Song", author="SC Artist", uri="https://soundcloud.com/a/b", formatted_length="03:20", length=200000, is_stream=False)
    player = MagicMock()
    player.is_user_join.return_value = True
    player.is_playing = True
    player.add_track = AsyncMock(return_value=1)

    calls = []

    async def fake_get_tracks(q, requester=None):
        calls.append(q)
        if not q.startswith("scsearch:"):
            raise voicelink.TrackLoadError("YouTube 400")
        return [sc_track]

    player.get_tracks = AsyncMock(side_effect=fake_get_tracks)

    ctx = MagicMock()
    ctx.interaction = None
    ctx.guild = MagicMock(id=1, voice_client=player)
    ctx.guild.me = MagicMock()
    ctx.guild.me.voice = MagicMock(channel=MagicMock(id=10))
    ctx.author = MagicMock(voice=MagicMock(channel=ctx.guild.me.voice.channel))
    ctx.response.send_message = AsyncMock()

    await Basic.play.callback(cog, ctx, query="my song")
    assert calls == ["my song", "scsearch:my song"]
    player.add_track.assert_awaited_once()


@pytest.mark.asyncio
async def test_play_prefers_soundcloud_during_yt_400_cooldown(monkeypatch):
    """Verify /play routes text queries to scsearch: first while YouTube 400 cooldown is active."""
    import time
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler
    import voicelink

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))
    # Exercise query fallback independently of the node-health recovery gate.
    monkeypatch.setattr(voicelink.NodePool, "has_available_node", lambda: True)

    cog = Basic(bot=MagicMock())
    sc_track = MagicMock(title="Kalyani", author="Artist", uri="https://soundcloud.com/a/kalyani", formatted_length="03:45", length=225000, is_stream=False)
    player = MagicMock()
    player.is_user_join.return_value = True
    player.is_playing = True
    player._last_yt_400_ts = time.time()
    player.add_track = AsyncMock(return_value=1)
    player.get_tracks = AsyncMock(return_value=[sc_track])

    ctx = MagicMock()
    ctx.interaction = None
    ctx.guild = MagicMock(id=1, voice_client=player)
    ctx.guild.me = MagicMock()
    ctx.guild.me.voice = MagicMock(channel=MagicMock(id=10))
    ctx.author = MagicMock(voice=MagicMock(channel=ctx.guild.me.voice.channel))
    ctx.response.send_message = AsyncMock()

    await Basic.play.callback(cog, ctx, query="kalyani")
    player.get_tracks.assert_awaited_once_with("scsearch:kalyani", requester=ctx.author)
    player.add_track.assert_awaited_once()
