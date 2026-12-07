"""
KROVEX — Automatic Server Role Setup Service.
Provides idempotent, hierarchy-aware, permission-scoped Discord role provisioning
with preview, sync, status reporting, rollback on critical failure, and opt-in
guild_join automation behind the AUTO_ROLE_SETUP feature flag (default: false).
"""

from __future__ import annotations

import asyncio
import datetime
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

import discord

logger = logging.getLogger("KROVEX.RoleSetup")

SETUP_VERSION = "1.0.0"


def is_auto_role_setup_enabled() -> bool:
    """Return True only when AUTO_ROLE_SETUP env flag is explicitly enabled."""
    return os.getenv("AUTO_ROLE_SETUP", "false").strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class RoleSpec:
    """Immutable specification for a KROVEX-managed server role."""

    name: str
    hex_color: str
    category: str
    permission_profile: str
    hoist: bool
    mentionable: bool = False

    @property
    def color(self) -> discord.Color:
        return discord.Color(int(self.hex_color.lstrip("#"), 16))


# Ordered highest -> lowest in Discord role hierarchy
KROVEX_ROLE_SPECS: Tuple[RoleSpec, ...] = (
    # Leadership
    RoleSpec("👑 Owner", "#E74C3C", "Leadership", "owner", hoist=True),
    RoleSpec("💎 Co-Owner", "#E056FD", "Leadership", "co_owner", hoist=True),
    RoleSpec("⚜️ Head Admin", "#F1C40F", "Leadership", "head_admin", hoist=True),
    RoleSpec("🛡️ Administrator", "#E67E22", "Leadership", "administrator", hoist=True),
    # Moderation
    RoleSpec("🔨 Head Moderator", "#3498DB", "Moderation", "head_moderator", hoist=True),
    RoleSpec("⚔️ Moderator", "#2980B9", "Moderation", "moderator", hoist=True),
    RoleSpec("🧹 Junior Moderator", "#1ABC9C", "Moderation", "junior_moderator", hoist=True),
    RoleSpec("🤝 Helper", "#2ECC71", "Moderation", "helper", hoist=True),
    # Special Members
    RoleSpec("💠 Server Booster", "#FF73FA", "Special Members", "special", hoist=False),
    RoleSpec("🌟 VIP", "#F39C12", "Special Members", "special", hoist=False),
    RoleSpec("🏆 OG Member", "#9B59B6", "Special Members", "special", hoist=False),
    RoleSpec("🎭 Event Winner", "#D35400", "Special Members", "special", hoist=False),
    # Community
    RoleSpec("💜 Regular", "#A78BFA", "Community", "community", hoist=False),
    RoleSpec("✨ Member", "#D8B4FE", "Community", "community", hoist=False),
    RoleSpec("🌱 New Member", "#95A5A6", "Community", "community", hoist=False),
    # Utility
    RoleSpec("🎮 Gamer", "#5865F2", "Utility", "utility", hoist=False),
    RoleSpec("🎧 Music Lover", "#9B59B6", "Utility", "utility", hoist=False),
    RoleSpec("🍿 Anime", "#E67E22", "Utility", "utility", hoist=False),
    RoleSpec("📢 Announcement Ping", "#2ECC71", "Utility", "utility", hoist=False),
    RoleSpec("🎉 Event Ping", "#3498DB", "Utility", "utility", hoist=False),
)


