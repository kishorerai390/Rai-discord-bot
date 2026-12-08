"""
Rem — Per-Server Dynamic Identity Manager Cog.
Exposes /identity (panel, avatar, banner, bio, preview, reset) using the shared IdentityService.
Strictly scoped to guild-specific bot profiles and authorized server admins/owners.
"""

from __future__ import annotations

import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from services.identity_service import IdentityService, MAX_BIO_LENGTH, MAX_IMAGE_BYTES, MAX_NICK_LENGTH

logger = logging.getLogger("Rem.IdentityCog")


def _is_authorized_for_identity(interaction: discord.Interaction) -> tuple[bool, Optional[str]]:
    """Allow Bot Owner, Server Owner, Administrators, or Manage Server users."""
    guild = getattr(interaction, "guild", None)
    user = getattr(interaction, "user", None)
    if not guild or not user:
        return False, "This command can only be used inside a Discord server."

    user_id = getattr(user, "id", None)
    try:
        from music_bot.config import is_bot_owner
        from voicelink import Config
        if (user_id and is_bot_owner(user_id)) or user_id in getattr(Config(), "bot_access_user", ()):
            return True, None
    except Exception:
        pass

    if getattr(guild, "owner_id", None) == user_id:
        return True, None

    perms = getattr(user, "guild_permissions", None)
    if perms and (getattr(perms, "administrator", False) or getattr(perms, "manage_guild", False)):
        return True, None

    return False, "Only the **Server Owner** or an **Administrator** (`Manage Server`) can manage Rem's server identity."


def _build_identity_embed(guild: discord.Guild, identity: dict, *, title: str = "🎭 Rem Server Identity") -> discord.Embed:
    is_custom = bool(identity.get("is_customized"))
    embed = discord.Embed(
        title=title,
        description=(
            f"Server-specific profile for **{guild.name}**.\n"
            f"Status: **{'Customized' if is_custom else 'Default Global Rem Identity'}**"
        ),
        color=discord.Color.purple() if is_custom else discord.Color.blurple(),
    )
    nick = identity.get("nick") or "*Default (`Rem`)*"
    embed.add_field(name="Server Name / Nickname", value=nick[:1024], inline=True)
    bio = identity.get("bio") or "*Not set (using default)*"
    embed.add_field(name="Bio", value=bio[:1024], inline=False)
    if identity.get("updated_at"):
        by_txt = f"<@{identity['updated_by']}>" if identity.get("updated_by") else "System"
        embed.add_field(name="Last Updated", value=f"{identity['updated_at']} by {by_txt}", inline=False)

    avatar_url = identity.get("avatar_url")
    if avatar_url and str(avatar_url).startswith(("http://", "https://")):
        embed.set_thumbnail(url=str(avatar_url))

    banner_url = identity.get("banner_url")
    if banner_url and str(banner_url).startswith(("http://", "https://")):
        embed.set_image(url=str(banner_url))

    embed.set_footer(text=f"Server ID: {guild.id} • Global Rem identity is never modified")
    return embed


class BioEditModal(discord.ui.Modal, title="Customize Rem Server Bio"):
    bio_input = discord.ui.TextInput(
        label="Server-Specific Bio",
        placeholder="e.g. Playing lossless anime & gaming tracks for this server!",
        style=discord.TextStyle.paragraph,
        required=True,
        max_length=MAX_BIO_LENGTH,
    )

    def __init__(self, cog: "IdentityCog", guild: discord.Guild):
        super().__init__()
        self.cog = cog
        self.guild = guild

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        svc = self.cog._get_service()
        res = await svc.update_identity(
            self.cog.bot,
            self.guild.id,
            actor_id=interaction.user.id,
            bio=self.bio_input.value,
        )
        if not res.success:
            return await interaction.followup.send(f"❌ {res.error}", ephemeral=True)
        embed = _build_identity_embed(self.guild, res.identity, title="✅ Server Bio Updated")
        await interaction.followup.send(embed=embed, ephemeral=True)


