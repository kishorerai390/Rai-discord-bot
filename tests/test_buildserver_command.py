from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

from cogs.settings import Settings


@pytest.mark.asyncio
async def test_buildserver_creates_layout_and_keeps_server_name():
    bot = MagicMock()
    cog = Settings(bot)

    created_roles = []
    created_cats = []
    created_text = []
    created_voice = []

    async def fake_create_role(**kwargs):
        r = SimpleNamespace(name=kwargs["name"])
        created_roles.append(r.name)
        return r

    async def fake_create_text(**kwargs):
        ch = SimpleNamespace(
            name=kwargs["name"],
            type=discord.ChannelType.text,
            send=AsyncMock(),
        )
        created_text.append((kwargs["category"].name, ch.name, kwargs.get("slowmode_delay", 0)))
        return ch

    async def fake_create_voice(**kwargs):
        ch = SimpleNamespace(name=kwargs["name"], type=discord.ChannelType.voice)
        created_voice.append((kwargs["category"].name, ch.name))
        return ch

    async def fake_create_category(**kwargs):
        cat = SimpleNamespace(name=kwargs["name"], channels=[])
        created_cats.append(cat.name)
        return cat

    guild = MagicMock()
    guild.id = 1578676004095004672
    guild.name = "My Chill Server"
    guild.owner_id = 999999
    guild.roles = []
    guild.categories = []
    guild.channels = []
    guild.default_role = MagicMock(name="@everyone")
    guild.me = MagicMock()
    guild.me.guild_permissions = SimpleNamespace(manage_channels=True, manage_roles=True)
    guild.create_role = AsyncMock(side_effect=fake_create_role)
    guild.create_category = AsyncMock(side_effect=fake_create_category)
    guild.create_text_channel = AsyncMock(side_effect=fake_create_text)
    guild.create_voice_channel = AsyncMock(side_effect=fake_create_voice)
    guild.edit = AsyncMock()
    bot.get_guild.return_value = guild

    interaction = MagicMock()
    interaction.user = SimpleNamespace(id=999999)
    interaction.guild = guild
    interaction.channel = None
    interaction.response = MagicMock()
    interaction.response.defer = AsyncMock()
    interaction.response.send_message = AsyncMock()
    interaction.followup = MagicMock()
    interaction.followup.send = AsyncMock()

    await cog.buildserver.callback(cog, interaction, guild_id="1578676004095004672", clear_existing=False)

    def to_italic(text: str) -> str:
        return "".join("\u210e" if c == "h" else chr(0x1D44E + ord(c) - ord("a")) if "a" <= c <= "z" else c for c in text)

    guild.edit.assert_not_awaited()
    assert to_italic("queen") in created_roles
    assert to_italic("angels") in created_roles
    assert created_cats == [to_italic(c) for c in ("welcome mat", "the hangout", "cozy corner", "voice")]
    assert (to_italic("the hangout"), to_italic("spill-the-tea"), 10) in created_text
    assert (to_italic("voice"), to_italic("girl-talk")) in created_voice
    assert (to_italic("voice"), to_italic("duo")) in created_voice
    interaction.followup.send.assert_awaited_once()
    msg = interaction.followup.send.await_args.args[0]
    assert "My Chill Server" in msg
    assert "server name kept" in msg


@pytest.mark.asyncio
async def test_buildserver_rejects_unauthorized_user():
    bot = MagicMock()
    cog = Settings(bot)

    guild = MagicMock()
    guild.id = 1578676004095004672
    guild.owner_id = 999999
    bot.get_guild.return_value = guild

    interaction = MagicMock()
    interaction.user = SimpleNamespace(id=111111)
    interaction.guild = guild
    interaction.response = MagicMock()
    interaction.response.send_message = AsyncMock()

    await cog.buildserver.callback(cog, interaction, guild_id="1578676004095004672")

    interaction.response.send_message.assert_awaited_once()
    assert "Only the server owner or bot owner" in interaction.response.send_message.await_args.args[0]