def build_permissions_for_profile(profile: str) -> discord.Permissions:
    """Build scoped discord.Permissions for a KROVEX role profile. Never grants administrator."""
    p = discord.Permissions.none()
    if profile == "owner":
        # Full authority belongs to the actual Discord server owner; role holds basic chat perms only.
        p.update(view_channel=True, send_messages=True, read_message_history=True)
    elif profile in ("co_owner", "head_admin"):
        p.update(
            manage_channels=True,
            manage_messages=True,
            manage_events=True,
            manage_nicknames=True,
            kick_members=True,
            ban_members=True,
            moderate_members=True,
            view_audit_log=True,
        )
    elif profile == "administrator":
        p.update(
            manage_messages=True,
            manage_channels=True,
            manage_events=True,
            kick_members=True,
            ban_members=True,
            moderate_members=True,
        )
    elif profile == "head_moderator":
        p.update(
            manage_messages=True,
            kick_members=True,
            ban_members=True,
            moderate_members=True,
            view_audit_log=True,
        )
    elif profile == "moderator":
        p.update(
            manage_messages=True,
            kick_members=True,
            moderate_members=True,
            view_audit_log=True,
        )
    elif profile == "junior_moderator":
        p.update(manage_messages=True, moderate_members=True)
    elif profile == "helper":
        p.update(view_channel=True, send_messages=True, read_message_history=True)
    # special / community / utility remain discord.Permissions.none()
    p.administrator = False
    return p


@dataclass
class RolePreviewItem:
    spec: RoleSpec
    action: str  # "create", "preserve", "update_pending_confirm", "blocked_hierarchy"
    existing_role_id: Optional[int] = None
    diffs: List[str] = field(default_factory=list)
    reason: Optional[str] = None


@dataclass
class RoleSetupResult:
    guild_id: int
    success: bool
    created: List[str] = field(default_factory=list)
    updated: List[str] = field(default_factory=list)
    preserved: List[str] = field(default_factory=list)
    needs_confirmation: List[str] = field(default_factory=list)
    failed: Dict[str, str] = field(default_factory=dict)
    rolled_back: List[str] = field(default_factory=list)
    hierarchy_warnings: List[str] = field(default_factory=list)
    error: Optional[str] = None


