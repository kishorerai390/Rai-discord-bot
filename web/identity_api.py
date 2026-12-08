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
        nick: Optional[str] = None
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
                elif name in ("guild_id", "bio", "nick"):
                    fields[name] = await part.text()

            guild_id = self._parse_guild_id(fields.get("guild_id") or raw_guild_id)
            session = await self.auth.require_guild_admin(request, guild_id)
            avatar_bytes = fields.get("avatar")
            banner_bytes = fields.get("banner")
            if "bio" in fields and fields["bio"] is not None:
                bio = fields["bio"]
            if "nick" in fields and fields["nick"] is not None:
                nick = fields["nick"]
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
            if "nick" in body and body["nick"] is not None:
                nick = str(body["nick"])

        actor_id = int(session.get("discord_user_id", 0) or 0)
        res = await self._service().update_identity(
            self.bot,
            guild_id,
            actor_id=actor_id,
            avatar_bytes=avatar_bytes,
            banner_bytes=banner_bytes,
            bio=bio,
            nick=nick,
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

    async def sync_from_server(self, request: web.Request) -> web.Response:
        """Auto-sync bot avatar, banner, and nickname from the Discord server's branding."""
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

        res = await self._service().sync_from_guild(self.bot, guild_id, actor_id=actor_id)
        if not res.success:
            return web.json_response(
                {"success": False, "error": {"code": "IDENTITY_SYNC_FAILED", "message": res.error}},
                status=400,
            )
        return web.json_response({"success": True, "data": res.identity, "warnings": res.warnings})

    async def render_identity_page(self, request: web.Request) -> web.Response:
        """Serve the responsive Server Identity Manager dashboard page."""
        html = """<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Rem — Server Identity Manager</title>
  <style>
    :root { color-scheme: dark; }
    body { margin: 0; font-family: 'Plus Jakarta Sans', system-ui, sans-serif; background: #090810; color: #f4f4f5; min-height: 100vh; padding: 24px 16px; }
    .wrap { max-width: 920px; margin: 0 auto; }
    .topbar { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 20px; }
    .brand { font-size: 20px; font-weight: 800; background: linear-gradient(90deg, #c084fc, #ec4899); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
    .card { background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.09); border-radius: 16px; padding: 20px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 20px; }
    .btn { border: none; border-radius: 10px; padding: 10px 16px; font-weight: 600; cursor: pointer; font-size: 13px; text-decoration: none; display: inline-flex; align-items: center; gap: 6px; }
    .btn-primary { background: linear-gradient(135deg, #9333ea, #ec4899); color: #fff; }
    .btn-secondary { background: rgba(255,255,255,0.08); color: #e4e4e7; border: 1px solid rgba(255,255,255,0.12); }
    .btn-danger { background: rgba(239,68,68,0.12); color: #fca5a5; border: 1px solid rgba(239,68,68,0.35); }
    select, textarea { width: 100%; box-sizing: border-box; background: #131122; color: #fff; border: 1px solid rgba(255,255,255,0.14); border-radius: 10px; padding: 10px 12px; font-size: 13px; }
    .preview-banner { height: 110px; border-radius: 12px 12px 0 0; background: linear-gradient(135deg, #6b21a8, #ec4899); background-size: cover; background-position: center; }
    .preview-avatar { width: 68px; height: 68px; border-radius: 50%; object-fit: cover; border: 4px solid #110f1d; margin-top: -34px; background: #1e1b2e; }
    .status { margin-top: 12px; font-size: 13px; min-height: 20px; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="topbar">
      <div>
        <div class="brand">Rem — Server Identity Manager</div>
        <div style="font-size:12px;color:#a1a1aa">Customize Rem per server without affecting other servers or global Rem</div>
      </div>
      <div style="display:flex;gap:8px;">
        <a href="/" class="btn btn-secondary">Back to Dashboard</a>
        <a id="loginBtn" href="/api/auth/start" class="btn btn-primary" style="display:none;">Login with Discord</a>
      </div>
    </div>

    <div id="authGate" class="card" style="display:none;text-align:center;padding:32px;">
      <p style="margin:0 0 14px;color:#e9d5ff;">Sign in with Discord to manage server-specific avatar, banner, and bio.</p>
      <a href="/api/auth/start" class="btn btn-primary">Login with Discord</a>
    </div>

    <div id="editor" class="card" style="display:none;">
      <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:18px;">
        <select id="guildSelect" style="flex:1;min-width:220px;"></select>
        <button id="syncBtn" class="btn btn-secondary" type="button">Sync</button>
      </div>
      <div class="grid">
        <div style="background:#110f1d;border-radius:14px;border:1px solid rgba(255,255,255,0.08);overflow:hidden;">
          <div id="previewBanner" class="preview-banner"></div>
          <div style="padding:0 18px 18px;">
            <img id="previewAvatar" class="preview-avatar" src="/public/rem_avatar_static.png" alt="Rem Avatar" />
            <div style="margin-top:8px;display:flex;align-items:center;gap:8px;">
              <strong id="previewName">Rem</strong>
              <span id="customBadge" style="font-size:10px;padding:2px 8px;border-radius:999px;background:rgba(168,85,247,0.22);color:#e9d5ff;">Default</span>
            </div>
            <p id="previewBio" style="margin:8px 0 0;font-size:13px;color:#d4d4d8;">Using default global Rem bio.</p>
            <div id="updatedAt" style="margin-top:10px;font-size:11px;color:#a1a1aa;"></div>
          </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:12px;">
          <div>
            <label style="display:block;font-size:12px;color:#c4b5fd;margin-bottom:6px;">Server Nickname (max 32 chars)</label>
            <input id="nickInput" type="text" maxlength="32" placeholder="Rem" style="width:100%;box-sizing:border-box;background:#131122;color:#fff;border:1px solid rgba(255,255,255,0.14);border-radius:10px;padding:10px 12px;font-size:13px;" />
          </div>
          <div>
            <label style="display:block;font-size:12px;color:#c4b5fd;margin-bottom:6px;">Server Avatar (PNG, JPG, GIF, WEBP, max 8 MB)</label>
            <input id="avatarInput" type="file" accept="image/png,image/jpeg,image/gif,image/webp" />
          </div>
          <div>
            <label style="display:block;font-size:12px;color:#c4b5fd;margin-bottom:6px;">Server Banner (where supported, max 8 MB)</label>
            <input id="bannerInput" type="file" accept="image/png,image/jpeg,image/gif,image/webp" />
          </div>
          <div>
            <label style="display:block;font-size:12px;color:#c4b5fd;margin-bottom:6px;">Server Bio (max 190 chars)</label>
            <textarea id="bioInput" rows="3" maxlength="190" placeholder="Customize Rem's bio for this server..."></textarea>
          </div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;">
            <button id="saveBtn" class="btn btn-primary" type="button">Save Identity</button>
            <button id="syncServerBtn" class="btn btn-secondary" type="button">Sync from Server</button>
            <button id="resetBtn" class="btn btn-danger" type="button">Reset to Default</button>
          </div>
          <div id="statusMsg" class="status"></div>
        </div>
      </div>
    </div>
  </div>
  <script>
    const token = localStorage.getItem('rai_session_token') || sessionStorage.getItem('rai_session_token') || '';
    const authHeaders = token ? { 'Authorization': 'Bearer ' + token, 'X-Session-Token': token } : {};
    let pendingAvatar = null, pendingBanner = null;
    const $ = (id) => document.getElementById(id);

    async function apiCall(url, opts = {}) {
      const res = await fetch(url, { credentials: 'include', ...opts, headers: { ...authHeaders, ...(opts.headers || {}) } });
      return { ok: res.ok, status: res.status, json: await res.json().catch(() => ({})) };
    }

    function readImg(file, cb) {
      if (!file) return;
      const r = new FileReader();
      r.onload = () => cb(r.result);
      r.readAsDataURL(file);
    }

    function applyIdentity(d) {
      $('previewAvatar').src = pendingAvatar || d.avatar_url || '/public/rem_avatar_static.png';
      const b = pendingBanner || d.banner_url;
      $('previewBanner').style.backgroundImage = b ? `url(${b})` : '';
      $('previewName').textContent = d.nick || 'Rem';
      $('nickInput').value = d.nick || '';
      $('bioInput').value = d.bio || '';
      $('previewBio').textContent = d.bio || 'Using default global Rem bio.';
      $('customBadge').textContent = d.is_customized ? 'Customized' : 'Default';
      $('updatedAt').textContent = d.updated_at ? ('Last updated: ' + new Date(d.updated_at).toLocaleString()) : '';
    }

    async function loadIdentity(gid) {
      if (!gid) return;
      const r = await apiCall('/api/identity?guild_id=' + encodeURIComponent(gid));
      if (r.ok && r.json.data) applyIdentity(r.json.data);
    }

    async function init() {
      const r = await apiCall('/api/identity/guilds');
      if (r.status === 401) { $('authGate').style.display = 'block'; $('loginBtn').style.display = 'inline-flex'; return; }
      $('editor').style.display = 'block';
      const list = r.json?.data?.guilds || [];
      const sel = $('guildSelect');
      sel.innerHTML = list.length ? list.map(g => `<option value="${g.id}">${g.name}</option>`).join('') : '<option value="">No authorized servers</option>';
      if (list.length) loadIdentity(list[0].id);
    }

    $('guildSelect').onchange = () => { pendingAvatar = null; pendingBanner = null; loadIdentity($('guildSelect').value); };
    $('syncBtn').onclick = () => loadIdentity($('guildSelect').value);
    $('avatarInput').onchange = (e) => readImg(e.target.files[0], (v) => { pendingAvatar = v; $('previewAvatar').src = v; });
    $('bannerInput').onchange = (e) => readImg(e.target.files[0], (v) => { pendingBanner = v; $('previewBanner').style.backgroundImage = `url(${v})`; });
    $('saveBtn').onclick = async () => {
      const gid = $('guildSelect').value;
      if (!gid) return;
      $('statusMsg').textContent = 'Saving...';
      const payload = { guild_id: gid, bio: $('bioInput').value, nick: $('nickInput').value };
      if (pendingAvatar) payload.avatar_data = pendingAvatar;
      if (pendingBanner) payload.banner_data = pendingBanner;
      const r = await apiCall('/api/identity', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      if (r.ok && r.json.data) { pendingAvatar = null; pendingBanner = null; applyIdentity(r.json.data); $('statusMsg').textContent = 'Saved and synced with Discord!'; }
      else { $('statusMsg').textContent = r.json?.error?.message || 'Update failed'; }
    };
    $('syncServerBtn').onclick = async () => {
      const gid = $('guildSelect').value;
      if (!gid) return;
      $('statusMsg').textContent = 'Syncing from server icon, banner & name...';
      const r = await apiCall('/api/identity/sync-server', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ guild_id: gid }) });
      if (r.ok && r.json.data) { pendingAvatar = null; pendingBanner = null; applyIdentity(r.json.data); $('statusMsg').textContent = 'Synced from server branding!'; }
      else { $('statusMsg').textContent = r.json?.error?.message || 'Sync failed'; }
    };
    $('resetBtn').onclick = async () => {
      const gid = $('guildSelect').value;
      if (!gid) return;
      $('statusMsg').textContent = 'Resetting...';
      const r = await apiCall('/api/identity/reset', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ guild_id: gid }) });
      if (r.ok && r.json.data) { pendingAvatar = null; pendingBanner = null; applyIdentity(r.json.data); $('statusMsg').textContent = 'Reset to default Rem identity.'; }
      else { $('statusMsg').textContent = r.json?.error?.message || 'Reset failed'; }
    };
    init();
  </script>
</body>
</html>"""
        return web.Response(text=html, content_type="text/html")
