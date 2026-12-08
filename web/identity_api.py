"""
Rem — Web Dashboard Server Identity API Router.
Provides Discord OAuth-authenticated, guild-admin-verified endpoints backed by
the shared IdentityService and server_identities SQLite table.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from aiohttp import web

from services.identity_service import (
    IdentityService,
    MAX_IMAGE_BYTES,
    decode_data_url_image,
)
from web.auth import is_bot_owner

logger = logging.getLogger("web.identity_api")


class IdentityApiRouter:
    """REST API endpoints for per-server Rem identity customization."""

    def __init__(self, bot: Optional[Any], db: Any, auth: Any):
        self.bot = bot
        self.db = db
        self.auth = auth

    def _service(self) -> IdentityService:
        return IdentityService(db=self.db)

    @staticmethod
    def _parse_guild_id(raw_value: Any) -> int:
        try:
            gid = int(str(raw_value).strip())
            if gid <= 0:
                raise ValueError("Invalid guild_id")
            return gid
        except Exception as exc:
            raise web.HTTPBadRequest(
                text='{"success": false, "error": {"code": "INVALID_GUILD_ID", "message": "A valid positive guild_id is required"}}',
                content_type="application/json",
            ) from exc

    async def get_authorized_guilds(self, request: web.Request) -> web.Response:
        """List Discord servers where the bot is present and the caller is owner/admin."""
        session = await self.auth.require_auth(request)
        user_id = int(session.get("discord_user_id", 0) or 0)
        owner_bypass = is_bot_owner(user_id)

        oauth_guilds = {
            str(g.get("id")): g
            for g in (session.get("user_data", {}).get("guilds", []) or [])
            if g.get("id")
        }

        authorized: List[Dict[str, Any]] = []
        bot_guilds = list(getattr(self.bot, "guilds", []) or []) if self.bot else []
        for g in bot_guilds:
            gid_str = str(g.id)
            allowed = owner_bypass
            if not allowed and hasattr(g, "get_member"):
                member = g.get_member(user_id)
                if member:
                    perms = getattr(member, "guild_permissions", None)
                    allowed = bool(
                        member.id == getattr(g, "owner_id", None)
                        or (perms and (getattr(perms, "administrator", False) or getattr(perms, "manage_guild", False)))
                    )
            if not allowed and gid_str in oauth_guilds:
                og = oauth_guilds[gid_str]
                perms_int = int(og.get("permissions", 0) or 0)
                allowed = bool(og.get("owner")) or (perms_int & 0x8) != 0 or (perms_int & 0x20) != 0

            if allowed:
                icon_url = str(g.icon.url) if getattr(g, "icon", None) else None
                authorized.append(
                    {
                        "id": gid_str,
                        "name": g.name,
                        "icon_url": icon_url,
                        "member_count": getattr(g, "member_count", 0),
                    }
                )

        return web.json_response({"success": True, "data": {"guilds": authorized}})

    async def get_identity(self, request: web.Request) -> web.Response:
        """Fetch current per-server identity for an authorized guild."""
        guild_id = self._parse_guild_id(request.query.get("guild_id"))
        await self.auth.require_guild_admin(request, guild_id)
        identity = await self._service().get_identity(self.bot, guild_id)
        return web.json_response({"success": True, "data": identity})

    async def update_identity(self, request: web.Request) -> web.Response:
        """Update per-server avatar, banner, and/or bio after independent guild admin verification."""
        content_type = (request.content_type or "").lower()
        avatar_bytes: Optional[bytes] = None
        banner_bytes: Optional[bytes] = None
        bio: Optional[str] = None
        raw_guild_id: Any = request.query.get("guild_id")

        if "multipart/form-data" in content_type:
            # Read guild_id first from multipart or query, then verify authorization
            reader = await request.multipart()
            fields: Dict[str, Any] = {}
            while True:
                part = await reader.next()
                if part is None:
                    break
                name = part.name
                if name in ("avatar", "banner"):
                    data = bytearray()
                    while True:
                        chunk = await part.read_chunk(65536)
                        if not chunk:
                            break
                        data.extend(chunk)
                        if len(data) > MAX_IMAGE_BYTES + 1:
                            return web.json_response(
                                {"success": False, "error": {"code": "PAYLOAD_TOO_LARGE", "message": f"{name.capitalize()} exceeds maximum size of 8 MB."}},
                                status=413,
                            )
                    if data:
                        fields[name] = bytes(data)
                elif name in ("guild_id", "bio"):
                    fields[name] = await part.text()

            guild_id = self._parse_guild_id(fields.get("guild_id") or raw_guild_id)
            session = await self.auth.require_guild_admin(request, guild_id)
            avatar_bytes = fields.get("avatar")
            banner_bytes = fields.get("banner")
            if "bio" in fields and fields["bio"] is not None:
                bio = fields["bio"]
        else:
            try:
                body = await request.json()
            except Exception:
                return web.json_response(
                    {"success": False, "error": {"code": "INVALID_JSON", "message": "Invalid JSON body"}},
                    status=400,
                )
            guild_id = self._parse_guild_id(body.get("guild_id") or raw_guild_id)
            session = await self.auth.require_guild_admin(request, guild_id)

            try:
                if body.get("avatar_data"):
                    avatar_bytes, _ = decode_data_url_image(body["avatar_data"], field_name="avatar")
                if body.get("banner_data"):
                    banner_bytes, _ = decode_data_url_image(body["banner_data"], field_name="banner")
            except ValueError as exc:
                return web.json_response(
                    {"success": False, "error": {"code": "INVALID_IMAGE", "message": str(exc)}},
                    status=400,
                )
            if "bio" in body and body["bio"] is not None:
                bio = str(body["bio"])

        actor_id = int(session.get("discord_user_id", 0) or 0)
        res = await self._service().update_identity(
            self.bot,
            guild_id,
            actor_id=actor_id,
            avatar_bytes=avatar_bytes,
            banner_bytes=banner_bytes,
            bio=bio,
        )
        if not res.success:
            status_code = 429 if "429" in (res.error or "") else 400
            return web.json_response(
                {"success": False, "error": {"code": "IDENTITY_UPDATE_FAILED", "message": res.error}},
                status=status_code,
            )
        return web.json_response({"success": True, "data": res.identity})

    async def reset_identity(self, request: web.Request) -> web.Response:
        """Reset per-server identity to global default for an authorized guild."""
        raw_guild_id: Any = request.query.get("guild_id")
        if not raw_guild_id:
            try:
                body = await request.json()
                raw_guild_id = body.get("guild_id")
            except Exception:
                pass
        guild_id = self._parse_guild_id(raw_guild_id)
        session = await self.auth.require_guild_admin(request, guild_id)
        actor_id = int(session.get("discord_user_id", 0) or 0)

        res = await self._service().reset_identity(self.bot, guild_id, actor_id=actor_id)
        if not res.success:
            return web.json_response(
                {"success": False, "error": {"code": "IDENTITY_RESET_FAILED", "message": res.error}},
                status=400,
            )
        return web.json_response({"success": True, "data": res.identity, "warnings": res.warnings})
