"""
Rem — Per-Server Dynamic Identity Manager Service.
Shared backend used by both Discord slash commands (/identity) and the Web Dashboard.
Uses Discord's guild-specific member profile API (guild.me.edit) and never modifies
Rem's global bot identity (bot.user.edit).
"""

from __future__ import annotations

import asyncio
import base64
import datetime
import logging
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import discord

logger = logging.getLogger("Rem.IdentityService")

MAX_IMAGE_BYTES = 8 * 1024 * 1024  # 8 MB Discord limit
MAX_BIO_LENGTH = 190
MAX_NICK_LENGTH = 32
ALLOWED_FORMATS = {
    "png": "image/png",
    "jpg": "image/jpeg",
    "gif": "image/gif",
    "webp": "image/webp",
}

DEFAULT_IDENTITY_ROOT = Path(__file__).resolve().parent.parent / "public" / "identities"


@dataclass
class IdentityOperationResult:
    guild_id: int
    success: bool
    identity: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    warnings: list[str] = field(default_factory=list)


def detect_image_format(data: bytes) -> Optional[str]:
    """Validate image magic bytes and return canonical extension ('png', 'jpg', 'gif', 'webp') or None."""
    if not data or len(data) < 12:
        return None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def validate_image_bytes(data: bytes, field_name: str = "image") -> Tuple[bytes, str]:
    """Validate uploaded image size and magic-byte format. Raises ValueError on invalid input."""
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise ValueError(f"Uploaded {field_name} is empty.")
    raw = bytes(data)
    if len(raw) > MAX_IMAGE_BYTES:
        raise ValueError(f"{field_name.capitalize()} exceeds maximum size of 8 MB.")
    ext = detect_image_format(raw)
    if not ext or ext not in ALLOWED_FORMATS:
        raise ValueError(f"Unsupported {field_name} format. Allowed formats: PNG, JPG, GIF, WEBP.")
    return raw, ext


def decode_data_url_image(payload: str, field_name: str = "image") -> Tuple[bytes, str]:
    """Decode a base64 data URL (e.g. data:image/png;base64,...) and validate its bytes."""
    if not isinstance(payload, str) or not payload.strip():
        raise ValueError(f"Empty {field_name} payload.")
    raw_str = payload.strip()
    if "," in raw_str and raw_str.lower().startswith("data:"):
        header, b64_part = raw_str.split(",", 1)
        if ";base64" not in header.lower():
            raise ValueError(f"Invalid {field_name} encoding; expected base64 data URL.")
    else:
        b64_part = raw_str
    try:
        decoded = base64.b64decode(b64_part, validate=True)
    except Exception as exc:
        raise ValueError(f"Invalid base64 {field_name} data.") from exc
    return validate_image_bytes(decoded, field_name=field_name)


