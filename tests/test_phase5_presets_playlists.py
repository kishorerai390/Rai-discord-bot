from unittest.mock import AsyncMock, MagicMock
import pytest


@pytest.mark.asyncio
async def test_audio_presets_view_applies_and_clears_filters():
    """Verify AudioPresetsView lists presets, applies selected filter, and resets filters."""
    from cogs.effect import AudioPresetsView, AUDIO_PRESETS

    player = MagicMock()
    player.filters = MagicMock()
    player.filters.get_filters.return_value = []
    player.filters.has_filter.return_value = False
    player.add_filter = AsyncMock()
    player.reset_filter = AsyncMock()
    author = MagicMock()

    view = AudioPresetsView(player=player, author=author)
    select = next(item for item in view.children if getattr(item, "custom_id", None) == "audio_preset_select")
    assert {opt.value for opt in select.options} == set(AUDIO_PRESETS.keys())

    interaction = MagicMock()
    interaction.user = author
    interaction.data = {"values": ["nightcore"]}
    interaction.response.edit_message = AsyncMock()

    await view._on_preset_select(interaction)
    player.add_filter.assert_awaited_once()
    applied_filter = player.add_filter.call_args.args[0]
    assert applied_filter.tag == "nightcore"
    interaction.response.edit_message.assert_awaited_once()

    clear_interaction = MagicMock()
    clear_interaction.user = author
    clear_interaction.response.edit_message = AsyncMock()
    await view.clear_all.callback(clear_interaction)
    player.reset_filter.assert_awaited_once()
    clear_interaction.response.edit_message.assert_awaited_once()


@pytest.mark.asyncio
async def test_playlist_savequeue_creates_new_playlist_and_skips_streams(monkeypatch):
    """Verify /playlist savequeue saves current + queued non-stream tracks into a new playlist."""
    from cogs.playlist import Playlists
    from voicelink.mongodb import MongoDBHandler
    from voicelink.config import Config

    monkeypatch.setattr(
        MongoDBHandler,
        "get_user",
        AsyncMock(return_value={"200": {"name": "Favourite", "tracks": [], "type": "playlist"}}),
    )
    monkeypatch.setattr(MongoDBHandler, "get_settings", AsyncMock(return_value={}))
    update_user_mock = AsyncMock()
    monkeypatch.setattr(MongoDBHandler, "update_user", update_user_mock)
    monkeypatch.setattr(Config, "get_playlist_config", lambda self: (5, 50, 20))

    bot = MagicMock()
    cog = Playlists(bot=bot)

    t1 = MagicMock(track_id="id_1", is_stream=False)
    t_stream = MagicMock(track_id="id_stream", is_stream=True)
    t2 = MagicMock(track_id="id_2", is_stream=False)

    player = MagicMock()
    player.current = t1
    player.queue = MagicMock()
    player.queue._queue = [t_stream, t2]
    player.queue.__len__ = lambda self: 2

    ctx = MagicMock()
    ctx.interaction = None
    ctx.author = MagicMock(id=123456)
    ctx.guild = MagicMock(id=999)
    ctx.guild.voice_client = player
    ctx.response.send_message = AsyncMock()

    await Playlists.savequeue.callback(cog, ctx, name="chill")

    update_user_mock.assert_awaited_once_with(
        123456,
        {
            "$set": {
                "playlist.201": {
                    "tracks": ["id_1", "id_2"],
                    "perms": {"read": [], "write": [], "remove": []},
                    "name": "chill",
                    "type": "playlist",
                }
            }
        },
    )
    ctx.response.send_message.assert_awaited_once()
