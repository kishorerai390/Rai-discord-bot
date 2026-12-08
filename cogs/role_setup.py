"""
KROVEX — Automatic Server Role Setup Cog.
Exposes /setup roles (create, preview, sync, status, opt_in) and handles on_guild_join
behind the AUTO_ROLE_SETUP feature flag (default: false) and server-owner opt-in.
"""

from __future__ import annotations

import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from services.role_setup_service import (
    KROVEX_ROLE_SPECS,
    RoleSetupResult,
    RoleSetupService,
    SETUP_VERSION,
    is_auto_role_setup_enabled,
)

logger = logging.getLogger("KROVEX.RoleSetupCog")


def _is_bot_owner_user(user_id: Optional[int]) -> bool:
    if not user_id:
        return False
    try:
        from music_bot.config import is_bot_owner
        from voicelink import Config
        return bool(is_bot_owner(user_id) or user_id in getattr(Config(), "bot_access_user", ()))
    except Exception:
        return False


def _is_authorized_for_role_setup(interaction: discord.Interaction) -> tuple[bool, Optional[str]]:
    """Enforce bot owner or server owner / administrator + Manage Roles check."""
    guild = getattr(interaction, "guild", None)
    user = getattr(interaction, "user", None)
    if not guild or not user:
        return False, "This command can only be used inside a Discord server."

    user_id = getattr(user, "id", None)
    if _is_bot_owner_user(user_id):
        return True, None

    is_owner = getattr(guild, "owner_id", None) == user_id
    perms = getattr(user, "guild_permissions", None)
    is_admin = bool(perms and getattr(perms, "administrator", False))
    has_manage_roles = bool(perms and getattr(perms, "manage_roles", False))

    if not is_owner and not is_admin:
        return False, "Only the **Server Owner** or an **Administrator** can run role setup."

    if not is_owner and not has_manage_roles:
        return False, "You need the **Manage Roles** permission to run role setup."

    return True, None


class ConfirmRoleSyncView(discord.ui.View):
    """Explicit confirmation prompt before modifying existing server roles."""

    def __init__(self, guild: discord.Guild, db, author_id: int, pending_names: list[str]):
        super().__init__(timeout=60)
        self.guild = guild
        self.db = db
        self.author_id = author_id
        self.pending_names = pending_names
        self.confirmed: Optional[bool] = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "Only the administrator who initiated `/setup roles sync` can confirm this change.",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(label="Confirm Update", style=discord.ButtonStyle.danger, emoji="✅")
    async def confirm_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.confirmed = True
        self.stop()
        await interaction.response.defer(ephemeral=True)
        res = await RoleSetupService.apply_setup(
            self.guild,
            db=self.db,
            sync_hierarchy=True,
            confirm_overwrite=True,
            rollback_on_failure=True,
            actor_id=interaction.user.id,
        )
        embed = _build_result_embed("KROVEX Role Sync (Confirmed)", res)
        await interaction.edit_original_response(embed=embed, view=None)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary, emoji="✖️")
    async def cancel_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.confirmed = False
        self.stop()
        await interaction.response.edit_message(
            content="Role modification cancelled. Existing roles were left untouched.",
            embed=None,
            view=None,
        )


def _build_result_embed(title: str, res: RoleSetupResult) -> discord.Embed:
    from utils.emojis import get_emoji
    color = discord.Color.green() if res.success else discord.Color.orange()
    if res.error and not res.created and not res.updated:
        color = discord.Color.red()

    badge = get_emoji("redcheck") if res.success else get_emoji("blackcrown")
    embed = discord.Embed(title=f"{badge} {title}", color=color)
    if res.error:
        embed.add_field(name="Error", value=res.error[:1000], inline=False)
    embed.add_field(name="Created", value=str(len(res.created)), inline=True)
    embed.add_field(name="Updated", value=str(len(res.updated)), inline=True)
    embed.add_field(name="Preserved", value=str(len(res.preserved)), inline=True)

    if res.rolled_back:
        embed.add_field(
            name="Rolled Back",
            value=", ".join(res.rolled_back[:15]),
            inline=False,
        )
    if res.needs_confirmation:
        embed.add_field(
            name="Modified Settings Preserved (Needs Confirmation)",
            value=", ".join(res.needs_confirmation[:15]),
            inline=False,
        )
    if res.hierarchy_warnings:
        embed.add_field(
            name="Hierarchy Notices",
            value="\n".join(f"• {w}" for w in res.hierarchy_warnings[:6])[:1000],
            inline=False,
        )
    if res.failed:
        err_lines = [f"• **{k}**: {v}" for k, v in list(res.failed.items())[:6]]
        embed.add_field(name="Failures", value="\n".join(err_lines)[:1000], inline=False)

    embed.set_footer(text=f"KROVEX Role Setup v{SETUP_VERSION}")
    return embed