class IdentityService:
    """Shared backend service for per-server Rem bot identity management."""

    def __init__(self, db: Any = None, asset_root: Optional[Path] = None):
        self.db = db
        self.asset_root = Path(asset_root) if asset_root else DEFAULT_IDENTITY_ROOT

    def _guild_dir(self, guild_id: int) -> Path:
        return self.asset_root / str(int(guild_id))

    def _save_asset(self, guild_id: int, kind: str, data: bytes, ext: str) -> str:
        """Persist validated guild asset locally and return its served /public URL."""
        guild_dir = self._guild_dir(guild_id)
        guild_dir.mkdir(parents=True, exist_ok=True)
        # Remove older extensions for this kind (e.g. avatar.png when uploading avatar.webp)
        for old_file in guild_dir.glob(f"{kind}.*"):
            try:
                old_file.unlink()
            except OSError:
                pass
        filename = f"{kind}.{ext}"
        target = guild_dir / filename
        target.write_bytes(data)
        ts_ver = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
        return f"/public/identities/{int(guild_id)}/{filename}?v={ts_ver}"

    def _clear_guild_assets(self, guild_id: int) -> None:
        guild_dir = self._guild_dir(guild_id)
        if guild_dir.exists() and guild_dir.is_dir():
            shutil.rmtree(guild_dir, ignore_errors=True)

    @staticmethod
    def _default_identity_payload(bot: Any, guild: Optional[discord.Guild]) -> Dict[str, Any]:
        default_avatar = None
        if bot and getattr(bot, "user", None) and getattr(bot.user, "display_avatar", None):
            default_avatar = str(bot.user.display_avatar.url)
        guild_avatar = None
        if guild and getattr(guild, "me", None) and getattr(guild.me, "guild_avatar", None):
            guild_avatar = str(guild.me.guild_avatar.url)
        return {
            "guild_id": guild.id if guild else None,
            "avatar_url": guild_avatar or default_avatar,
            "default_avatar_url": default_avatar,
            "banner_url": None,
            "bio": None,
            "nick": getattr(getattr(guild, "me", None), "nick", None) if guild else None,
            "is_customized": False,
            "updated_by": None,
            "updated_at": None,
        }

    async def get_identity(self, bot: Any, guild_id: int) -> Dict[str, Any]:
        """Return stored per-server identity merged with live guild defaults."""
        guild = bot.get_guild(guild_id) if (bot and hasattr(bot, "get_guild")) else None
        base = self._default_identity_payload(bot, guild)
        base["guild_id"] = guild_id

        stored = await self.db.get_server_identity(guild_id) if (self.db and hasattr(self.db, "get_server_identity")) else None
        if stored:
            base["avatar_url"] = stored.get("avatar_url") or base["avatar_url"]
            base["banner_url"] = stored.get("banner_url")
            base["bio"] = stored.get("bio")
            base["nick"] = stored.get("nick") if stored.get("nick") is not None else base["nick"]
            base["updated_by"] = stored.get("updated_by")
            base["updated_at"] = stored.get("updated_at")
            base["is_customized"] = bool(
                stored.get("avatar_url") or stored.get("banner_url") or stored.get("bio") or stored.get("nick")
            )
        return base

    async def update_identity(
        self,
        bot: Any,
        guild_id: int,
        *,
        actor_id: int,
        avatar_bytes: Optional[bytes] = None,
        banner_bytes: Optional[bytes] = None,
        bio: Optional[str] = None,
        nick: Optional[str] = None,
    ) -> IdentityOperationResult:
        """
        Validate inputs, apply guild-specific profile via guild.me.edit(),
        and persist to server_identities ONLY if Discord accepts the update.
        """
        guild = bot.get_guild(guild_id) if (bot and hasattr(bot, "get_guild")) else None
        if not guild:
            return IdentityOperationResult(guild_id=guild_id, success=False, error="Bot is not connected to this server.")

        me = getattr(guild, "me", None)
        if not me:
            return IdentityOperationResult(guild_id=guild_id, success=False, error="Bot member profile is unavailable in this server.")

        if avatar_bytes is None and banner_bytes is None and bio is None and nick is None:
            return IdentityOperationResult(guild_id=guild_id, success=False, error="Provide at least one field (avatar, banner, bio, or name) to update.")

        edit_kwargs: Dict[str, Any] = {}
        avatar_info: Optional[Tuple[bytes, str]] = None
        banner_info: Optional[Tuple[bytes, str]] = None

        try:
            if avatar_bytes is not None:
                avatar_info = validate_image_bytes(avatar_bytes, field_name="avatar")
                edit_kwargs["avatar"] = avatar_info[0]
            if banner_bytes is not None:
                banner_info = validate_image_bytes(banner_bytes, field_name="banner")
                edit_kwargs["banner"] = banner_info[0]
            if bio is not None:
                clean_bio = str(bio).strip()
                if len(clean_bio) > MAX_BIO_LENGTH:
                    raise ValueError(f"Bio must be {MAX_BIO_LENGTH} characters or fewer.")
                edit_kwargs["bio"] = clean_bio
            if nick is not None:
                clean_nick = str(nick).strip()
                if len(clean_nick) > MAX_NICK_LENGTH:
                    raise ValueError(f"Nickname must be {MAX_NICK_LENGTH} characters or fewer.")
                edit_kwargs["nick"] = clean_nick or None
        except ValueError as exc:
            return IdentityOperationResult(guild_id=guild_id, success=False, error=str(exc))

        # Apply to Discord guild-specific bot profile ONLY (never bot.user.edit)
        try:
            await me.edit(reason=f"Server identity updated by user {actor_id}", **edit_kwargs)
        except discord.Forbidden as exc:
            return IdentityOperationResult(
                guild_id=guild_id,
                success=False,
                error=f"Discord rejected the update (missing permissions): {exc}",
            )
        except discord.HTTPException as exc:
            status = getattr(exc, "status", None)
            if status == 429:
                retry_after = getattr(exc, "retry_after", None)
                msg = f"Discord rate-limited profile updates (429). Please retry in {retry_after or 'a few'}s."
            else:
                msg = f"Discord rejected the guild profile update (HTTP {status}): {exc}"
            return IdentityOperationResult(guild_id=guild_id, success=False, error=msg)
        except Exception as exc:
            return IdentityOperationResult(guild_id=guild_id, success=False, error=f"Failed to update Discord guild profile: {exc}")

        # Persist assets & DB only after Discord accepted the update
        avatar_url = self._save_asset(guild_id, "avatar", avatar_info[0], avatar_info[1]) if avatar_info else None
        banner_url = self._save_asset(guild_id, "banner", banner_info[0], banner_info[1]) if banner_info else None
        now_ts = datetime.datetime.now(datetime.timezone.utc).isoformat()

        if self.db and hasattr(self.db, "upsert_server_identity"):
            await self.db.upsert_server_identity(
                guild_id,
                avatar_url=avatar_url,
                banner_url=banner_url,
                bio=edit_kwargs.get("bio"),
                nick=edit_kwargs.get("nick"),
                updated_by=actor_id,
                updated_at=now_ts,
                preserve_unspecified=True,
            )

        logger.info(f"[Identity] Updated guild {guild_id} bot profile (fields={list(edit_kwargs.keys())}, actor={actor_id})")
        identity = await self.get_identity(bot, guild_id)
        return IdentityOperationResult(guild_id=guild_id, success=True, identity=identity)

    async def reset_identity(self, bot: Any, guild_id: int, *, actor_id: int) -> IdentityOperationResult:
        """Restore default Rem identity for a single guild without affecting global or other guilds."""
        guild = bot.get_guild(guild_id) if (bot and hasattr(bot, "get_guild")) else None
        if not guild or not getattr(guild, "me", None):
            return IdentityOperationResult(guild_id=guild_id, success=False, error="Bot is not connected to this server.")

        me = guild.me
        warnings: list[str] = []
        try:
            await me.edit(avatar=None, banner=None, bio=None, nick=None, reason=f"Server identity reset by user {actor_id}")
        except discord.HTTPException as exc:
            # If Discord rejects banner=None/bio=None on guilds where banner/bio isn't supported, reset avatar + nick alone
            if getattr(exc, "status", None) == 429:
                return IdentityOperationResult(guild_id=guild_id, success=False, error=f"Discord rate-limited profile reset (429): {exc}")
            try:
                await me.edit(avatar=None, nick=None, reason=f"Server identity avatar/name reset by user {actor_id}")
                warnings.append(f"Avatar & name reset succeeded; banner/bio reset returned: {exc}")
            except Exception as inner_exc:
                return IdentityOperationResult(guild_id=guild_id, success=False, error=f"Discord rejected identity reset: {inner_exc}")
        except Exception as exc:
            return IdentityOperationResult(guild_id=guild_id, success=False, error=f"Failed to reset Discord guild profile: {exc}")

        self._clear_guild_assets(guild_id)
        if self.db and hasattr(self.db, "delete_server_identity"):
            await self.db.delete_server_identity(guild_id)

        logger.info(f"[Identity] Reset guild {guild_id} bot profile to default (actor={actor_id})")
        identity = await self.get_identity(bot, guild_id)
        return IdentityOperationResult(guild_id=guild_id, success=True, identity=identity, warnings=warnings)

    def _read_local_asset(self, guild_id: int, url: Optional[str]) -> Optional[bytes]:
        if not url or not isinstance(url, str):
            return None
        clean = url.split("?", 1)[0]
        filename = clean.rsplit("/", 1)[-1]
        if not filename or ".." in filename or "/" in filename or "\\" in filename:
            return None
        path = self._guild_dir(guild_id) / filename
        if path.exists() and path.is_file():
            return path.read_bytes()
        return None

    async def sync_guild_identity(self, bot: Any, guild_id: int) -> bool:
        """
        Auto-sync a single guild's stored identity (nick, avatar, banner, bio) to Discord
        only when Discord's live guild.me differs from DB, avoiding redundant API calls.
        """
        if not self.db or not hasattr(self.db, "get_server_identity"):
            return False
        stored = await self.db.get_server_identity(guild_id)
        if not stored:
            return False

        guild = bot.get_guild(guild_id) if (bot and hasattr(bot, "get_guild")) else None
        me = getattr(guild, "me", None) if guild else None
        if not me:
            return False

        edit_kwargs: Dict[str, Any] = {}
        saved_nick = stored.get("nick")
        if saved_nick is not None and getattr(me, "nick", None) != saved_nick:
            edit_kwargs["nick"] = saved_nick

        if stored.get("avatar_url") and getattr(me, "guild_avatar", None) is None:
            av_bytes = self._read_local_asset(guild_id, stored.get("avatar_url"))
            if av_bytes:
                edit_kwargs["avatar"] = av_bytes

        if stored.get("banner_url"):
            bn_bytes = self._read_local_asset(guild_id, stored.get("banner_url"))
            if bn_bytes and getattr(me, "guild_banner", None) is None:
                edit_kwargs["banner"] = bn_bytes

        if not edit_kwargs:
            return False

        try:
            await me.edit(reason="Rem auto-sync stored server identity", **edit_kwargs)
            logger.info(f"[Identity] Auto-synced server identity for guild {guild_id} (fields={list(edit_kwargs.keys())})")
            return True
        except discord.HTTPException as exc:
            if getattr(exc, "status", None) == 429:
                raise
            logger.debug(f"[Identity] Auto-sync notice for guild {guild_id}: {exc}")
            return False

    async def sync_all_identities(self, bot: Any) -> int:
        """Auto-sync stored per-server identities across connected guilds on startup, halting on 429."""
        synced = 0
        for guild in list(getattr(bot, "guilds", []) or []):
            try:
                if await self.sync_guild_identity(bot, guild.id):
                    synced += 1
                    await asyncio.sleep(0.5)
            except discord.HTTPException as exc:
                if getattr(exc, "status", None) == 429:
                    logger.warning("[Identity] Stopping startup identity auto-sync due to Discord 429 rate limit.")
                    break
            except Exception as exc:
                logger.debug(f"[Identity] Startup sync error for guild {guild.id}: {exc}")
        return synced

    async def sync_from_guild(self, bot: Any, guild_id: int, *, actor_id: int) -> IdentityOperationResult:
        """Sync Rem's per-server avatar, banner, and nickname directly from the Discord server's own branding."""
        guild = bot.get_guild(guild_id) if (bot and hasattr(bot, "get_guild")) else None
        if not guild:
            return IdentityOperationResult(guild_id=guild_id, success=False, error="Bot is not connected to this server.")

        avatar_bytes: Optional[bytes] = None
        banner_bytes: Optional[bytes] = None
        warnings: list[str] = []

        if getattr(guild, "icon", None):
            try:
                avatar_bytes = await guild.icon.read()
            except Exception as exc:
                warnings.append(f"Could not read server icon: {exc}")

        if getattr(guild, "banner", None):
            try:
                banner_bytes = await guild.banner.read()
            except Exception as exc:
                warnings.append(f"Could not read server banner: {exc}")

        target_nick = (getattr(guild, "name", "") or "").strip()[:MAX_NICK_LENGTH] or None
        res = await self.update_identity(
            bot,
            guild_id,
            actor_id=actor_id,
            avatar_bytes=avatar_bytes,
            banner_bytes=banner_bytes,
            nick=target_nick,
        )
        # If banner was rejected by Discord (unsupported on non-boosted/bot tier), retry with avatar + nick
        if not res.success and banner_bytes is not None and avatar_bytes is not None:
            warnings.append(f"Server banner skipped ({res.error})")
            res = await self.update_identity(
                bot,
                guild_id,
                actor_id=actor_id,
                avatar_bytes=avatar_bytes,
                nick=target_nick,
            )
        res.warnings.extend(warnings)
        return res