class IdentityPanelView(discord.ui.View):
    """Interactive management panel for /identity."""

    def __init__(self, cog: "IdentityCog", guild: discord.Guild, author_id: int):
        super().__init__(timeout=180)
        self.cog = cog
        self.guild = guild
        self.author_id = author_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        ok, err = _is_authorized_for_identity(interaction)
        if not ok:
            await interaction.response.send_message(f"❌ {err}", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Edit Bio", style=discord.ButtonStyle.primary, emoji="📝")
    async def edit_bio_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(BioEditModal(self.cog, self.guild))

    @discord.ui.button(label="Refresh Preview", style=discord.ButtonStyle.secondary, emoji="🔄")
    async def refresh_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        identity = await self.cog._get_service().get_identity(self.cog.bot, self.guild.id)
        await interaction.edit_original_response(embed=_build_identity_embed(self.guild, identity), view=self)

    @discord.ui.button(label="Sync from Server", style=discord.ButtonStyle.secondary, emoji="✨")
    async def sync_server_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        res = await self.cog._get_service().sync_from_guild(
            self.cog.bot,
            self.guild.id,
            actor_id=interaction.user.id,
        )
        if not res.success:
            return await interaction.followup.send(f"❌ {res.error}", ephemeral=True)
        embed = _build_identity_embed(self.guild, res.identity, title="✨ Synced Identity from Server")
        if res.warnings:
            embed.add_field(name="Notices", value="\n".join(res.warnings)[:1000], inline=False)
        await interaction.followup.send(embed=embed, ephemeral=True)

    @discord.ui.button(label="Reset to Default", style=discord.ButtonStyle.danger, emoji="🗑️")
    async def reset_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        res = await self.cog._get_service().reset_identity(
            self.cog.bot,
            self.guild.id,
            actor_id=interaction.user.id,
        )
        if not res.success:
            return await interaction.followup.send(f"❌ {res.error}", ephemeral=True)
        embed = _build_identity_embed(self.guild, res.identity, title="🔄 Server Identity Reset")
        await interaction.followup.send(embed=embed, ephemeral=True)


class IdentityCog(commands.Cog):
    """Cog providing /identity commands backed by IdentityService."""

    identity_group = app_commands.Group(
        name="identity",
        description="Customize Rem's server-specific avatar, banner, and bio",
    )

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _get_service(self) -> IdentityService:
        return IdentityService(db=getattr(self.bot, "app_db", None))

    @identity_group.command(name="panel", description="Open the interactive server identity management panel")
    async def identity_panel(self, interaction: discord.Interaction):
        ok, err = _is_authorized_for_identity(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        identity = await self._get_service().get_identity(self.bot, interaction.guild.id)
        view = IdentityPanelView(self, interaction.guild, interaction.user.id)
        await interaction.followup.send(
            embed=_build_identity_embed(interaction.guild, identity),
            view=view,
            ephemeral=True,
        )

    @identity_group.command(name="avatar", description="Upload or change Rem's server-specific avatar")
    @app_commands.describe(image="PNG, JPG, GIF, or WEBP image (max 8 MB)")
    async def identity_avatar(self, interaction: discord.Interaction, image: discord.Attachment):
        ok, err = _is_authorized_for_identity(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        if image.size and image.size > MAX_IMAGE_BYTES:
            return await interaction.response.send_message("❌ Image exceeds maximum size of 8 MB.", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        raw = await image.read()
        res = await self._get_service().update_identity(
            self.bot,
            interaction.guild.id,
            actor_id=interaction.user.id,
            avatar_bytes=raw,
        )
        if not res.success:
            return await interaction.followup.send(f"❌ {res.error}", ephemeral=True)
        await interaction.followup.send(
            embed=_build_identity_embed(interaction.guild, res.identity, title="✅ Server Avatar Updated"),
            ephemeral=True,
        )

    @identity_group.command(name="banner", description="Customize Rem's server-specific banner (where supported)")
    @app_commands.describe(image="PNG, JPG, GIF, or WEBP image (max 8 MB)")
    async def identity_banner(self, interaction: discord.Interaction, image: discord.Attachment):
        ok, err = _is_authorized_for_identity(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        if image.size and image.size > MAX_IMAGE_BYTES:
            return await interaction.response.send_message("❌ Image exceeds maximum size of 8 MB.", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        raw = await image.read()
        res = await self._get_service().update_identity(
            self.bot,
            interaction.guild.id,
            actor_id=interaction.user.id,
            banner_bytes=raw,
        )
        if not res.success:
            return await interaction.followup.send(f"❌ {res.error}", ephemeral=True)
        await interaction.followup.send(
            embed=_build_identity_embed(interaction.guild, res.identity, title="✅ Server Banner Updated"),
            ephemeral=True,
        )

    @identity_group.command(name="bio", description="Customize Rem's server-specific bio (where supported)")
    @app_commands.describe(text="New server-specific bio (max 190 characters)")
    async def identity_bio(self, interaction: discord.Interaction, text: str):
        ok, err = _is_authorized_for_identity(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        res = await self._get_service().update_identity(
            self.bot,
            interaction.guild.id,
            actor_id=interaction.user.id,
            bio=text,
        )
        if not res.success:
            return await interaction.followup.send(f"❌ {res.error}", ephemeral=True)
        await interaction.followup.send(
            embed=_build_identity_embed(interaction.guild, res.identity, title="✅ Server Bio Updated"),
            ephemeral=True,
        )

    @identity_group.command(name="name", description="Change Rem's server-specific nickname")
    @app_commands.describe(nickname="New server nickname (max 32 characters)")
    async def identity_name(self, interaction: discord.Interaction, nickname: str):
        ok, err = _is_authorized_for_identity(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        res = await self._get_service().update_identity(
            self.bot,
            interaction.guild.id,
            actor_id=interaction.user.id,
            nick=nickname[:MAX_NICK_LENGTH],
        )
        if not res.success:
            return await interaction.followup.send(f"❌ {res.error}", ephemeral=True)
        await interaction.followup.send(
            embed=_build_identity_embed(interaction.guild, res.identity, title="✅ Server Nickname Updated"),
            ephemeral=True,
        )

    @identity_group.command(name="sync", description="Auto-sync Rem's avatar, banner, and name from this server")
    async def identity_sync(self, interaction: discord.Interaction):
        ok, err = _is_authorized_for_identity(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        res = await self._get_service().sync_from_guild(
            self.bot,
            interaction.guild.id,
            actor_id=interaction.user.id,
        )
        if not res.success:
            return await interaction.followup.send(f"❌ {res.error}", ephemeral=True)
        embed = _build_identity_embed(interaction.guild, res.identity, title="✨ Synced Identity from Server")
        if res.warnings:
            embed.add_field(name="Notices", value="\n".join(res.warnings)[:1000], inline=False)
        await interaction.followup.send(embed=embed, ephemeral=True)

    @identity_group.command(name="preview", description="Preview Rem's current server-specific identity")
    async def identity_preview(self, interaction: discord.Interaction):
        ok, err = _is_authorized_for_identity(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        identity = await self._get_service().get_identity(self.bot, interaction.guild.id)
        await interaction.followup.send(
            embed=_build_identity_embed(interaction.guild, identity, title="🔍 Current Server Identity Preview"),
            ephemeral=True,
        )

    @identity_group.command(name="reset", description="Restore Rem's default identity for this server")
    async def identity_reset(self, interaction: discord.Interaction):
        ok, err = _is_authorized_for_identity(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        res = await self._get_service().reset_identity(
            self.bot,
            interaction.guild.id,
            actor_id=interaction.user.id,
        )
        if not res.success:
            return await interaction.followup.send(f"❌ {res.error}", ephemeral=True)
        embed = _build_identity_embed(interaction.guild, res.identity, title="🔄 Server Identity Restored to Default")
        if res.warnings:
            embed.add_field(name="Notices", value="\n".join(res.warnings)[:1000], inline=False)
        await interaction.followup.send(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(IdentityCog(bot))
