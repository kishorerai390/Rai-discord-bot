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

@pytest.mark.asyncio
async def test_progress_ticker_lifecycle_and_auto_updates():
    from voicelink.player import Player
    from voicelink.objects import Track

    player = MagicMock()
    player._progress_updater_task = None
    player.is_playing = True
    player.is_paused = False
    player._is_dead = False
    player._updating = False
    player.controller = AsyncMock()
    player.current = MagicMock(spec=Track)
    player.build_embed = MagicMock()
    embed_mock = MagicMock()
    embed_mock.color = 0xa855f7
    player.build_embed.return_value = embed_mock

    # Test ticker loop body manually
    player._logger = MagicMock()
    player._progress_ticker_loop = Player._progress_ticker_loop.__get__(player, Player)
    player.start_progress_ticker = Player.start_progress_ticker.__get__(player, Player)
    player.stop_progress_ticker = Player.stop_progress_ticker.__get__(player, Player)

    # Start ticker creates a task on loop
    loop = MagicMock()
    loop.is_running.return_value = True
    loop.create_task = MagicMock(return_value=MagicMock(done=MagicMock(return_value=False)))
    player.bot = MagicMock(loop=loop)

    player.start_progress_ticker()
    assert player._progress_updater_task is not None
    loop.create_task.assert_called_once()

    # Calling start again while running should be idempotent
    player.start_progress_ticker()
    assert loop.create_task.call_count == 1

    # Stopping ticker cancels task
    task = player._progress_updater_task
    player.stop_progress_ticker()
    task.cancel.assert_called_once()
    assert player._progress_updater_task is None

def test_sound_stage_description_layout_no_wrap():
    from voicelink.player import Player
    from voicelink.objects import Track

    player = MagicMock()
    player.settings = {}
    player.hype_count = 0
    player.autoplay = True
    player.is_paused = False
    player.maid_personality = "maid"
    player.position = 1000
    player.bot = MagicMock()
    player.bot.user.display_avatar.url = "https://example.com/avatar.png"
    player._ph = MagicMock()

    track = MagicMock(spec=Track)
    track.title = "Radhimaa [From 'Think Indie']"
    track.author = "Sai Abhyankkar"
    track.length = 259000
    track.uri = "https://music.youtube.com/watch?v=123"
    track.requester = MagicMock(id=98765)

    embed = Player.build_embed(player, current_track=track)
    assert embed.description is not None
    # Verify requester line is clean and not causing Hype/Auto DJ to break
    assert "> 🎧 **Requester:** <@98765>" in embed.description
    assert "💖 **Hype:** `0` • ♾️ **Auto DJ:** `On`" in embed.description
    assert "`0:01`" in embed.description
    assert "`4:19`" in embed.description



