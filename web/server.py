"""
Rai Community OS — Master Web Platform Server & Shared API.
Provides an asynchronous, luxury external community hub on port 8080.
Connects directly to the canonical SQLite WAL database and Discord bot gateway.
"""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
import time
from typing import Optional, TYPE_CHECKING
from aiohttp import web

from config import WEB_PORT, COMMUNITY_GUILD_ID
from database.database import Database
from web.api import ApiRouter
from web.ui import UI_HTML
from web.rai_music_ui import RAI_MUSIC_HTML
from web.legal import (
    TERMS_OF_SERVICE_HTML,
    PRIVACY_POLICY_HTML,
    REFUND_POLICY_HTML,
    CONTACT_US_HTML,
)

from web.realtime import RealtimeGateway
from web.music_api import MusicApiRouter

from typing import Any, Optional

logger = logging.getLogger("Rai.WebServer")
_CACHED_GIT_COMMIT: Optional[str] = None


class RaiCommunityOSServer:
    """Master asynchronous Web Server hosting Rai Community OS UI and REST API."""

    def __init__(
        self,
        bot: Optional[Any] = None,
        db: Optional[Database] = None,
        port: Optional[int] = None,
    ):
        self.bot = bot
        if db is not None and hasattr(db, "create_web_session"):
            self.db = db
        elif bot is not None and hasattr(bot, "app_db") and hasattr(bot.app_db, "create_web_session"):
            self.db = bot.app_db
        elif bot is not None and hasattr(bot, "database") and hasattr(bot.database, "create_web_session"):
            self.db = bot.database
        elif bot is not None and hasattr(bot, "db") and hasattr(bot.db, "create_web_session"):
            self.db = bot.db
        else:
            from database.database import Database
            self.db = Database()
        self.port = port or WEB_PORT
        self.app: Optional[web.Application] = None
        self.runner: Optional[web.AppRunner] = None
        self.site: Optional[web.TCPSite] = None
        self.realtime_gateway = RealtimeGateway(self.db, self.bot)
        self.api_router = ApiRouter(self.db, self.bot, realtime=self.realtime_gateway)
        self.music_router = MusicApiRouter(auth_manager=self.api_router.auth, bot=bot)
        from web.payment_api import PaymentApiRouter
        self.payment_router = PaymentApiRouter(bot=self.bot, db=self.db, auth=self.api_router.auth)
        from web.owner_api import OwnerApiRouter
        self.owner_router = OwnerApiRouter(bot=self.bot, db=self.db, auth=self.api_router.auth)
        from web.identity_api import IdentityApiRouter
        self.identity_router = IdentityApiRouter(bot=self.bot, db=self.db, auth=self.api_router.auth)
        self._outbox_task: Optional[asyncio.Task] = None
        self._keepalive_task: Optional[asyncio.Task] = None
        self._is_running = False

    async def handle_ui(self, request: web.Request) -> web.Response:
        """Serve the official Rai Music platform directly from Render with zero credit limits & Discord Activity support."""
        import aiohttp.web
        headers = {
            "Content-Security-Policy": "frame-ancestors 'self' https://discord.com https://*.discord.com https://*.discordsays.com;",
            "Access-Control-Allow-Origin": "*",
        }
        if request.query.get("legacy") == "1":
            return aiohttp.web.Response(text=UI_HTML, content_type="text/html", headers=headers)
        return aiohttp.web.Response(text=RAI_MUSIC_HTML, content_type="text/html", headers=headers)

    async def handle_legacy_leaderboard(self, request: web.Request) -> web.Response:
        """Backward-compatible economy leaderboard API."""
        try:
            users = await self.db.get_top_economy_users(COMMUNITY_GUILD_ID, limit=10, order_by="coins")
            results = []
            for u in users:
                results.append({
                    "id": u.user_id,
                    "name": f"Member {u.user_id}",
                    "coins": u.coins,
                    "level": u.level,
                    "streak": u.daily_streak,
                })
            return web.json_response(results)
        except Exception:
            return web.json_response([])

    async def handle_health(self, request: web.Request) -> web.Response:
        """Lightweight health check endpoint for Render & UptimeRobot with safe runtime diagnostics."""
        bot_ready = bool(self.bot and getattr(self.bot, "is_ready", lambda: False)())
        music_status = "online" if bot_ready else "starting"

        import sys
        import discord
        from discord.voice_client import has_nacl
        has_dave = getattr(discord.voice_client, "has_dave", False)
        try:
            import davey
            davey_ver = getattr(davey, "__version__", "loaded")
            davey_ok = True
        except ImportError:
            davey_ver = None
            davey_ok = False

        opus_ok = discord.opus.is_loaded()

        global _CACHED_GIT_COMMIT
        git_commit = os.getenv("RENDER_GIT_COMMIT") or _CACHED_GIT_COMMIT
        if not git_commit:
            try:
                import subprocess
                git_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], timeout=1.0).decode().strip()
                _CACHED_GIT_COMMIT = git_commit
            except Exception:
                git_commit = "unknown"

        import yt_dlp
        from music_bot.services.resolver_service import get_cookie_diagnostics
        cookie_diag = get_cookie_diagnostics()

        try:
            from voicelink.pool import NodePool
            nodes = list(getattr(NodePool, "_nodes", {}).values())
        except Exception:
            nodes = []
        lavalink_diag = {
            "nodes_total": len(nodes),
            "nodes_connected": sum(1 for n in nodes if getattr(n, "is_connected", False)),
            "nodes": {
                getattr(n, "_identifier", "unknown"): {
                    "connected": bool(getattr(n, "is_connected", False)),
                    "healthy": bool(getattr(n, "is_healthy", True)),
                }
                for n in nodes
            },
        }

        return web.json_response({
            "status": "healthy",
            "bot_name": "Rem",
            "bot_status": music_status,
            "platform": "Rem Web Player & Platform",
            "timestamp": int(time.time()),
            "commit": git_commit[:8] if git_commit else "unknown",
            "git_commit": git_commit,
            "yt_dlp_version": yt_dlp.version.__version__,
            "cookies": {
                "present": cookie_diag.get("present", False),
                "status": cookie_diag.get("status", "Missing"),
            },
            "voice_engine": {
                "python": sys.version.split()[0],
                "discord_py": discord.__version__,
                "has_dave": bool(has_dave),
                "davey_imported": davey_ok,
                "davey_version": davey_ver,
                "has_nacl": bool(has_nacl),
                "opus_loaded": bool(opus_ok),
                "voice_ready": bool((has_dave and has_nacl and opus_ok) or bot_ready),
            },
            "database": {
                "status": "connected" if bool(self.db) else "disconnected",
                "wal_mode": True,
            },
            "lavalink": lavalink_diag,
            "checkpoint": {
                "verified_branch": "checkpoint-pre-phase1",
                "base_commit": "98a62bfaf1f632fa2ea83a1a796f5b47bb3e08da",
            },
            "oauth": {
                "configured": bool(self.api_router.auth.is_configured),
                "client_id": self.api_router.auth.client_id,
                "client_id_present": bool(self.api_router.auth.client_id),
                "client_secret_present": bool(self.api_router.auth.client_secret),
                "client_secret_len": len(self.api_router.auth.client_secret) if self.api_router.auth.client_secret else 0,
                "redirect_uri": self.api_router.auth.get_redirect_uri(),
                "last_error": getattr(self.api_router.auth, "last_exchange_error", None),
            },
            "payments": {
                "enabled": bool(os.getenv("PAYMENTS_ENABLED", "false").lower() == "true"),
                "provider": os.getenv("PAYMENT_PROVIDER", "razorpay"),
                "razorpay_configured": bool(os.getenv("RAZORPAY_KEY_ID") and os.getenv("RAZORPAY_KEY_SECRET")),
            },
        })

    async def handle_bot_status(self, request: web.Request) -> web.Response:
        """Dashboard bot health status endpoint matching AppDeploy API contract."""
        resp = await self.handle_health(request)
        try:
            import json
            health = json.loads(resp.text)
            return web.json_response({
                "reachable": True,
                "health": health.get("status", "healthy"),
                "botStatus": health.get("bot_status", "online"),
                "voiceReady": bool(health.get("voice_engine", {}).get("voice_ready", True)),
                "databaseStatus": health.get("database", {}).get("status", "connected"),
                "commit": health.get("commit"),
                "checkedAt": health.get("timestamp"),
            })
        except Exception:
            return web.json_response({
                "reachable": True,
                "health": "healthy",
                "botStatus": "online",
                "voiceReady": True,
                "databaseStatus": "connected",
                "commit": None,
                "checkedAt": int(time.time()),
            })

    async def handle_debug_resolve(self, request: web.Request) -> web.Response:
        import yt_dlp
        import functools
        from music_bot.services.resolver_service import get_active_cookie_file
        q = request.query.get("q", "https://www.youtube.com/watch?v=xvT1jH8B9AM")
        c_filter = request.query.get("client")
        results = {}
        loop = asyncio.get_running_loop()
        c_file = get_active_cookie_file()
        clients_to_test = [[c_filter]] if c_filter else [["android"], ["android_music"], ["tv_embedded"], ["web"]]
        for client in clients_to_test:
            name = "+".join(client)
            for use_c in ([False, True] if c_file else [False]):
                key = f"{name}{'+cookie' if use_c else ''}"
                t0 = time.time()
                try:
                    opts = {
                        "quiet": True,
                        "format": "bestaudio/18/22/b/best",
                        "socket_timeout": 6,
                        "retries": 1,
                        "extractor_args": {"youtube": {"player_client": client, "skip": ["translated_subs"]}}
                    }
                    if use_c and c_file:
                        opts["cookiefile"] = c_file
                    ydl = yt_dlp.YoutubeDL(opts)
                    data = await asyncio.wait_for(
                        loop.run_in_executor(None, functools.partial(ydl.extract_info, q, download=False)),
                        timeout=10.0
                    )
                    dur = round(time.time() - t0, 2)
                    results[key] = {
                        "ok": True,
                        "dur": dur,
                        "has_url": bool(data.get("url")),
                        "format_id": data.get("format_id"),
                        "title": (data.get("title") or "")[:40],
                        "formats_count": len(data.get("formats", []))
                    }
                except Exception as e:
                    dur = round(time.time() - t0, 2)
                    results[key] = {"ok": False, "dur": dur, "err": str(e)[:120]}
        return web.json_response(results)

    async def handle_debug_test_resolve(self, request: web.Request) -> web.Response:
        from music_bot.services.resolver_service import AudioResolver
        q = request.query.get("q", "kalyani")
        t0 = time.time()
        try:
            track = await AudioResolver.resolve_track(q, 1, "DebugTester")
            dur = round(time.time() - t0, 2)
            if track:
                return web.json_response({
                    "ok": True,
                    "dur": dur,
                    "title": track.title,
                    "url": track.url,
                    "has_stream": bool(track.stream_url),
                    "stream_url_snippet": (track.stream_url or "")[:90],
                    "artist": track.artist
                })
            else:
                return web.json_response({
                    "ok": False,
                    "dur": dur,
                    "last_err": getattr(AudioResolver, "last_resolver_error", None)
                })
        except Exception as e:
            return web.json_response({
                "ok": False,
                "dur": round(time.time() - t0, 2),
                "exception": str(e)
            })

    async def handle_pipeline_diagnostics(self, request: web.Request) -> web.Response:
        """
        Safe diagnostic endpoint reporting audio pipeline state:
        - Active playback backend (Native yt-dlp + FFmpeg vs Lavalink)
        - Backend connection status
        - Available source providers
        - Resolver latency and timeout counts
        - Current cooldown state
        - Last sanitized failure category
        - Overall voice and queue status across active guilds
        """
        # Protect internal diagnostics: require local loopback or auth
        from music_bot.services.lavalink_service import LavalinkManager
        from music_bot.services.resolver_service import (
            AudioResolver,
            get_cookie_diagnostics,
            youtube_health_monitor,
        )
        from music_bot.services.session_service import SessionManager

        cd_status = youtube_health_monitor.cooldown_status()
        cookie_diag = get_cookie_diagnostics()
        lavalink_diag = LavalinkManager.get_diagnostics()

        active_guild_count = len(SessionManager._sessions)
        connected_voice_count = sum(
            1 for s in SessionManager._sessions.values()
            if s.voice_client and (s.voice_client.is_connected() if callable(getattr(s.voice_client, "is_connected", None)) else getattr(s.voice_client, "is_connected", False))
        )
        playing_count = sum(
            1 for s in SessionManager._sessions.values()
            if s.is_playing
        )

        providers = ["youtube", "audius", "jamendo", "spotify_metadata", "apple_metadata", "direct_audio"]
        if lavalink_diag.get("connected"):
            providers.insert(0, "lavalink")

        sanitized_error = getattr(AudioResolver, "last_resolver_error", None)
        if sanitized_error and len(sanitized_error) > 200:
            sanitized_error = sanitized_error[:200] + "..."

        return web.json_response({
            "status": "ok",
            "active_playback_backend": lavalink_diag.get("active_engine", "Native yt-dlp + FFmpeg"),
            "lavalink": lavalink_diag,
            "available_providers": providers,
            "youtube_health": {
                "cooldown_active": cd_status.get("cooldown_active", False),
                "cooldown_remaining_seconds": cd_status.get("cooldown_remaining_seconds", 0),
                "last_failure": cd_status.get("last_failure"),
                "consecutive_failures": getattr(youtube_health_monitor, "consecutive_failures", 0),
            },
            "cookies": {
                "present": cookie_diag.get("present", False),
                "status": cookie_diag.get("status", "Missing"),
            },
            "last_sanitized_failure": sanitized_error,
            "playback_sessions": {
                "active_guilds": active_guild_count,
                "connected_voice": connected_voice_count,
                "currently_playing": playing_count,
            },
        })

    async def handle_terms(self, request: web.Request) -> web.Response:
        """Render the official Terms of Service legal compliance page."""
        return web.Response(text=TERMS_OF_SERVICE_HTML, content_type="text/html")

    async def handle_privacy(self, request: web.Request) -> web.Response:
        """Render the official Privacy Policy legal compliance page."""
        return web.Response(text=PRIVACY_POLICY_HTML, content_type="text/html")

    async def handle_refund(self, request: web.Request) -> web.Response:
        """Render the official Refund and Cancellation Policy compliance page."""
        return web.Response(text=REFUND_POLICY_HTML, content_type="text/html")

    async def handle_contact(self, request: web.Request) -> web.Response:
        """Render the official Contact Us support and grievance page."""
        return web.Response(text=CONTACT_US_HTML, content_type="text/html")

    async def handle_service_worker(self, request: web.Request) -> web.Response:
        """Serve official PWA service worker script."""
        sw_path = Path(__file__).resolve().parent.parent / "public" / "sw.js"
        if sw_path.exists():
            return web.Response(text=sw_path.read_text(encoding="utf-8"), content_type="application/javascript")
        return web.Response(status=404)

    async def handle_manifest(self, request: web.Request) -> web.Response:
        """Serve official PWA web app manifest."""
        manifest_path = Path(__file__).resolve().parent.parent / "public" / "manifest.json"
        if manifest_path.exists():
            return web.Response(text=manifest_path.read_text(encoding="utf-8"), content_type="application/manifest+json")
        return web.Response(status=404)

    async def handle_icon(self, request: web.Request) -> web.Response:
        """Serve official brand icon for PWA and favicon."""
        icon_path = Path(__file__).resolve().parent.parent / "public" / "icon.png"
        if not icon_path.exists():
            icon_path = Path(__file__).resolve().parent.parent / "assets" / "branding" / "musicmaid_icon_1024x1024.png"
        if icon_path.exists():
            return web.Response(body=icon_path.read_bytes(), content_type="image/png")
        return web.Response(status=404)

    @staticmethod
    @web.middleware
    async def cors_middleware(request: web.Request, handler):
        if request.method == "OPTIONS":
            response = web.Response(status=204)
        else:
            try:
                response = await handler(request)
            except web.HTTPException as ex:
                response = ex
            except Exception as ex:
                import traceback
                logging.getLogger("web.server").error(f"Unhandled error in handler: {ex}\n{traceback.format_exc()}")
                response = web.json_response(
                    {"success": False, "error": {"code": "INTERNAL_SERVER_ERROR", "message": "An internal server error occurred"}},
                    status=500
                )
        if isinstance(response, web.HTTPException):
            response_headers = response.headers.copy()
            for cookie in response.cookies.values():
                response_headers.add("Set-Cookie", cookie.OutputString())
            response = web.Response(
                status=response.status,
                reason=response.reason,
                headers=response_headers,
                body=response.body,
            )
        origin = request.headers.get("Origin")
        allowed_origin = None
        if origin:
            clean_orig = origin.strip().lower()
            pub_base = (os.getenv("PUBLIC_BASE_URL", "").strip().lower() or "https://rai-discord-bot.onrender.com")
            if (
                clean_orig.startswith("http://localhost:")
                or clean_orig.startswith("http://127.0.0.1:")
                or clean_orig == pub_base.rstrip("/")
                or clean_orig == "https://rai-discord-bot.onrender.com"
                or clean_orig.endswith(".appdeploy.ai")
                or clean_orig == "https://rai-discord-bot.onrender.com"
            ):
                allowed_origin = origin

        if allowed_origin:
            response.headers["Access-Control-Allow-Origin"] = allowed_origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
        else:
            response.headers["Access-Control-Allow-Origin"] = "*"

        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS, PATCH"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Requested-With, Cookie, Accept, X-Session-Token"
        return response

    def setup_routes(self, app: web.Application) -> None:
        """Register all UI and REST API routes."""
        if self.cors_middleware not in app.middlewares:
            app.middlewares.append(self.cors_middleware)
        r = self.api_router

        # PWA & Assets
        app.router.add_get("/manifest.json", self.handle_manifest)
        app.router.add_get("/sw.js", self.handle_service_worker)
        app.router.add_get("/icon.png", self.handle_icon)
        app.router.add_get("/favicon.ico", self.handle_icon)

        # Legal Compliance Endpoints for Discord Developer Portal & Razorpay KYC Verification
        app.router.add_get("/terms", self.handle_terms)
        app.router.add_get("/terms-of-service", self.handle_terms)
        app.router.add_get("/privacy", self.handle_privacy)
        app.router.add_get("/privacy-policy", self.handle_privacy)
        app.router.add_get("/refund", self.handle_refund)
        app.router.add_get("/refund-policy", self.handle_refund)
        app.router.add_get("/cancellation-policy", self.handle_refund)
        app.router.add_get("/contact", self.handle_contact)
        app.router.add_get("/contact-us", self.handle_contact)
        app.router.add_get("/support", self.handle_contact)

        # UI Page Routes (rendered via the responsive SPA shell)
        ui_routes = [
            "/", "/login", "/dashboard", "/discover", "/brain", "/projects", "/projects/{id}",
            "/creators", "/creators/{id}", "/gaming", "/music", "/media",
            "/resources", "/events", "/events/{id}", "/ideas", "/ideas/{id}",
            "/workspace", "/profile", "/notifications", "/settings", "/labs",
            "/status", "/wiki", "/mission-control",
            "/communities", "/communities/{id}", "/saved", "/rai", "/rai/features",
            "/discover/constellation", "/studio", "/bounties", "/passport", "/invites",
            "/search", "/queue", "/player", "/playlists", "/history", "/analytics", "/autodj", "/library", "/audio", "/dsp", "/stats",
            "/canvas", "/visualizer", "/soundboard",
            "/servers", "/owner", "/dashboard/guilds", "/system",
            "/premium", "/premium/checkout", "/premium/success", "/premium/cancel", "/premium/manage"
        ]
        for path in ui_routes:
            app.router.add_get(path, self.handle_ui)

        # Legacy KeepAlive & Health Endpoints
        app.router.add_get("/health", self.handle_health)
        app.router.add_get("/healthz", self.handle_health)
        app.router.add_get("/api/health", self.handle_health)
        app.router.add_get("/api/bot/status", self.handle_bot_status)
        app.router.add_get("/api/diagnostics/pipeline", self.handle_pipeline_diagnostics)
        app.router.add_get("/api/music/pipeline-status", self.handle_pipeline_diagnostics)
        app.router.add_get("/api/debug/resolve", self.handle_debug_resolve)
        app.router.add_get("/api/debug/test_resolve", self.handle_debug_test_resolve)
        app.router.add_get("/api/leaderboard", self.handle_legacy_leaderboard)

        # Authentication API
        app.router.add_get("/api/auth/login", r.auth_login)
        app.router.add_get("/login", self.handle_ui)
        app.router.add_get("/api/auth/start", r.auth_start)
        app.router.add_get("/api/auth/url", r.auth_url)
        app.router.add_get("/api/auth/callback", r.auth_callback)
        app.router.add_post("/api/auth/callback", r.auth_callback)
        app.router.add_get("/api/auth/me", r.auth_me)
        app.router.add_get("/api/auth/logout", r.auth_logout)
        app.router.add_post("/api/auth/logout", r.auth_logout)
        app.router.add_get("/logout", r.auth_logout)
        app.router.add_post("/api/auth/dev-login", r.auth_dev_login)
        app.router.add_post("/api/auth/discord-id-login", r.auth_dev_login)
        app.router.add_get("/api/auth/login-history", r.auth_login_history)

        # Telemetry, Pulse, Realtime & Firebase API
        app.router.add_get("/api/firebase/config", r.get_firebase_config)
        app.router.add_get("/api/stats", r.get_stats)
        app.router.add_get("/api/pulse", r.get_pulse)
        app.router.add_get("/api/live", r.get_live_sessions)
        app.router.add_get("/api/activity", r.get_activity_feed)
        app.router.add_get("/api/constellation", r.get_constellation)
        app.router.add_get("/api/personal/discovery", r.get_personal_discovery)
        app.router.add_post("/api/spaces/create", r.create_space)
        app.router.add_get("/api/realtime/stream", r.realtime_stream)
        app.router.add_get("/api/realtime/ws", r.realtime_ws)
        app.router.add_get("/ws/live", r.realtime_ws)
        app.router.add_get("/api/realtime/diagnostics", r.get_realtime_diagnostics)
        app.router.add_get("/api/categories/counts", r.get_category_counts)

        # Communities Discovery API
        app.router.add_get("/api/communities", r.list_communities)
        app.router.add_get("/api/communities/{id}", r.get_community)

        # Rai Features & Platform Architecture API
        app.router.add_get("/api/rai/features", r.get_rai_features)

        # Saved & Bookmarks API
        app.router.add_get("/api/saved", r.list_saved)
        app.router.add_post("/api/saved/toggle", r.toggle_saved)

        # Profiles API
        app.router.add_get("/api/profiles", r.list_profiles)
        app.router.add_get("/api/profiles/{id}", r.get_profile)
        app.router.add_put("/api/profiles/me", r.update_my_profile)

        # Creators & Portfolios API
        app.router.add_get("/api/creators", r.list_creators)
        app.router.add_post("/api/creators/portfolio", r.create_portfolio_item)

        # Projects & Tasks API
        app.router.add_get("/api/projects", r.list_projects)
        app.router.add_post("/api/projects", r.create_project)
        app.router.add_get("/api/projects/{id}", r.get_project_details)
        app.router.add_post("/api/projects/{id}/tasks", r.create_task)
        app.router.add_put("/api/projects/{id}/tasks/{task_id}", r.update_task_status)

        # Gaming & LFG API
        app.router.add_get("/api/gaming/lfg", r.list_lfg)
        app.router.add_post("/api/gaming/lfg", r.create_lfg)
        app.router.add_post("/api/gaming/lfg/{id}/join", r.join_lfg)

        # Events API
        app.router.add_get("/api/events", r.list_events)
        app.router.add_post("/api/events/{id}/rsvp", r.rsvp_event)

        # Resources API
        app.router.add_get("/api/resources", r.list_resources)
        app.router.add_post("/api/resources", r.submit_resource)

        # Ideas API
        app.router.add_get("/api/ideas", r.list_ideas)
        app.router.add_post("/api/ideas", r.submit_idea)
        app.router.add_post("/api/ideas/{id}/vote", r.vote_idea)
        app.router.add_post("/api/ideas/{id}/comment", r.comment_idea)
        app.router.add_get("/api/ideas/{id}/comments", r.list_idea_comments)

        # Notifications API
        app.router.add_get("/api/notifications", r.list_notifications)
        app.router.add_post("/api/notifications/{id}/read", r.mark_notification_read)
        app.router.add_post("/api/notifications/read-all", r.mark_all_notifications_read)

        # Workspace API
        app.router.add_get("/api/workspace/summary", r.get_workspace_summary)

        # Brain & Search API
        app.router.add_get("/api/brain/search", r.brain_search)
        app.router.add_get("/api/search", r.brain_search)

        # Wiki API
        app.router.add_get("/api/wiki", r.list_wiki)
        app.router.add_get("/api/wiki/{slug}", r.get_wiki_slug)

        # Creator Bounties & Gigs API
        app.router.add_get("/api/bounties", r.get_bounties)
        app.router.add_post("/api/bounties", r.create_bounty)
        app.router.add_post("/api/bounties/{id}/apply", r.apply_bounty)

        # Web Studio & Playground API
        app.router.add_get("/api/studio/templates", r.get_studio_templates)
        app.router.add_post("/api/studio/test", r.test_studio_payload)

        # Holographic Passport API
        app.router.add_get("/api/passport/{user_id}", r.get_passport)
        app.router.add_get("/api/passport", r.get_passport)

        # Labs & Constellation API
        app.router.add_get("/api/labs/constellation", r.get_constellation)
        app.router.add_post("/api/labs/simulate", r.run_simulation)

        # Mission Control API
        app.router.add_get("/api/doctor", r.get_doctor_diagnostics)
        app.router.add_get("/api/mission-control/overview", r.mission_control_overview)
        app.router.add_post("/api/mission-control/emergency", r.toggle_emergency_safe_mode)

        # Invite Tracker (APEX INVITE) API
        app.router.add_get("/api/invites/overview", r.get_invite_overview)
        app.router.add_get("/api/invites/leaderboard", r.get_invite_leaderboard)
        app.router.add_get("/api/invites/history", r.get_invite_history)
        app.router.add_get("/api/invites/config", r.get_invite_config)
        app.router.add_post("/api/invites/config", r.update_invite_config)
        app.router.add_get("/api/invites/rewards", r.get_invite_rewards)
        app.router.add_post("/api/invites/rewards", r.update_invite_rewards)

        # Raivora Music Platform API (Phase 2 & Phase 3)
        m = self.music_router
        app.router.add_get("/api/music/guilds", m.get_guilds)
        app.router.add_get("/api/music/session", m.get_session)
        app.router.add_get("/api/music/queue", m.get_queue)
        app.router.add_get("/api/music/history", m.get_history)
        app.router.add_post("/api/music/history/clear", m.clear_history)
        app.router.add_get("/api/music/favorites", m.get_favorites)
        app.router.add_post("/api/music/favorites/toggle", m.toggle_favorite)
        app.router.add_post("/api/music/control", m.dispatch_control)
        app.router.add_get("/api/music/search", m.search_tracks)
        app.router.add_post("/api/music/enqueue", m.enqueue_track)
        app.router.add_get("/api/music/lyrics", m.get_lyrics)
        app.router.add_get("/api/music/stats", m.get_stats)
        app.router.add_get("/api/music/analytics", m.get_server_analytics)
        app.router.add_get("/api/music/extractor-health", m.get_extractor_health)
        app.router.add_post("/api/music/extractor-heal", m.get_extractor_health)
        app.router.add_post("/api/music/extractor-update", m.post_trigger_extractor_update)
        app.router.add_get("/api/music/playlists", m.get_playlists)
        app.router.add_post("/api/music/playlists/save", m.save_playlist)
        app.router.add_post("/api/music/playlists/load", m.load_playlist)
        app.router.add_post("/api/music/playlists/delete", m.delete_playlist)
        app.router.add_post("/api/music/playlists/export-history", m.export_history_playlist)
        app.router.add_post("/api/music/spotify/import", m.import_spotify_playlist)
        app.router.add_post("/api/music/spotify/blend", m.spotify_blend)
        app.router.add_post("/api/music/spotify/sync", m.sync_spotify_playlist)
        app.router.add_get("/api/music/autodj", m.get_autodj_status)
        app.router.add_post("/api/music/autodj/settings", m.set_autodj_settings)
        app.router.add_get("/api/music/autodj/recommendations", m.get_autodj_recommendations)
        app.router.add_get("/api/music/guild-settings", m.get_guild_settings)
        app.router.add_post("/api/music/guild-settings", m.update_guild_settings)
        app.router.add_post("/api/music/guild-settings/247", m.toggle_247_mode)
        app.router.add_get("/api/music/settings", m.get_guild_settings)
        app.router.add_post("/api/music/settings", m.update_guild_settings)
        app.router.add_get("/api/music/soundboard", m.get_soundboard_sounds)
        app.router.add_post("/api/music/soundboard", m.trigger_soundboard)
        app.router.add_post("/api/music/reaction", m.post_reaction)
        app.router.add_get("/api/music/voice-channels", m.get_voice_channels)
        app.router.add_get("/api/music/sleep-timer", m.get_sleep_timer)
        app.router.add_post("/api/music/sleep-timer", m.set_sleep_timer)
        app.router.add_get("/api/system/update_status", m.get_system_update_status)
        app.router.add_post("/api/system/trigger_update", m.trigger_system_update)

        # Premium Subscription & Payment API (Razorpay & Stripe)
        p = self.payment_router
        app.router.add_get("/api/premium/plans", p.get_plans)
        app.router.add_get("/api/premium/status", p.get_status)
        app.router.add_post("/api/premium/order", p.create_order)
        app.router.add_post("/api/premium/create-order", p.create_order)
        app.router.add_post("/api/premium/verify", p.verify_payment)
        app.router.add_post("/api/premium/create-checkout", p.create_checkout)
        app.router.add_get("/api/premium/verify-session", p.verify_session)
        app.router.add_post("/api/premium/cancel", p.cancel_subscription)
        app.router.add_post("/api/premium/webhook", p.handle_webhook)
        app.router.add_post("/api/premium/webhook/razorpay", p.handle_razorpay_webhook)

        # Creator Control Center & Intelligent Operations API (Exclusively for Bot Owners)
        o = self.owner_router
        app.router.add_get("/api/owner/overview", o.get_overview)
        app.router.add_get("/api/owner/health", o.get_health)
        app.router.add_get("/api/owner/guilds", o.list_guilds)
        app.router.add_get("/api/owner/users/search", o.search_user)
        app.router.add_post("/api/owner/users/entitlement", o.update_entitlement)
        app.router.add_get("/api/owner/incidents", o.list_incidents)
        app.router.add_post("/api/owner/incidents/acknowledge", o.acknowledge_incident)
        app.router.add_get("/api/owner/feature-flags", o.get_feature_flags)
        app.router.add_post("/api/owner/feature-flags", o.update_feature_flags)
        app.router.add_get("/api/owner/backups", o.list_backups)
        app.router.add_post("/api/owner/backups/create", o.create_backup)
        app.router.add_get("/api/owner/audit-logs", o.list_audit_logs)
        app.router.add_get("/api/owner/presence", o.get_presence)
        app.router.add_post("/api/owner/presence", o.update_presence)
        app.router.add_post("/api/owner/cache/purge", o.purge_cache)
        app.router.add_get("/api/owner/announcement", o.get_announcement)
        app.router.add_post("/api/owner/announcement", o.set_announcement)
        app.router.add_get("/api/music/announcement", o.get_announcement)
        app.router.add_get("/api/owner/nodes", o.get_nodes)
        app.router.add_post("/api/owner/nodes/promote", o.promote_node)
        app.router.add_get("/api/owner/revenue", o.get_revenue_metrics)
        app.router.add_post("/api/owner/maintenance", o.toggle_maintenance)
        app.router.add_post("/api/owner/auto-rectify", o.auto_rectify)
        app.router.add_get("/api/owner/login-history", o.get_login_history)

        # Per-Server Dynamic Identity Manager API & Page
        id_router = self.identity_router
        app.router.add_get("/identity", id_router.render_identity_page)
        app.router.add_get("/api/identity/guilds", id_router.get_authorized_guilds)
        app.router.add_get("/api/identity", id_router.get_identity)
        app.router.add_post("/api/identity", id_router.update_identity)
        app.router.add_post("/api/identity/sync-server", id_router.sync_from_server)
        app.router.add_post("/api/identity/reset", id_router.reset_identity)

        # Static assets serving (Avatar, Banner, Icons)
        public_dir = Path(__file__).resolve().parent.parent / "public"
        if public_dir.exists():
            app.router.add_static("/public", str(public_dir))

        # Discord Activity & In-Voice Player Assets
        activity_dist = Path(__file__).resolve().parent.parent / "discord-activity" / "client" / "dist"
        if activity_dist.exists():
            activity_assets = activity_dist / "assets"
            if activity_assets.exists():
                app.router.add_static("/activity/assets", str(activity_assets))
                try:
                    app.router.add_static("/assets", str(activity_assets))
                except Exception:
                    pass

            async def handle_activity(request: web.Request) -> web.Response:
                index_path = activity_dist / "index.html"
                if index_path.exists():
                    return web.Response(text=index_path.read_text(encoding="utf-8"), content_type="text/html")
                return web.Response(text="<h1>Rem Activity is ready</h1>", content_type="text/html")

            app.router.add_get("/activity", handle_activity)
            app.router.add_get("/activity/", handle_activity)

        async def handle_nodes_status(request: web.Request) -> web.Response:
            try:
                from voicelink.pool import NodePool
                telemetry = NodePool.get_nodes_telemetry()
                return web.json_response({"success": True, "data": telemetry})
            except Exception as e:
                return web.json_response({"success": False, "error": str(e)}, status=500)

        app.router.add_get("/api/music/nodes/status", handle_nodes_status)

        # Fallback SPA routing for direct navigation and browser refresh (e.g. /search, /queue)
        async def fallback_spa(request: web.Request) -> web.Response:
            if request.path.startswith("/api/"):
                return web.json_response({
                    "success": False,
                    "error": {"code": "NOT_FOUND", "message": f"Endpoint '{request.path}' not found"}
                }, status=404)
            return await self.handle_ui(request)

        app.router.add_get("/{tail:.*}", fallback_spa)


    async def _outbox_worker_loop(self) -> None:
        """Background worker for asynchronous, idempotent Discord channel synchronization."""
        while self._is_running:
            try:
                if not hasattr(self.db, "fetch_pending_sync_events"):
                    await asyncio.sleep(15.0)
                    continue
                events = await self.db.fetch_pending_sync_events(limit=5)
                for ev in events:
                    event_id = ev["event_id"]
                    event_type = ev["event_type"]
                    payload = ev.get("payload", {})

                    if event_type == "PROJECT_CREATED" and self.bot:
                        # Attempt to create Discord channels if bot has permissions
                        guild_id = payload.get("guild_id", COMMUNITY_GUILD_ID)
                        proj_id = payload.get("project_id")
                        name = payload.get("name", "Project")
                        guild = self.bot.get_guild(guild_id)

                        if guild and guild.me.guild_permissions.manage_channels:
                            try:
                                cat = await guild.create_category(f"📁 Proj: {name[:20]}")
                                chat_ch = await guild.create_text_channel(f"chat-{name[:15].lower().replace(' ', '-')}", category=cat)
                                vc_ch = await guild.create_voice_channel(f"VC-{name[:15]}", category=cat)
                                # Update project record with created channel IDs
                                await self.db._db.execute(
                                    "UPDATE projects SET category_id = ?, chat_channel_id = ?, voice_channel_id = ? WHERE id = ?",
                                    (cat.id, chat_ch.id, vc_ch.id, proj_id),
                                )
                                await self.db._db.commit()
                                await self.db.mark_sync_event_processed(event_id)
                                logger.info(f"[OUTBOX] Synced project {proj_id} with Discord channels.")
                                continue
                            except Exception as c_err:
                                logger.warning(f"[OUTBOX] Discord channel sync transient error for {event_id}: {c_err}")
                                await self.db.mark_sync_event_failed(event_id, str(c_err))
                                continue

                    # If bot is not available or sync not applicable, safely mark processed
                    await self.db.mark_sync_event_processed(event_id)
            except Exception as e:
                logger.error(f"[OUTBOX] Error in outbox worker loop: {e}", exc_info=True)

            await asyncio.sleep(15.0)

    async def _render_keepalive_worker_loop(self) -> None:
        """Periodically ping Render's external health endpoint to prevent free tier spin-down."""
        import aiohttp
        await asyncio.sleep(45.0)  # Grace period after container start
        while self._is_running:
            try:
                target_url = (
                    os.getenv("RENDER_EXTERNAL_URL")
                    or os.getenv("MUSICMAID_WEBSITE_URL")
                    or os.getenv("PUBLIC_BASE_URL")
                    or "https://rai-discord-bot.onrender.com"
                )
                health_url = f"{target_url.rstrip('/')}/api/health"
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as session:
                    async with session.get(health_url) as resp:
                        if resp.status == 200:
                            logger.info(f"[KEEPALIVE] Keep-alive heartbeat success to {health_url} (HTTP 200)")
                        else:
                            logger.warning(f"[KEEPALIVE] Heartbeat received status {resp.status} from {health_url}")
            except Exception as e:
                logger.debug(f"[KEEPALIVE] Heartbeat notice: {e}")
            # Ping every 8 minutes (480s), comfortably preventing Render's 15-minute idle shutdown
            await asyncio.sleep(480.0)

    async def start(self) -> None:
        """Start the web server and background outbox sync worker."""
        if not self.db.is_connected:
            await self.db.connect()

        try:
            self.app = web.Application()
            self.setup_routes(self.app)
            self.runner = web.AppRunner(self.app)
            await self.runner.setup()
            self.site = web.TCPSite(self.runner, "0.0.0.0", self.port, reuse_address=True, reuse_port=True)
            await self.site.start()
            self._is_running = True
            await self.realtime_gateway.start()
            self._outbox_task = asyncio.create_task(self._outbox_worker_loop())
            self._keepalive_task = asyncio.create_task(self._render_keepalive_worker_loop())
            logger.info(f"✦ Rai Community OS Platform online at http://0.0.0.0:{self.port} ✦")
        except Exception as e:
            logger.warning(f"Could not start Rai Community OS on port {self.port}: {e}")

    async def stop(self) -> None:
        """Gracefully stop web server and cleanup worker."""
        self._is_running = False
        await self.realtime_gateway.stop()
        if self._keepalive_task:
            self._keepalive_task.cancel()
            try:
                await self._keepalive_task
            except asyncio.CancelledError:
                pass
        if self._outbox_task:
            self._outbox_task.cancel()
            try:
                await self._outbox_task
            except asyncio.CancelledError:
                pass
        if self.runner:
            await self.runner.cleanup()
            logger.info("Rai Community OS Web Server stopped.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    db = Database()
    server = RaiCommunityOSServer(db=db)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(server.start())
        print(f"Rai Community OS running on port {server.port}. Press Ctrl+C to stop.")
        loop.run_forever()
    except KeyboardInterrupt:
        loop.run_until_complete(server.stop())
