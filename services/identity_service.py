"""
Rem — Per-Server Dynamic Identity Manager Service.
Shared backend used by both Discord slash commands (/identity) and the Web Dashboard.
Uses Discord's guild-specific member profile API (guild.me.edit) and never modifies
Rem's global bot identity (bot.user.edit).
"""

from __future__ import annotations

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
            base["updated_by"] = stored.get("updated_by")
            base["updated_at"] = stored.get("updated_at")
            base["is_customized"] = bool(stored.get("avatar_url") or stored.get("banner_url") or stored.get("bio"))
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

        if avatar_bytes is None and banner_bytes is None and bio is None:
            return IdentityOperationResult(guild_id=guild_id, success=False, error="Provide at least one field (avatar, banner, or bio) to update.")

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
            await me.edit(avatar=None, banner=None, bio=None, reason=f"Server identity reset by user {actor_id}")
        except discord.HTTPException as exc:
            # If Discord rejects banner=None/bio=None on guilds where banner/bio isn't supported, reset avatar alone
            if getattr(exc, "status", None) == 429:
                return IdentityOperationResult(guild_id=guild_id, success=False, error=f"Discord rate-limited profile reset (429): {exc}")
            try:
                await me.edit(avatar=None, reason=f"Server identity avatar reset by user {actor_id}")
                warnings.append(f"Avatar reset succeeded; banner/bio reset returned: {exc}")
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
