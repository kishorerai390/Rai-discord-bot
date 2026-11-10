"""
Tests for Rem Sound Stage controller deck and interactive buttons.
"""

import pytest
import discord
from unittest.mock import AsyncMock, MagicMock, patch
from voicelink.mongodb import MongoDBHandler
from voicelink.views.controller import (
    DEFAULT_BUTTONS,
    BUTTON_TYPE,
    VibeShiftButton,
    RemVoiceDJButton,
    RoomHypeButton,
    DSPStudioButton,
    AirhornDropButton,
    CrowdCheersButton,
    BaDumTssButton,
    RemCheerButton,
    InteractiveController,
)

def test_default_buttons_has_four_rows_and_sound_stage_items():
    assert len(DEFAULT_BUTTONS) == 4
    # Row 0: Playback
    assert len(DEFAULT_BUTTONS[0]) == 4
    assert "rewind" in DEFAULT_BUTTONS[0]
    assert "play-pause" in DEFAULT_BUTTONS[0]
    assert "forward" in DEFAULT_BUTTONS[0]
    assert "skip" in DEFAULT_BUTTONS[0]

    # Row 1: Rem Stage + Hype + DSP
    assert len(DEFAULT_BUTTONS[1]) == 4
    assert "vibeshift" in DEFAULT_BUTTONS[1]
    assert "remvoicedj" in DEFAULT_BUTTONS[1]
    assert "roomhype" in DEFAULT_BUTTONS[1]
    assert "dspstudio" in DEFAULT_BUTTONS[1]

    # Row 2: Modes & Radio
    assert len(DEFAULT_BUTTONS[2]) == 4
    assert "autoplay" in DEFAULT_BUTTONS[2]
    assert "shuffle" in DEFAULT_BUTTONS[2]
    assert "loop" in DEFAULT_BUTTONS[2]
    assert "idleradio" in DEFAULT_BUTTONS[2]

    # Row 3: Soundboard Drops
    assert len(DEFAULT_BUTTONS[3]) == 4
    assert "airhorn" in DEFAULT_BUTTONS[3]
    assert "applause" in DEFAULT_BUTTONS[3]
    assert "badumtss" in DEFAULT_BUTTONS[3]
    assert "remcheer" in DEFAULT_BUTTONS[3]

@pytest.mark.asyncio
async def test_room_hype_button_increments_vibe_counter(monkeypatch):
    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={"controller_msg": True}))
    player = MagicMock()
    player.hype_count = 5
    player.invoke_controller = AsyncMock()

    btn = RoomHypeButton(player=player, btn_data={"emoji": "💖", "label": "Room Hype"})
    interaction = MagicMock(spec=discord.Interaction)
    interaction.guild.id = 12345
    interaction.user.display_name = "Kishore"
    interaction.response.defer = AsyncMock()
    interaction.response.is_done.return_value = True
    interaction.followup.send = AsyncMock()

    await btn.callback(interaction)
    assert player.hype_count == 6
    player.invoke_controller.assert_awaited_once_with(repost=False)

@pytest.mark.asyncio
async def test_rem_voice_dj_personality_cycling(monkeypatch):
    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={"controller_msg": True}))
    player = MagicMock()
    player.maid_personality = "maid"
    player.is_privileged.return_value = True
    player.invoke_controller = AsyncMock()

    btn = RemVoiceDJButton(player=player, btn_data={"emoji": "🎙️", "label": "Rem DJ Voice"})
    interaction = MagicMock(spec=discord.Interaction)
    interaction.guild.id = 12345
    interaction.response.defer = AsyncMock()
    interaction.response.is_done.return_value = True
    interaction.followup.send = AsyncMock()

    # Cycles from maid -> tsundere
    await btn.callback(interaction)
    assert player.maid_personality == "tsundere"

    # Cycles from tsundere -> hype
    await btn.callback(interaction)
    assert player.maid_personality == "hype"

    # Cycles from hype -> chill
    await btn.callback(interaction)
    assert player.maid_personality == "chill"

    # Cycles from chill -> maid
    await btn.callback(interaction)
    assert player.maid_personality == "maid"

