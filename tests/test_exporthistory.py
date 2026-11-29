import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

# Import the cog class
from cogs.basic import Basic

@pytest.fixture
def mock_bot():
    bot = MagicMock()
    return bot

@pytest.fixture
def basic_cog(mock_bot):
    return Basic(mock_bot)

@pytest.fixture
def mock_ctx():
    ctx = MagicMock()
    # Mock author
    author = MagicMock()
    author.id = 123456789
    author.display_name = "TestUser"
    author.send = AsyncMock()
    ctx.author = author
    ctx.defer = AsyncMock()
    # Mock ctx.bot for dispatch_message (if needed)
    ctx.bot = MagicMock()
    return ctx

# Helper to patch dispatch_message to avoid actual sends
@pytest.fixture
def mock_dispatch():
    with patch("cogs.basic.dispatch_message", AsyncMock()) as mock:
        yield mock

@pytest.mark.asyncio
async def test_exporthistory_empty(basic_cog, mock_ctx, mock_dispatch):
    # Patch MongoDBHandler.get_user to return empty list
    with patch("voicelink.MongoDBHandler.get_user", AsyncMock(return_value=[])):
        await basic_cog.exporthistory.callback(basic_cog, mock_ctx)
        # Expect a DM with embed indicating no history
        mock_ctx.author.send.assert_not_awaited()
        # dispatch_message should have been called with an embed containing the "No playback history" message
        assert mock_dispatch.called
        # Inspect the embed title/message
        args, kwargs = mock_dispatch.call_args
        embed = kwargs.get("content") or kwargs.get("embed")
        assert embed is not None
        if hasattr(embed, "title"):
            assert "No playback history" in (embed.title or "")
        else:
            assert "No playback history" in str(embed)

@pytest.mark.asyncio
async def test_exporthistory_with_history(basic_cog, mock_ctx, mock_dispatch):
    sample_track = {
        "title": "Sample Song",
        "uri": "https://www.youtube.com/watch?v=abc123",
        "requester_id": mock_ctx.author.id,
        "duration": 200,
        "source": "youtube",
    }
    # Patch MongoDBHandler.get_user to return a list with one encoded track dict
    with patch("voicelink.MongoDBHandler.get_user", AsyncMock(return_value=[sample_track])):
        # Patch Track.decode to return an object with attributes used in formatting
        with patch("voicelink.Track.decode", return_value=MagicMock(**sample_track)):
            await basic_cog.exporthistory.callback(basic_cog, mock_ctx)
            # Should send a DM (author.send) with embed or file
            mock_ctx.author.send.assert_awaited()
            # Also dispatch_message should have been called to acknowledge the command
            assert mock_dispatch.called


@pytest.mark.asyncio
async def test_exporthistory_long_history_sends_file(basic_cog, mock_ctx, mock_dispatch):
    long_title = "A" * 120
    sample_tracks = [
        {
            "title": f"{long_title} {i}",
            "author": "Artist",
            "formatted_length": "03:00",
            "uri": f"https://www.youtube.com/watch?v=id{i}",
        }
        for i in range(25)
    ]

    with patch("voicelink.MongoDBHandler.get_user", AsyncMock(return_value=sample_tracks)):
        with patch("voicelink.Track.decode", side_effect=lambda entry: MagicMock(**entry)):
            await basic_cog.exporthistory.callback(basic_cog, mock_ctx)
            mock_ctx.author.send.assert_awaited_once()
            send_kwargs = mock_ctx.author.send.await_args.kwargs
            assert "file" in send_kwargs
            assert send_kwargs["file"].filename == "history.txt"
            assert mock_dispatch.called


@pytest.mark.asyncio
async def test_exporthistory_dm_forbidden_handled(basic_cog, mock_ctx, mock_dispatch):
    import discord
    sample_track = {
        "title": "Sample Song",
        "author": "Artist",
        "formatted_length": "03:00",
        "uri": "https://www.youtube.com/watch?v=abc123",
    }
    mock_ctx.author.send = AsyncMock(side_effect=discord.Forbidden(MagicMock(status=403), "Cannot send messages to this user"))

    with patch("voicelink.MongoDBHandler.get_user", AsyncMock(return_value=[sample_track])):
        with patch("voicelink.Track.decode", return_value=MagicMock(**sample_track)):
            await basic_cog.exporthistory.callback(basic_cog, mock_ctx)
            assert mock_dispatch.called
            sent_text = mock_dispatch.await_args.args[1] if len(mock_dispatch.await_args.args) > 1 else ""
            assert "Could not send DM" in sent_text


@pytest.mark.asyncio
async def test_exporthistory_db_unavailable_handled(basic_cog, mock_ctx, mock_dispatch):
    with patch("voicelink.MongoDBHandler.get_user", AsyncMock(side_effect=ConnectionError("DB offline"))):
        await basic_cog.exporthistory.callback(basic_cog, mock_ctx)
        mock_ctx.author.send.assert_not_awaited()
        assert mock_dispatch.called
        sent_text = mock_dispatch.await_args.args[1] if len(mock_dispatch.await_args.args) > 1 else ""
        assert "temporarily unavailable" in sent_text