class RoleSetupCog(commands.Cog):
    """Cog providing /setup roles commands and guild_join automatic setup."""

    setup_group = app_commands.Group(name="setup", description="KROVEX server setup commands")
    roles_group = app_commands.Group(
        name="roles",
        description="KROVEX automatic role hierarchy setup",
        parent=setup_group,
    )

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _get_db(self):
        return getattr(self.bot, "app_db", None)

    @roles_group.command(name="create", description="Create missing recommended KROVEX roles")
    async def setup_roles_create(self, interaction: discord.Interaction):
        ok, err = _is_authorized_for_role_setup(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        has_perm, perm_err, _ = RoleSetupService.check_bot_permissions(interaction.guild)
        if not has_perm:
            return await interaction.response.send_message(f"❌ {perm_err}", ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        res = await RoleSetupService.apply_setup(
            interaction.guild,
            db=self._get_db(),
            sync_hierarchy=True,
            confirm_overwrite=False,
            rollback_on_failure=True,
            actor_id=interaction.user.id,
        )
        await interaction.followup.send(embed=_build_result_embed("KROVEX Role Setup", res), ephemeral=True)

    @roles_group.command(name="preview", description="Preview KROVEX roles that would be created or updated")
    async def setup_roles_preview(self, interaction: discord.Interaction):
        ok, err = _is_authorized_for_role_setup(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        items = RoleSetupService.generate_preview(interaction.guild)
        to_create = [i.spec.name for i in items if i.action == "create"]
        to_update = [f"{i.spec.name} ({', '.join(i.diffs)})" for i in items if i.action == "update_pending_confirm"]
        blocked = [i.reason or i.spec.name for i in items if i.action == "blocked_hierarchy"]
        preserved = [i.spec.name for i in items if i.action == "preserve"]

        embed = discord.Embed(
            title="🔍 KROVEX Role Setup Preview",
            description=f"Total template roles: **{len(KROVEX_ROLE_SPECS)}**",
            color=discord.Color.blurple(),
        )
        embed.add_field(
            name=f"Will Create ({len(to_create)})",
            value=", ".join(to_create) if to_create else "None",
            inline=False,
        )
        embed.add_field(
            name=f"Would Update With Confirmation ({len(to_update)})",
            value="\n".join(f"• {u}" for u in to_update[:10]) if to_update else "None",
            inline=False,
        )
        embed.add_field(
            name=f"Already Matching ({len(preserved)})",
            value=str(len(preserved)),
            inline=True,
        )
        if blocked:
            embed.add_field(
                name=f"Blocked by Hierarchy ({len(blocked)})",
                value="\n".join(f"• {b}" for b in blocked[:6])[:1000],
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @roles_group.command(name="sync", description="Synchronize missing KROVEX roles and role hierarchy")
    @app_commands.describe(update_existing="Request confirmation to update differing existing KROVEX roles")
    async def setup_roles_sync(self, interaction: discord.Interaction, update_existing: bool = False):
        ok, err = _is_authorized_for_role_setup(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        has_perm, perm_err, _ = RoleSetupService.check_bot_permissions(interaction.guild)
        if not has_perm:
            return await interaction.response.send_message(f"❌ {perm_err}", ephemeral=True)

        if update_existing:
            preview = RoleSetupService.generate_preview(interaction.guild)
            pending = [i.spec.name for i in preview if i.action == "update_pending_confirm"]
            if pending:
                view = ConfirmRoleSyncView(interaction.guild, self._get_db(), interaction.user.id, pending)
                embed = discord.Embed(
                    title="⚠️ Confirm Existing Role Updates",
                    description=(
                        "The following existing roles match KROVEX role names but have different colors, "
                        "hoist, or permissions. Confirm to update them (missing roles will also be created):\n\n"
                        + "\n".join(f"• {name}" for name in pending)
                    ),
                    color=discord.Color.orange(),
                )
                return await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

        await interaction.response.defer(ephemeral=True)
        res = await RoleSetupService.apply_setup(
            interaction.guild,
            db=self._get_db(),
            sync_hierarchy=True,
            confirm_overwrite=False,
            rollback_on_failure=True,
            actor_id=interaction.user.id,
        )
        await interaction.followup.send(embed=_build_result_embed("KROVEX Role Sync", res), ephemeral=True)

    @roles_group.command(name="status", description="Display current KROVEX role setup status")
    async def setup_roles_status(self, interaction: discord.Interaction):
        ok, err = _is_authorized_for_role_setup(interaction)
        if not ok:
            return await interaction.response.send_message(f"❌ {err}", ephemeral=True)

        db = self._get_db()
        records = await db.get_auto_role_records(interaction.guild.id) if (db and hasattr(db, "get_auto_role_records")) else []
        settings = await db.get_auto_role_guild_settings(interaction.guild.id) if (db and hasattr(db, "get_auto_role_guild_settings")) else {}
        has_perm, perm_err, bot_top = RoleSetupService.check_bot_permissions(interaction.guild)
        preview = RoleSetupService.generate_preview(interaction.guild)
        missing = sum(1 for i in preview if i.action == "create")

        embed = discord.Embed(title="📊 KROVEX Role Setup Status", color=discord.Color.purple())
        embed.add_field(name="Global Flag (`AUTO_ROLE_SETUP`)", value=str(is_auto_role_setup_enabled()), inline=True)
        embed.add_field(name="Owner Auto-Setup Opt-In", value=str(bool(settings.get("auto_setup_opt_in", False))), inline=True)
        embed.add_field(name="Bot Manage Roles", value="✅ Yes" if has_perm else f"❌ {perm_err}", inline=True)
        embed.add_field(name="Bot Top Role Position", value=str(bot_top), inline=True)
        embed.add_field(name="Missing Template Roles", value=f"{missing}/{len(KROVEX_ROLE_SPECS)}", inline=True)
        embed.add_field(name="DB Tracked Roles", value=str(len(records)), inline=True)
        if settings.get("last_setup_status"):
            embed.add_field(
                name="Last Run",
                value=f"{settings['last_setup_status']} ({settings.get('last_setup_timestamp', 'n/a')})",
                inline=False,
            )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @roles_group.command(name="opt_in", description="Enable or disable automatic KROVEX role setup on guild join (Server Owner only)")
    @app_commands.describe(enabled="Whether to allow automatic missing-role creation on join", admin_channel="Optional admin channel for summaries")
    async def setup_roles_opt_in(
        self,
        interaction: discord.Interaction,
        enabled: bool,
        admin_channel: Optional[discord.TextChannel] = None,
    ):
        if not interaction.guild or (
            interaction.guild.owner_id != interaction.user.id
            and not _is_bot_owner_user(getattr(interaction.user, "id", None))
        ):
            return await interaction.response.send_message(
                "❌ Only the **Server Owner** can change automatic role setup opt-in.",
                ephemeral=True,
            )

        db = self._get_db()
        if db and hasattr(db, "upsert_auto_role_guild_settings"):
            await db.upsert_auto_role_guild_settings(
                interaction.guild.id,
                auto_setup_opt_in=enabled,
                admin_channel_id=admin_channel.id if admin_channel else None,
            )
        await interaction.response.send_message(
            f"✅ Automatic KROVEX role setup opt-in set to **{enabled}**"
            + (f" (summary channel: {admin_channel.mention})" if admin_channel else "")
            + f". Global `AUTO_ROLE_SETUP` flag is currently `{is_auto_role_setup_enabled()}`.",
            ephemeral=True,
        )

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild):
        try:
            await RoleSetupService.handle_guild_join(guild, db=self._get_db())
        except Exception as exc:
            logger.error(f"[RoleSetup] Unhandled on_guild_join error for guild {guild.id}: {exc}", exc_info=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(RoleSetupCog(bot))