@pytest.mark.asyncio
async def test_soundboard_airhorn_and_rem_cheer_callback(monkeypatch):
    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={"controller_msg": True}))
    player = MagicMock()
    airhorn = AirhornDropButton(player=player, btn_data={"emoji": "💥", "label": "Airhorn"})
    cheer = RemCheerButton(player=player, btn_data={"emoji": "🌸", "label": "Rem Cheer"})

    interaction = MagicMock(spec=discord.Interaction)
    interaction.guild.id = 12345
    interaction.user.display_name = "Master"
    interaction.response.defer = AsyncMock()
    interaction.response.is_done.return_value = True
    interaction.followup.send = AsyncMock()

    await airhorn.callback(interaction)
    interaction.followup.send.assert_awaited()
    airhorn_content = interaction.followup.send.call_args[1].get("content", "")
    assert "AIRHORN DROP" in airhorn_content

    await cheer.callback(interaction)
    cheer_content = interaction.followup.send.call_args[1].get("content", "")
    assert "Rem Cheers" in cheer_content

@pytest.mark.asyncio
async def test_autodj_prompt_view_enables_autoplay():
    from voicelink.views.controller import AutoDJPromptView
    player = MagicMock()
    player.settings = {}
    player.is_privileged.return_value = True
    player.is_playing = False
    player.get_recommendations = AsyncMock(return_value=True)
    player.do_next = AsyncMock()

    view = AutoDJPromptView(player)
    interaction = MagicMock(spec=discord.Interaction)
    interaction.guild_id = 999
    interaction.user.mention = "<@123>"
    interaction.response.edit_message = AsyncMock()

    await view.start_autodj.callback(interaction)
    assert player.settings.get("autoplay") is True
    player.get_recommendations.assert_awaited_once()
    player.do_next.assert_awaited_once()
    interaction.response.edit_message.assert_awaited()

@pytest.mark.asyncio
async def test_smart_original_preference_filters_dj_remixes():
    from voicelink.pool import Node
    from voicelink.objects import Track

    node = Node(
        pool=MagicMock(),
        bot=MagicMock(),
        host="127.0.0.1",
        port=2333,
        password="pass",
        identifier="TEST_NODE"
    )
    fake_tracks_data = [
        {
            "encoded": "remix_id",
            "info": {
                "title": "Kalyani ft.Shreya Ghoshal (DJ Z Remix)",
                "author": "DJ Z",
                "length": 221000,
                "identifier": "remix_id",
                "isSeekable": True,
                "isStream": False,
                "uri": "https://soundcloud.com/dj-z/kalyani-remix",
                "artworkUrl": None,
                "isrc": None,
                "sourceName": "soundcloud"
            }
        },
        {
            "encoded": "official_id",
            "info": {
                "title": "Kalyani [From 'Think Indie'] (feat. Sai Smriti)",
                "author": "Sai Abhyankkar",
                "length": 240000,
                "identifier": "official_id",
                "isSeekable": True,
                "isStream": False,
                "uri": "https://soundcloud.com/sai-abhyankkar/kalyani",
                "artworkUrl": None,
                "isrc": None,
                "sourceName": "soundcloud"
            }
        }
    ]

    node.send = AsyncMock(return_value={"loadType": "search", "data": fake_tracks_data})

    # Search query without "remix" or "dj" -> Should prioritize the official version first!
    results = await node.get_tracks("Kalyani Shreya Ghoshal")
    assert len(results) == 2
    assert results[0].title == "Kalyani [From 'Think Indie'] (feat. Sai Smriti)"
    assert results[0].author == "Sai Abhyankkar"
    assert results[1].title == "Kalyani ft.Shreya Ghoshal (DJ Z Remix)"

    # If user explicitly requests a remix -> Keep the remix first!
    results_remix = await node.get_tracks("Kalyani remix")
    assert results_remix[0].title == "Kalyani ft.Shreya Ghoshal (DJ Z Remix)"