class RoleSetupService:
    """Core service for KROVEX automatic & command-driven server role setup."""

    @staticmethod
    def check_bot_permissions(guild: discord.Guild) -> Tuple[bool, Optional[str], int]:
        """Verify bot has manage_roles and inspect its highest role position."""
        me = getattr(guild, "me", None)
        if not me:
            return False, "Bot member record is unavailable in this guild.", 0
        perms = getattr(me, "guild_permissions", None)
        if not perms or not getattr(perms, "manage_roles", False):
            return False, "Bot is missing the **Manage Roles** permission.", getattr(getattr(me, "top_role", None), "position", 0)
        top_pos = getattr(getattr(me, "top_role", None), "position", 0)
        if top_pos <= 1:
            return True, None, top_pos
        return True, None, top_pos

    @staticmethod
    def find_exact_role(guild: discord.Guild, role_name: str) -> Optional[discord.Role]:
        """Identify existing role by exact configured name (never duplicates)."""
        for role in getattr(guild, "roles", []) or []:
            if getattr(role, "name", None) == role_name:
                return role
        return None

    @staticmethod
    def _diff_role(role: discord.Role, spec: RoleSpec) -> List[str]:
        diffs: List[str] = []
        target_color = spec.color.value
        actual_color = getattr(getattr(role, "color", None), "value", None)
        if actual_color != target_color:
            diffs.append(f"color (#{actual_color or 0:06X} -> {spec.hex_color})")
        if bool(getattr(role, "hoist", False)) != spec.hoist:
            diffs.append(f"hoist ({getattr(role, 'hoist', False)} -> {spec.hoist})")
        if bool(getattr(role, "mentionable", False)) != spec.mentionable:
            diffs.append(f"mentionable ({getattr(role, 'mentionable', False)} -> {spec.mentionable})")
        target_perms = build_permissions_for_profile(spec.permission_profile)
        actual_perms = getattr(role, "permissions", None)
        if actual_perms is not None and getattr(actual_perms, "value", None) != target_perms.value:
            diffs.append("permissions")
        return diffs

    @classmethod
    def generate_preview(cls, guild: discord.Guild) -> List[RolePreviewItem]:
        """Generate a non-destructive preview of roles to create, preserve, or confirm-update."""
        _, _, bot_top_pos = cls.check_bot_permissions(guild)
        items: List[RolePreviewItem] = []
        for spec in KROVEX_ROLE_SPECS:
            existing = cls.find_exact_role(guild, spec.name)
            if not existing:
                items.append(RolePreviewItem(spec=spec, action="create"))
                continue

            diffs = cls._diff_role(existing, spec)
            existing_pos = getattr(existing, "position", 0)
            if diffs:
                if bot_top_pos and existing_pos >= bot_top_pos:
                    items.append(
                        RolePreviewItem(
                            spec=spec,
                            action="blocked_hierarchy",
                            existing_role_id=existing.id,
                            diffs=diffs,
                            reason=f"Role '{spec.name}' (pos {existing_pos}) is at or above bot top role (pos {bot_top_pos}).",
                        )
                    )
                else:
                    items.append(
                        RolePreviewItem(
                            spec=spec,
                            action="update_pending_confirm",
                            existing_role_id=existing.id,
                            diffs=diffs,
                        )
                    )
            else:
                items.append(
                    RolePreviewItem(
                        spec=spec,
                        action="preserve",
                        existing_role_id=existing.id,
                    )
                )
        return items

    @staticmethod
    async def _discord_call_with_ratelimit(coro_factory):
        """Execute a Discord REST call with simple 429 retry-after handling."""
        for attempt in range(3):
            try:
                return await coro_factory()
            except discord.HTTPException as exc:
                if getattr(exc, "status", None) == 429 and attempt < 2:
                    retry_after = float(getattr(exc, "retry_after", 1.5) or 1.5)
                    await asyncio.sleep(min(max(retry_after, 0.5), 10.0))
                    continue
                raise

    @classmethod
    async def _record_role_db(
        cls,
        db: Any,
        guild_id: int,
        spec: RoleSpec,
        role_id: Optional[int],
        status: str,
        timestamp: str,
    ) -> None:
        if db is None:
            return
        if hasattr(db, "upsert_auto_role_record"):
            await db.upsert_auto_role_record(
                guild_id=guild_id,
                role_name=spec.name,
                role_id=role_id,
                role_color=spec.hex_color,
                permission_profile=spec.permission_profile,
                creation_status=status,
                setup_timestamp=timestamp,
                setup_version=SETUP_VERSION,
            )

    @classmethod
    async def _record_audit_db(
        cls,
        db: Any,
        guild_id: int,
        action: str,
        role_name: str,
        role_id: Optional[int],
        actor_id: Optional[int],
        details: str,
    ) -> None:
        if db is None or not hasattr(db, "log_role_audit"):
            return
        try:
            await db.log_role_audit(
                guild_id=guild_id,
                action=action,
                role_key=role_name,
                discord_role_id=role_id,
                actor_id=actor_id,
                reason=details,
                source="krovex_role_setup",
            )
        except Exception as exc:
            logger.debug(f"[RoleSetup] Audit log skipped for guild {guild_id}: {exc}")

    @classmethod
    async def apply_setup(
        cls,
        guild: discord.Guild,
        db: Any = None,
        *,
        sync_hierarchy: bool = False,
        confirm_overwrite: bool = False,
        rollback_on_failure: bool = True,
        actor_id: Optional[int] = None,
    ) -> RoleSetupResult:
        """
        Create missing KROVEX roles (lowest to highest) and optionally sync hierarchy/updates.
        Never deletes existing pre-existing roles, never grants Administrator, never assigns staff roles.
        """
        result = RoleSetupResult(guild_id=guild.id, success=False)
        has_perm, perm_err, bot_top_pos = cls.check_bot_permissions(guild)
        if not has_perm:
            result.error = perm_err
            return result

        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()
        newly_created_roles: List[Tuple[RoleSpec, discord.Role]] = []
        managed_roles_by_name: Dict[str, discord.Role] = {}

        try:
            # Create from lowest to highest
            for spec in reversed(KROVEX_ROLE_SPECS):
                existing = cls.find_exact_role(guild, spec.name)
                if existing is not None:
                    managed_roles_by_name[spec.name] = existing
                    diffs = cls._diff_role(existing, spec)
                    if not diffs:
                        result.preserved.append(spec.name)
                        await cls._record_role_db(db, guild.id, spec, existing.id, "existing", now_ts)
                        continue

                    existing_pos = getattr(existing, "position", 0)
                    if bot_top_pos and existing_pos >= bot_top_pos:
                        msg = f"Cannot modify '{spec.name}' (pos {existing_pos} >= bot top role pos {bot_top_pos})."
                        result.hierarchy_warnings.append(msg)
                        result.preserved.append(spec.name)
                        await cls._record_role_db(db, guild.id, spec, existing.id, "hierarchy_blocked", now_ts)
                        continue

                    if not confirm_overwrite:
                        result.needs_confirmation.append(spec.name)
                        result.preserved.append(spec.name)
                        await cls._record_role_db(db, guild.id, spec, existing.id, "preserved", now_ts)
                        continue

                    # Confirmed overwrite of matching KROVEX role
                    try:
                        await cls._discord_call_with_ratelimit(
                            lambda r=existing, s=spec: r.edit(
                                colour=s.color,
                                permissions=build_permissions_for_profile(s.permission_profile),
                                hoist=s.hoist,
                                mentionable=s.mentionable,
                                reason="KROVEX Role Setup Sync (confirmed)",
                            )
                        )
                        result.updated.append(spec.name)
                        await cls._record_role_db(db, guild.id, spec, existing.id, "updated", now_ts)
                        await cls._record_audit_db(db, guild.id, "update", spec.name, existing.id, actor_id, f"Updated: {', '.join(diffs)}")
                        logger.info(f"[RoleSetup] Updated role '{spec.name}' in guild {guild.id}")
                    except Exception as exc:
                        result.failed[spec.name] = str(exc)
                        await cls._record_role_db(db, guild.id, spec, existing.id, "failed", now_ts)
                        logger.warning(f"[RoleSetup] Failed updating '{spec.name}' in guild {guild.id}: {exc}")
                    continue

                # Create missing role
                try:
                    perms = build_permissions_for_profile(spec.permission_profile)
                    created_role = await cls._discord_call_with_ratelimit(
                        lambda s=spec, p=perms: guild.create_role(
                            name=s.name,
                            colour=s.color,
                            permissions=p,
                            hoist=s.hoist,
                            mentionable=s.mentionable,
                            reason="KROVEX Automatic Server Role Setup",
                        )
                    )
                    newly_created_roles.append((spec, created_role))
                    managed_roles_by_name[spec.name] = created_role
                    result.created.append(spec.name)
                    await cls._record_role_db(db, guild.id, spec, created_role.id, "created", now_ts)
                    await cls._record_audit_db(db, guild.id, "create", spec.name, created_role.id, actor_id, f"Profile={spec.permission_profile}, Color={spec.hex_color}")
                    logger.info(f"[RoleSetup] Created role '{spec.name}' ({created_role.id}) in guild {guild.id}")
                    await asyncio.sleep(0.05)
                except Exception as exc:
                    result.failed[spec.name] = str(exc)
                    await cls._record_role_db(db, guild.id, spec, None, "failed", now_ts)
                    logger.error(f"[RoleSetup] Failed creating role '{spec.name}' in guild {guild.id}: {exc}")
                    if rollback_on_failure:
                        raise RuntimeError(f"Role creation failed for '{spec.name}': {exc}") from exc

            # Hierarchy sync (only move roles strictly below bot's highest role)
            if sync_hierarchy and managed_roles_by_name:
                await cls._sync_hierarchy_positions(guild, managed_roles_by_name, bot_top_pos, result)

            result.success = len(result.failed) == 0
            if db is not None and hasattr(db, "upsert_auto_role_guild_settings"):
                await db.upsert_auto_role_guild_settings(
                    guild.id,
                    last_setup_status="completed" if result.success else "partial_failure",
                    last_setup_timestamp=now_ts,
                    setup_version=SETUP_VERSION,
                )
            return result

        except Exception as exc:
            result.error = str(exc)
            result.success = False
            if rollback_on_failure and newly_created_roles:
                for spec, role in reversed(newly_created_roles):
                    try:
                        await cls._discord_call_with_ratelimit(
                            lambda r=role: r.delete(reason="KROVEX Role Setup rollback after failure")
                        )
                        result.rolled_back.append(spec.name)
                        if spec.name in result.created:
                            result.created.remove(spec.name)
                        await cls._record_role_db(db, guild.id, spec, None, "rolled_back", now_ts)
                        await cls._record_audit_db(db, guild.id, "rollback_delete", spec.name, role.id, actor_id, str(exc))
                    except Exception as rb_err:
                        result.failed[f"rollback:{spec.name}"] = str(rb_err)
            if db is not None and hasattr(db, "upsert_auto_role_guild_settings"):
                await db.upsert_auto_role_guild_settings(
                    guild.id,
                    last_setup_status="rolled_back" if result.rolled_back else "failed",
                    last_setup_timestamp=now_ts,
                    setup_version=SETUP_VERSION,
                )
            return result

    @classmethod
    async def _sync_hierarchy_positions(
        cls,
        guild: discord.Guild,
        managed_roles_by_name: Dict[str, discord.Role],
        bot_top_pos: int,
        result: RoleSetupResult,
    ) -> None:
        """
        Arrange KROVEX-managed roles in descending hierarchy strictly below bot_top_pos
        and above @everyone (position 0). Never moves roles at or above bot_top_pos.
        """
        if bot_top_pos <= 1:
            result.hierarchy_warnings.append(
                f"Bot top role position ({bot_top_pos}) is too low to reorder roles above @everyone."
            )
            return

        movable: List[Tuple[RoleSpec, discord.Role]] = []
        for spec in KROVEX_ROLE_SPECS:
            role = managed_roles_by_name.get(spec.name)
            if not role:
                continue
            r_pos = getattr(role, "position", 0)
            if r_pos >= bot_top_pos:
                result.hierarchy_warnings.append(
                    f"Skipped moving '{spec.name}' (pos {r_pos}) because it is >= bot top role (pos {bot_top_pos})."
                )
                continue
            movable.append((spec, role))

        if not movable:
            return

        # Highest available slot below bot_top_pos is bot_top_pos - 1; assign descending down to >= 1
        max_slot = bot_top_pos - 1
        positions: Dict[discord.Role, int] = {}
        for idx, (_, role) in enumerate(movable):
            target_pos = max(1, max_slot - idx)
            if getattr(role, "position", None) != target_pos:
                positions[role] = target_pos

        if not positions:
            return

        try:
            if hasattr(guild, "edit_role_positions"):
                await cls._discord_call_with_ratelimit(lambda: guild.edit_role_positions(positions=positions))
                logger.info(f"[RoleSetup] Synchronized {len(positions)} role positions in guild {guild.id}")
        except Exception as exc:
            msg = f"Hierarchy reorder failed: {exc}"
            result.hierarchy_warnings.append(msg)
            logger.warning(f"[RoleSetup] {msg} (guild {guild.id})")

    @classmethod
    async def handle_guild_join(cls, guild: discord.Guild, db: Any = None) -> Dict[str, Any]:
        """
        Automatic setup workflow triggered on_guild_join:
        1. Detect guild_join
        2. Check AUTO_ROLE_SETUP env flag + explicit server-owner opt-in
        3. Check bot permissions
        4. Inspect existing roles & generate preview
        5. Create only missing roles if enabled & opted-in
        6. Record setup status in DB
        7. Send setup summary to server owner or admin/system channel
        """
        flag_enabled = is_auto_role_setup_enabled()
        guild_settings = await db.get_auto_role_guild_settings(guild.id) if (db and hasattr(db, "get_auto_role_guild_settings")) else {"auto_setup_opt_in": False}
        owner_opt_in = bool(guild_settings.get("auto_setup_opt_in", False))
        has_perm, perm_err, _ = cls.check_bot_permissions(guild)
        preview = cls.generate_preview(guild)
        missing_count = sum(1 for item in preview if item.action == "create")
        existing_count = len(preview) - missing_count

        summary: Dict[str, Any] = {
            "guild_id": guild.id,
            "flag_enabled": flag_enabled,
            "owner_opt_in": owner_opt_in,
            "has_manage_roles": has_perm,
            "perm_error": perm_err,
            "missing_count": missing_count,
            "existing_count": existing_count,
            "executed": False,
            "result": None,
        }

        if not flag_enabled or not owner_opt_in:
            status_note = "awaiting_opt_in" if flag_enabled else "disabled_by_flag"
            if db and hasattr(db, "upsert_auto_role_guild_settings"):
                await db.upsert_auto_role_guild_settings(
                    guild.id,
                    last_setup_status=status_note,
                    last_setup_timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    setup_version=SETUP_VERSION,
                )
            await cls._send_guild_join_summary(guild, summary, guild_settings)
            return summary

        if not has_perm:
            if db and hasattr(db, "upsert_auto_role_guild_settings"):
                await db.upsert_auto_role_guild_settings(
                    guild.id,
                    last_setup_status="missing_permissions",
                    last_setup_timestamp=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    setup_version=SETUP_VERSION,
                )
            await cls._send_guild_join_summary(guild, summary, guild_settings)
            return summary

        result = await cls.apply_setup(
            guild,
            db=db,
            sync_hierarchy=True,
            confirm_overwrite=False,
            rollback_on_failure=True,
        )
        summary["executed"] = True
        summary["result"] = result
        await cls._send_guild_join_summary(guild, summary, guild_settings)
        return summary

    @classmethod
    async def _send_guild_join_summary(
        cls,
        guild: discord.Guild,
        summary: Dict[str, Any],
        guild_settings: Dict[str, Any],
    ) -> None:
        embed = discord.Embed(
            title="🛡️ KROVEX Role Setup Summary",
            color=discord.Color.from_rgb(88, 101, 242),
        )
        embed.add_field(name="Server", value=f"{guild.name} (`{guild.id}`)", inline=False)
        embed.add_field(
            name="Preview",
            value=f"Missing: **{summary['missing_count']}** | Existing: **{summary['existing_count']}**",
            inline=True,
        )

        if summary["executed"] and summary["result"] is not None:
            res: RoleSetupResult = summary["result"]
            embed.add_field(
                name="Execution",
                value=f"Created: **{len(res.created)}** | Preserved: **{len(res.preserved)}** | Failed: **{len(res.failed)}**",
                inline=True,
            )
        else:
            reason = "AUTO_ROLE_SETUP is disabled (`false`)" if not summary["flag_enabled"] else "Awaiting server-owner opt-in (`/setup roles opt_in`)"
            if not summary["has_manage_roles"] and summary["perm_error"]:
                reason = summary["perm_error"]
            embed.add_field(name="Status", value=f"{reason}\nRun `/setup roles preview` or `/setup roles create` anytime.", inline=False)

        admin_ch_id = guild_settings.get("admin_channel_id")
        target = guild.get_channel(admin_ch_id) if admin_ch_id and hasattr(guild, "get_channel") else None
        if target is None:
            target = getattr(guild, "owner", None)
        if target is None:
            target = getattr(guild, "system_channel", None)

        if target and hasattr(target, "send"):
            try:
                await target.send(embed=embed)
            except Exception as exc:
                logger.debug(f"[RoleSetup] Could not deliver guild_join summary for {guild.id}: {exc}")
