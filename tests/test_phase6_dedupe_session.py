from unittest.mock import AsyncMock, MagicMock
import discord
import pytest


@pytest.mark.asyncio
async def test_dedupe_removes_duplicate_upcoming_tracks_preserving_order(monkeypatch):
    """Verify /dedupe removes duplicate upcoming tracks while preserving history and order."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))

    bot = MagicMock()
    cog = Basic(bot=bot)

    played = MagicMock(title="Played", author="Artist", uri="https://example.com/played")
    t1 = MagicMock(title="Song A", author="Artist 1", uri="https://example.com/a")
    t1_dup_uri = MagicMock(title="Song A", author="Artist 1", uri="https://example.com/a")
    t2 = MagicMock(title="Song B", author="Artist 2", uri="https://example.com/b")
    t1_dup_meta = MagicMock(title="song a", author="artist 1", uri="https://other.com/a")

    player = MagicMock()
    player.is_privileged.return_value = True
    player.queue = MagicMock()
    player.queue._position = 1
    player.queue._queue = [played, t1, t1_dup_uri, t2, t1_dup_meta]

    ctx = MagicMock()
    ctx.interaction = None
    ctx.author = MagicMock()
    ctx.guild = MagicMock(id=123)
    ctx.guild.voice_client = player
    ctx.response.send_message = AsyncMock()

    await Basic.dedupe.callback(cog, ctx)

    assert player.queue._queue == [played, t1, t2]
    ctx.response.send_message.assert_awaited_once()
    sent_text = ctx.response.send_message.call_args.kwargs["content"]
    assert "Removed **2** duplicate track(s)" in sent_text


@pytest.mark.asyncio
async def test_session_recap_builds_embed_with_queue_filters_and_node(monkeypatch):
    """Verify /session sends an embed summarizing node, queue, filters, and modes."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))

    bot = MagicMock()
    cog = Basic(bot=bot)

    t1 = MagicMock(length=120000, is_stream=False)
    t2 = MagicMock(length=60000, is_stream=False)

    player = MagicMock()
    player.channel = MagicMock(mention="#music")
    player.node = MagicMock(_identifier="MAIN-NODE", latency=0.042)
    player.current = MagicMock(title="Current Track")
    player.autoplay = True
    player.settings = {"vote_skip_ratio": 60, "24/7": False}
    player.filters = MagicMock()
    player.filters.get_filters.return_value = [MagicMock(tag="nightcore")]
    player.queue = MagicMock()
    player.queue._position = 0
    player.queue._queue = [t1, t2]
    player.queue.history.return_value = [MagicMock(), MagicMock()]

    ctx = MagicMock()
    ctx.interaction = None
    ctx.author = MagicMock()
    ctx.guild = MagicMock(id=123)
    ctx.guild.voice_client = player
    ctx.response.send_message = AsyncMock()

    await Basic.session.callback(cog, ctx)

    ctx.response.send_message.assert_awaited_once()
    embed = ctx.response.send_message.call_args.kwargs["embed"]
    assert isinstance(embed, discord.Embed)
    assert embed.title == "📊 Live Voice Session Recap"
    fields = {f.name: f.value for f in embed.fields}
    assert "MAIN-NODE" in fields["🔊 Channel & Node"]
    assert "42ms" in fields["🔊 Channel & Node"]
    assert "Current Track" in fields["🎶 Now Playing"]
    assert "`2` track(s)" in fields["📜 Queue"]
    assert "`nightcore`" in fields["🎛️ Active DSP Filters"]
    assert "Vote-Skip: `60%`" in fields["⚙️ Modes"]
