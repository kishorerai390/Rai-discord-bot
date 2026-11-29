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
    """Verify /removedupes removes duplicate upcoming tracks and keeps the first occurrence."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))

    cog = Basic(bot=MagicMock())
    played = MagicMock(title="Played", author="A", uri="https://example.com/1")
    t1 = MagicMock(title="Song One", author="Artist A", uri="https://example.com/1")
    t2 = MagicMock(title="Song Two", author="Artist B", uri="https://example.com/2")
    t3_dup = MagicMock(title="Song One", author="Artist A", uri="https://example.com/1")

    player = MagicMock()
    player.is_privileged.return_value = True
    player.queue = MagicMock()
    player.queue._position = 1
    player.queue._queue = [played, t1, t2, t3_dup]

    ctx = MagicMock()
    ctx.interaction = None
    ctx.guild = MagicMock(id=1, voice_client=player)
    ctx.response.send_message = AsyncMock()

    await Basic.removedupes.callback(cog, ctx)
    assert player.queue._queue == [played, t1, t2]
    assert "Removed **1** duplicate track(s)" in ctx.response.send_message.call_args.kwargs["content"]

    ctx.response.send_message = AsyncMock()
    await Basic.removedupes.callback(cog, ctx)
    assert "No duplicate tracks found" in ctx.response.send_message.call_args.kwargs["content"]
