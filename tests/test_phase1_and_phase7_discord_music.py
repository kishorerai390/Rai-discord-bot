"""
Tests for Phase 1 (Playback Reliability & Cross-Source Duplicate Shield)
and Phase 7 (Discord-Native Controller, Queue Panel, and Settings Hub).
"""

import pytest
import discord
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from voicelink.duplicate import is_duplicate_track, track_identity
from voicelink.views.controller import DEFAULT_BUTTONS, BUTTON_TYPE, QueueButton
from voicelink.views.queue import QueueView, RemoveTrackSelect, MoveTrackModal


def test_cross_source_duplicate_shield_preserves_variants():
    """Verify normalized title/artist catches cross-source duplicates while keeping remixes distinct."""
    yt_track = SimpleNamespace(
        title="Radhimaa",
        author="Sai Abhyankkar",
        uri="https://www.youtube.com/watch?v=abc",
    )
    spotify_match = SimpleNamespace(
        title="Radhimaa",
        author="Sai Abhyankkar",
        uri="https://open.spotify.com/track/xyz",
    )
    lofi_remix = SimpleNamespace(
        title="Radhimaa (Lofi Remix)",
        author="Sai Abhyankkar",
        uri="https://www.youtube.com/watch?v=def",
    )

    assert track_identity(yt_track) == ("radhimaa", "sai abhyankkar")
    assert is_duplicate_track(spotify_match, [yt_track]) is True
    assert is_duplicate_track(lofi_remix, [yt_track]) is False


@pytest.mark.asyncio
async def test_player_get_tracks_multi_platform_fallback():
    """Verify Player.get_tracks falls back to YouTube Music / SoundCloud when primary search fails."""
    from voicelink.player import Player
    from voicelink.enums import SearchType

    player = MagicMock()
    player.guild = MagicMock(id=12345)
    player.guild.me = MagicMock()
    player._logger = MagicMock()

    mock_node = MagicMock()
    mock_node._identifier = "SERENETIA_V4"
    mock_node.is_connected = True
    mock_node._available = True

    fallback_track = MagicMock()
    # First call (YOUTUBE) returns None; second call (YOUTUBE_MUSIC) succeeds
    mock_node.get_tracks = AsyncMock(side_effect=[None, [fallback_track]])
    player._node = mock_node

    with patch("voicelink.pool.NodePool._nodes", {"SERENETIA_V4": mock_node}):
        res = await Player.get_tracks(player, "kalyani arjn", search_type=SearchType.YOUTUBE)

    assert res == [fallback_track]
    assert mock_node.get_tracks.await_count == 2


def test_controller_has_lyrics_and_queue_buttons():
    """Verify Concept B controller includes Lyrics and Queue buttons."""
    assert "queue" in BUTTON_TYPE
    assert BUTTON_TYPE["queue"] is QueueButton
    assert "lyrics" in DEFAULT_BUTTONS[0]
    assert "queue" in DEFAULT_BUTTONS[1]


@pytest.mark.asyncio
async def test_interactive_queue_view_controls():
    """Verify QueueView renders RemoveTrackSelect and enforces DJ privileges on Shuffle/Clear."""
    track = MagicMock()
    track.title = "Kalyani"
    track.author = "ARJN"
    track.length = 235000
    track.is_stream = False
    track.uri = "https://youtube.com/watch?v=1"
    track.emoji = "🎵"
    track.requester = MagicMock(mention="@User")

    player = MagicMock()
    player.current = track
    player.queue.is_empty = False
    player.queue.tracks.return_value = [track]
    player.queue.history.return_value = []
    player.queue.count = 1
    player.shuffle = AsyncMock()
    player.is_privileged.return_value = False

    author = MagicMock(spec=discord.Member)
    author.guild = MagicMock(id=12345)

    view = QueueView(player=player, author=author)
    assert any(isinstance(c, RemoveTrackSelect) for c in view.children)

    # Unprivileged user cannot shuffle
    interaction = MagicMock(spec=discord.Interaction)
    interaction.user = author
    interaction.response.send_message = AsyncMock()
    await view.shuffle_btn.callback(interaction)
    interaction.response.send_message.assert_awaited_once()
    player.shuffle.assert_not_awaited()


@pytest.mark.asyncio
async def test_discord_settings_hub_permission_check():
    """Verify DiscordSettingsHubView blocks ordinary users and allows Manage Server admins."""
    from cogs.settings import DiscordSettingsHubView

    bot = MagicMock()
    hub = DiscordSettingsHubView(bot=bot, author_id=111)

    non_admin_interaction = MagicMock(spec=discord.Interaction)
    non_admin_interaction.user = MagicMock(id=999)
    non_admin_interaction.user.guild_permissions = MagicMock(manage_guild=False)
    non_admin_interaction.guild = MagicMock()
    non_admin_interaction.response.send_message = AsyncMock()

    assert await hub.interaction_check(non_admin_interaction) is False
    non_admin_interaction.response.send_message.assert_awaited_once()

    admin_interaction = MagicMock(spec=discord.Interaction)
    admin_interaction.user = MagicMock(id=222)
    admin_interaction.user.guild_permissions = MagicMock(manage_guild=True)
    admin_interaction.guild = MagicMock()
    assert await hub.interaction_check(admin_interaction) is True
