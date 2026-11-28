"""
Tests for Phase 3 & 4: Configurable Vote-Skip Quorum, Custom Discord Radio, and Lyrics Pagination.
"""

import pytest
import discord
from unittest.mock import AsyncMock, MagicMock

from voicelink.player import Player


def test_player_required_votes_respects_human_listeners_and_ratio():
    """Verify Player.required() excludes bots and applies guild vote_skip_ratio."""
    player = MagicMock()
    human1 = MagicMock(bot=False)
    human2 = MagicMock(bot=False)
    human3 = MagicMock(bot=False)
    human4 = MagicMock(bot=False)
    bot_member = MagicMock(bot=True)
    player.channel = MagicMock(members=[human1, human2, human3, human4, bot_member])

    # Default 50% of 4 humans = 2 votes
    player.settings = {}
    assert Player.required(player) == 2

    # 75% of 4 humans = 3 votes
    player.settings = {"vote_skip_ratio": 75}
    assert Player.required(player) == 3

    # Disabled vote returns 0
    player.settings = {"disabled_vote": True, "vote_skip_ratio": 75}
    assert Player.required(player) == 0


@pytest.mark.asyncio
async def test_settings_hub_includes_vote_skip_ratio_option():
    """Verify DiscordSettingsHubView exposes vote_skip_ratio in its configuration dropdown."""
    from cogs.settings import DiscordSettingsHubView

    hub = DiscordSettingsHubView(bot=MagicMock(), author_id=123)
    values = [opt.value for opt in hub.setting_select.options]
    assert "vote_skip_ratio" in values


@pytest.mark.asyncio
async def test_radio_supports_custom_artist_station_and_enables_autoplay(monkeypatch):
    """Verify /radio <artist> queues tracks and activates Auto DJ."""
    from cogs.basic import Basic
    from voicelink.mongodb import MongoDBHandler

    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))

    bot = MagicMock()
    cog = Basic(bot=bot)

    ctx = MagicMock()
    ctx.interaction = None
    ctx.author = MagicMock()
    ctx.guild = MagicMock()

    player = MagicMock()
    player.channel = MagicMock(mention="#voice")
    player.is_playing = False
    player.settings = {}
    player.autoplay = False
    t1 = MagicMock()
    t2 = MagicMock()
    player.get_tracks = AsyncMock(return_value=[t1, t2])
    player.add_track = AsyncMock()
    player.do_next = AsyncMock()
    ctx.guild.voice_client = player
    ctx.reply = AsyncMock()
    ctx.send = AsyncMock()
    ctx.response.send_message = AsyncMock()

    await Basic.radio.callback(cog, ctx, station="ARJN")
    player.get_tracks.assert_awaited_with("ytmsearch:ARJN mix", requester=ctx.author)
    player.add_track.assert_awaited_once_with([t1, t2], at_front=True)
    assert player.autoplay is True
    assert player.settings["autoplay"] is True
    player.do_next.assert_awaited_once()
