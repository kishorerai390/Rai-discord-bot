"""MIT License

Copyright (c) 2023 - present MusicMaid Development

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

from __future__ import annotations

import asyncio
import os
import re
import aiohttp
import logging
import time

from discord import Client, Member, User
from discord.ext.commands import Bot
from typing import Dict, Optional, Union, List, Any, TYPE_CHECKING
from urllib.parse import quote

from . import (
    __version__
)

from .enums import SearchType, NodeAlgorithm
from .exceptions import (
    NodeConnectionFailure,
    NodeCreationError,
    NodeException,
    NodeNotAvailable,
    NoNodesAvailable,
    TrackLoadError
)
from .objects import Playlist, Track
from .utils import ExponentialBackoff, NodeStats, NodeInfo, Ping
from .enums import RequestMethod
from .ratelimit import YTRatelimit, YTToken, STRATEGY
from .config import Config
from .node_status import (
    NODE_AUTH_FAILED,
    NODE_UNAVAILABLE,
    classify_node_error,
    safe_error_detail,
)

if TYPE_CHECKING:
    from .player import Player

URL_REGEX = re.compile(
    r"https?://(?:www\.)?.+"
)

NODE_VERSION = "v4"

# A reconnect loop and external watchdogs can both notice a closed socket. Keep
# retries capped, and honor a shared cooldown when the server asks us to back
# off (notably HTTP 429 responses from free/community Lavalink nodes).
MAX_RECONNECT_BACKOFF_SECONDS = 60.0
RATE_LIMIT_RETRY_SECONDS = 120.0
# Connections which repeatedly open and close before they are stable need a
# separate cooldown; successful websocket setup alone must not reset backoff.
STABLE_CONNECTION_SECONDS = 30.0


def _node_retry_cooldown_seconds(error: object) -> float:
    """Return a bounded cooldown for transient Lavalink endpoint failures."""
    message = str(error).lower()
    if "http 404" in message or "handshake failed: http 404" in message:
        return 300.0
    if _is_rate_limited_error(Exception(message)):
        return RATE_LIMIT_RETRY_SECONDS
    if any(marker in message for marker in (
        "http 500", "http 502", "http 503", "http 504",
        "proxy error", "upstream", "bad gateway", "service unavailable",
        "gateway timeout",
    )):
        return 60.0
    if any(marker in message for marker in (
        "connection refused", "connection failed", "cannot connect",
        "clientconnectorerror", "server disconnected",
    )):
        return 30.0
    return 0.0


def _websocket_retry_cooldown_seconds(consecutive_closures: int) -> float:
    """Increase reconnect delay for repeatedly flapping WebSocket sessions."""
    failures = max(1, int(consecutive_closures))
    return min(30.0 * (2 ** min(failures - 1, 4)), 300.0)


def _is_rate_limited_error(error: Exception) -> bool:
    """Return whether an exception represents an upstream HTTP 429/rate limit."""
    message = str(error).lower()
    return (
        "429" in message
        or "too many requests" in message
        or "rate-limited" in message
        or "rate limited" in message
        or "rate limit" in message
    )


class Node:
    """The base class for a node. 
       This node object represents a Lavalink node.
    """

    def __init__(
        self,
        *,
        pool,
        bot: Bot,
        host: str,
        port: int,
        password: str,
        identifier: str,
        secure: bool = False,
        heartbeat: int = 30,
        yt_ratelimit: dict = None,
        session: Optional[aiohttp.ClientSession] = None,
        resume_key: Optional[str] = None,
        logger: Optional[logging.Logger] = None
    ):
        self._bot: Bot = bot
        self._host: str = host
        self._port: int = port
        self._pool: NodePool = pool
        self._password: str = password
        self._identifier: str = identifier
        self._heartbeat: int = heartbeat
        self._secure: bool = secure
        self._logger: Optional[logging.Logger] = logger
        self._stats: Optional[NodeStats] = None

        # Lavalink v4 supports session resumption when the client asks for it.
        # Replaying the current track in reconnect() covers clients/forks that
        # ignore the flag; neither path destroys the player or its queue.
        self._websocket_uri: str = f"{'wss' if self._secure else 'ws'}://{self._host}:{self._port}/" + NODE_VERSION + "/websocket?resume=true"
        self._rest_uri: str = f"{'https' if self._secure else 'http'}://{self._host}:{self._port}"

        self._session: aiohttp.ClientSession = session or aiohttp.ClientSession()
        self._websocket: aiohttp.ClientWebSocketResponse = None
        self._task: asyncio.Task = None

        self.resume_key: str = resume_key or str(os.urandom(8).hex())
        self._session_id: str = None
        self._available: bool = False
        self._connecting: bool = False
        # One reconnect scheduler per node; external watchdogs must not race it.
        self._reconnecting: bool = False
        self._reconnect_task: Optional[asyncio.Task] = None
        # monotonic timestamp; shared by the reconnect loop and external callers
        self._retry_after: float = 0.0
        self._connected_at: float = 0.0
        self._consecutive_ws_closures: int = 0
        self._reconnect_not_before: float = 0.0
        self._unstable_connections: int = 0
        # Structured recovery telemetry (never contains credentials).
        self._reconnect_attempts: int = 0
        self._last_error: str = ""
        self._last_replay_at: float = 0.0
        # Voice-WebSocket health telemetry used to rank nodes by real playback
        # stability rather than REST /stats alone.
        self._voice_drop_events: int = 0
        self._last_voice_drop_ts: float = 0.0
        # Lavalink v4 marks a websocket handshake that resumed an existing
        # session with ``resumed: true``; in that case audio is already
        # restored and replaying it would restart/cut the current song.
        self._resumed: bool = False

        user_id = str(bot.user.id) if (bot and bot.user) else str(getattr(bot, "client_id", 0) or os.getenv("CLIENT_ID", "1556676516274905218"))
        self._headers: Dict[str, str] = {
            "Authorization": self._password,
            "User-Id": user_id,
            "Client-Name": f"Voicelink/{__version__}",
            'Resume-Key': self.resume_key
        }

        self._players: Dict[int, Player] = {}
        self._info: Optional[NodeInfo] = None
        
        self.yt_ratelimit: Optional[YTRatelimit] = STRATEGY.get(yt_ratelimit.get("strategy"))(self, yt_ratelimit) if yt_ratelimit and yt_ratelimit.get("tokens") else None
        self._last_error_time: float = 0.0
        self.latency_ms: float = 50.0
        self.is_healthy: bool = True
        self.server_players: int = 0
        self.last_probe_time: float = 0.0
        self.consecutive_probe_failures: int = 0

        self._bot.add_listener(self._update_handler, "on_socket_response")

    def __repr__(self):
        return (
            f"<Voicelink.node ws_uri={self._websocket_uri} rest_uri={self._rest_uri} "
            f"player_count={len(self._players)}>"
        )

    def _log_event(self, level: str, event: str, **fields: object) -> None:
        """Emit a structured node event. Callers must pass already-safe values."""
        if not self._logger:
            return
        details = " ".join(f"{key}={value}" for key, value in fields.items() if value is not None)
        message = f"[Lavalink] event={event} node={self._identifier}"
        if details:
            message = f"{message} {details}"
        getattr(self._logger, level, self._logger.info)(message)

    def get_player(self, guild_id: int) -> Optional[Player]:
        """Takes a guild ID as a parameter. Returns a voicelink Player object."""
        return self._players.get(guild_id, None)
    
    @property
    def is_connected(self) -> bool:
        """"Property which returns whether this node is connected and ready"""
        return self._websocket is not None and not self._websocket.closed and self._session_id is not None

    @property
    def stats(self) -> NodeStats:
        """Property which returns the node stats."""
        return self._stats

    @property
    def players(self) -> Dict[int, Player]:
        """Property which returns a dict containing the guild ID and the player object."""
        return self._players

    @property
    def bot(self) -> Bot:
        """Property which returns the discord.py client linked to this node"""
        return self._bot

    @property
    def player_count(self) -> int:
        """Property which returns how many players are connected to this node"""
        return len(self.players)

    @property
    def pool(self) -> NodePool:
        """Property which returns the pool this node is apart of"""
        return self._pool

    @property
    def latency(self) -> float:
        """Property which returns the latency of the node"""
        return Ping(self._host, port=self._port).get_ping()

    async def _update_handler(self, data: dict) -> None:
        await self._bot.wait_until_ready()

        if not data:
            return

        if data.get("t") == "VOICE_SERVER_UPDATE":
            guild_id = int(data["d"]["guild_id"])
            player = self._players.get(guild_id)
            if not player:
                guild = self._bot.get_guild(guild_id)
                if guild and guild.voice_client:
                    player = guild.voice_client
                    self._players[guild_id] = player
            if player:
                await player.on_voice_server_update(data["d"])

        elif data.get("t") == "VOICE_STATE_UPDATE":
            if int(data["d"]["user_id"]) != self._bot.user.id:
                return

            guild_id = int(data["d"]["guild_id"])
            player = self._players.get(guild_id)
            if not player:
                guild = self._bot.get_guild(guild_id)
                if guild and guild.voice_client:
                    player = guild.voice_client
                    self._players[guild_id] = player
            if player:
                await player.on_voice_state_update(data["d"])
            
    async def _listen(self) -> None:
        disconnect_reason = "websocket closed"
        while True:
            try:
                msg = await self._websocket.receive()

                if msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.CLOSING, aiohttp.WSMsgType.CLOSE):
                    self._available = False
                    disconnect_reason = "websocket closed"
                    self._logger.warning(f"WebSocket closed for node [{self._identifier}]")
                    break

                elif msg.type == aiohttp.WSMsgType.ERROR:
                    self._available = False
                    disconnect_reason = "websocket error"
                    self._logger.error(f"WebSocket error for node [{self._identifier}]")
                    break
                
                elif msg.type == aiohttp.WSMsgType.TEXT:
                    self._bot.loop.create_task(self._handle_payload(msg.json()))

            except aiohttp.ClientConnectionError as e:
                disconnect_reason = safe_error_detail(e)
                self._logger.error(f"Connection error: {disconnect_reason}")
                self._available = False
                break
            
            except Exception as e:
                disconnect_reason = safe_error_detail(e)
                self._logger.exception(f"Unexpected error: {disconnect_reason}")
                self._available = False
                break

        # A closed or errored socket is not eligible for playback until the
        # reconnect handshake and a fresh /stats health probe both succeed.
        self.is_healthy = False
        self._last_error = disconnect_reason
        self._last_error_time = time.time()
        self._log_event(
            "warning", "node_disconnected", reason=disconnect_reason,
            players=len(getattr(self, "_players", {})),
        )

        # A socket that repeatedly closes immediately is a flapping upstream.
        # Back off independently of the reconnect-loop jitter so every new loop
        # does not restart at the same short delay.
        connected_at = getattr(self, "_connected_at", 0.0)
        if connected_at and (time.monotonic() - connected_at) >= 120.0:
            self._consecutive_ws_closures = 0
        self._consecutive_ws_closures = getattr(self, "_consecutive_ws_closures", 0) + 1
        ws_cooldown = _websocket_retry_cooldown_seconds(self._consecutive_ws_closures)
        self._retry_after = max(
            getattr(self, "_retry_after", 0.0),
            time.monotonic() + ws_cooldown,
        )
        self._logger.warning(
            f"Node [{self._identifier}] WebSocket is unstable; "
            f"retry cooldown set to {int(ws_cooldown)}s."
        )
        self._schedule_reconnect()

    def _note_disconnected(self) -> None:
        """Back off repeated connections which close before becoming stable."""
        connected_at = getattr(self, "_connected_at", 0.0)
        if not connected_at:
            return

        now = time.monotonic()
        connected_duration = max(0.0, now - connected_at)
        self._connected_at = 0.0
        if connected_duration >= STABLE_CONNECTION_SECONDS:
            self._unstable_connections = 0
            self._reconnect_not_before = 0.0
            return

        self._unstable_connections = getattr(self, "_unstable_connections", 0) + 1
        exponent = min(self._unstable_connections, 6)
        delay = min(MAX_RECONNECT_BACKOFF_SECONDS, 2.0 ** exponent)
        self._reconnect_not_before = max(
            getattr(self, "_reconnect_not_before", 0.0),
            now + delay,
        )
        self._logger.info(
            f"Node [{self._identifier}] connection closed after {connected_duration:.1f}s; "
            f"backing off reconnect for {delay:.1f}s."
        )

    def _schedule_reconnect(self) -> None:
        """Start at most one reconnect scheduler for this node."""
        if self._available and self.is_connected:
            return
        if getattr(self, "_reconnecting", False) or getattr(self, "_connecting", False):
            return

        self._reconnecting = True
        self._reconnect_attempts = 0
        self._log_event(
            "info", "reconnection_started",
            reason=getattr(self, "_last_error", "") or "node unavailable",
        )
        self._reconnect_task = self._bot.loop.create_task(self._reconnect_loop())

    async def _reconnect_loop(self) -> None:
        backoff = ExponentialBackoff(base=7)
        try:
            while not self._available:
                attempt = getattr(self, "_reconnect_attempts", 0) + 1
                self._reconnect_attempts = attempt
                retry = min(backoff.delay(), MAX_RECONNECT_BACKOFF_SECONDS)
                now = time.monotonic()
                retry_after = max(0.0, getattr(self, "_retry_after", 0.0) - now)
                retry_after = max(retry_after, max(0.0, getattr(self, "_reconnect_not_before", 0.0) - now))
                retry = max(retry, retry_after)
                self._logger.info(f"Trying to reconnect node [{self._identifier}] in {round(retry)}s")
                await asyncio.sleep(retry)
                if getattr(self, "_connecting", False):
                    continue
                try:
                    await self.connect()
                    if self._available:
                        self._log_event("info", "reconnection_successful", attempt=attempt)
                        self._last_error = ""
                        self._reconnect_attempts = 0
                except Exception as e:
                    error_detail = safe_error_detail(e)
                    self._last_error = error_detail
                    self._log_event(
                        "error", "reconnection_failed", attempt=attempt,
                        error_kind=classify_node_error(e), detail=error_detail,
                    )
                    if _is_rate_limited_error(e):
                        self._retry_after = max(
                            getattr(self, "_retry_after", 0.0),
                            time.monotonic() + RATE_LIMIT_RETRY_SECONDS,
                        )
        finally:
            self._reconnecting = False

    async def _handle_payload(self, data: dict) -> None:
        op = data.get("op", None)
        if not op:
            return

        if op == "ready":
            self._session_id = data.get("sessionId")
            self._resumed = bool(data.get("resumed"))
            # The WebSocket handshake alone is not enough to restore a node:
            # require a successful REST stats probe before node selection.
            if self._session_id:
                await NodePool.probe_node_health(self)
            return

        if op == "stats":
            self._stats = NodeStats(data)
            return

        # Player-scoped Lavalink messages must identify their guild. Some forks
        # emit session/plugin events without guildId; ignore those safely.
        if op in ("event", "playerUpdate"):
            guild_id = data.get("guildId")
            if guild_id is None:
                return
            player = self._players.get(int(guild_id))
            if player is None:
                return

            if op == "event":
                await player._dispatch_event(data)
            else:
                await player._update_state(data)

    async def send(self, method: RequestMethod, query: str, data: Union[dict, str] = {}) -> dict:
        if not self._available:
            for _ in range(4):
                await asyncio.sleep(0.5)
                if self._available:
                    break
            if not self._available:
                raise NodeNotAvailable(f"The node '{self._identifier}' is unavailable.")
        
        uri: str = f"{self._rest_uri}/{NODE_VERSION}/{query}"
        async with self._session.request(
            method=method.value,
            url=uri,
            headers={"Authorization": self._password},
            json=data,
            timeout=aiohttp.ClientTimeout(total=4.5)
        ) as resp:
            if resp.status >= 300:
                err_text = await resp.text()
                lower_err_text = err_text.lower()
                if resp.status >= 500:
                    self.is_healthy = False
                    self.consecutive_probe_failures = getattr(self, "consecutive_probe_failures", 0) + 1
                    self._last_error_time = time.time()
                    self._last_error = err_text[:120].strip() or f"HTTP {resp.status}"
                if self._logger:
                    error_body = err_text[:120].strip() or getattr(resp, "reason", None) or "empty response body"
                    log = self._logger.warning if resp.status >= 500 else self._logger.error
                    log(f"Lavalink REST error on {method.value} {uri}: {resp.status} - {error_body}")
                if "<html" in err_text.lower():
                    clean_err = f"Gateway Error {resp.status} (Upstream Lavalink node unreachable)"
                else:
                    clean_err = err_text[:200].strip() or getattr(resp, "reason", None) or "empty response body"
                raise NodeException(f"Getting errors from Lavalink REST api: HTTP {resp.status} - {clean_err}")
            
            if method == RequestMethod.DELETE:
                return await resp.json(content_type=None)

            return await resp.json()

    async def connect(self) -> Node:
        """Initiates a connection with a Lavalink node and adds it to the node pool."""

        # Validate configuration before touching the network. Never include the
        # password itself in the exception or in logs.
        password = getattr(self, "_password", None)
        host = getattr(self, "_host", None)
        port = getattr(self, "_port", None)
        if password is not None and (
            not str(password).strip()
            or str(password).strip().lower() in ("your_password", "yourpassword", "changeme", "password")
        ):
            self._last_error = "missing or placeholder credentials"
            self._log_event("error", "authentication_failed", reason=self._last_error)
            raise NodeConnectionFailure(f"{NODE_AUTH_FAILED} (missing credentials for node '{self._identifier}')")
        if host is not None and not str(host).strip():
            self._last_error = "missing node host"
            self._log_event("error", "node_config_invalid", reason=self._last_error)
            raise NodeConnectionFailure(f"{NODE_UNAVAILABLE} (node '{self._identifier}' has no host)")
        if port is not None and (not isinstance(port, int) or not 1 <= port <= 65535):
            self._last_error = "invalid node port"
            self._log_event("error", "node_config_invalid", reason=self._last_error)
            raise NodeConnectionFailure(f"{NODE_UNAVAILABLE} (node '{self._identifier}' has an invalid port)")

        if self._available and self.is_connected:
            self._logger.info(f"Node [{self._identifier}] already connected.")
            return self
        self._resumed = False
        if self._websocket and self._websocket.closed:
            self._available = False

        # If this node's reconnect scheduler is active, let it own retry timing
        # instead of allowing watchdogs and other callers to race it.
        if getattr(self, "_reconnecting", False):
            if asyncio.current_task() is not getattr(self, "_reconnect_task", None):
                return self
        if getattr(self, "_connecting", False):
            return self

        # All reconnect schedulers share this cooldown. Without it, the node's
        # reconnect loop, Listeners' watchdog, and callers can hammer a node
        # which is already returning HTTP 429.
        retry_after = max(0.0, getattr(self, "_retry_after", 0.0) - time.monotonic())
        if retry_after > 0:
            raise NodeConnectionFailure(
                f"Node '{self._identifier}' is in reconnect cooldown; "
                f"retry in {retry_after:.1f}s."
            )

        self._connecting = True
        try:
            try:
                old_websocket = getattr(self, "_websocket", None)
                if old_websocket is not None and not getattr(old_websocket, "closed", False):
                    try:
                        await old_websocket.close()
                    except Exception:
                        pass
                self._websocket = await self._session.ws_connect(
                    self._websocket_uri, headers=self._headers, heartbeat=self._heartbeat
                )
                self._connected_at = time.monotonic()
            except aiohttp.ClientConnectorError as e:
                self._retry_after = max(
                    getattr(self, "_retry_after", 0.0),
                    time.monotonic() + _node_retry_cooldown_seconds(e),
                )
                raise NodeConnectionFailure(
                    f"The connection to node '{self._identifier}' failed: {e}."
                )
            except aiohttp.WSServerHandshakeError as e:
                status = getattr(e, "status", None)
                if status == 429:
                    raise NodeConnectionFailure(
                        f"Node '{self._identifier}' is temporarily rate-limited (HTTP 429 Too Many Requests)."
                    )
                elif status in (401, 403):
                    raise NodeConnectionFailure(
                        f"{NODE_AUTH_FAILED} (HTTP {status} for node '{self._identifier}')."
                    )
                else:
                    raise NodeConnectionFailure(
                        f"Node '{self._identifier}' handshake failed: HTTP {status} ({self._websocket_uri})."
                    )
            except aiohttp.InvalidURL:
                raise NodeConnectionFailure(
                    f"The URI for node '{self._identifier}' is invalid."
                )

            self._available = True
            self._info = NodeInfo(await self.send(RequestMethod.GET, query="info"))

            # Start receiving only after connection setup succeeds. If setup
            # fails, a second _listen() task must not start a competing retry
            # scheduler for the same node.
            self._task = self._bot.loop.create_task(self._listen())
            self._connected_at = time.monotonic()
            self._retry_after = 0.0
            # Keep the node out of selection until _handle_payload receives
            # Lavalink's ready event and /stats confirms the REST API is healthy.
            self.is_healthy = False
            self.consecutive_probe_failures = 0

            self._logger.info(f"Node [{self._identifier}] is connected!")
            self._log_event("info", "node_connected", players=len(self._players))
        
        except BaseException as e:
            self._available = False
            self._connected_at = 0.0
            self._last_error = safe_error_detail(e)
            if isinstance(e, Exception):
                cooldown = _node_retry_cooldown_seconds(e)
                if cooldown:
                    self._retry_after = max(
                        getattr(self, "_retry_after", 0.0),
                        time.monotonic() + cooldown,
                    )
                    self.is_healthy = False
                    self._last_error_time = time.time()
            self._log_event(
                "warning", "node_connection_failed",
                error_kind=classify_node_error(e), detail=self._last_error,
            )

            websocket = getattr(self, "_websocket", None)
            if websocket is not None and not getattr(websocket, "closed", False):
                try:
                    await websocket.close()
                except Exception:
                    pass
            raise
        finally:
            self._connecting = False

        if self.players:
            await self.reconnect(force=True)

        return self

    async def disconnect(self, remove_from_pool: bool = False) -> None:
        """Disconnects a connected Lavalink node and removes it from the node pool.
           This also destroys any players connected to the node.
        """
        for player in self.players.copy().values():
            await player.teardown()
        
        await self._websocket.close()
        if remove_from_pool:
            del self._pool._nodes[self._identifier]
        self._available = False
        if self._task:
            self._task.cancel()
        if self._reconnect_task:
            self._reconnect_task.cancel()
        self._reconnecting = False
        self._last_error = "explicit disconnect"

        self._logger.info(f"Node [{self._identifier}] is disconnected!")
        self._log_event("info", "node_disconnected", reason="explicit disconnect")

    async def reconnect(self, *, force: bool = False) -> None:
        """Replay active playback after a node/WebSocket recovery.

        Player sessions, the current track and the queue are preserved. A
        failed replay is logged but never tears the player down: the queue
        stays available for the next recovery attempt or an explicit retry.

        ``force`` is used after a real socket reconnect. Passive health flaps
        must not replay a track that is already playing, or the song cuts.
        """
        if getattr(self, "_resumed", False):
            # Lavalink already restored the session; replaying would restart
            # the current song from its last position and sound like a break.
            self._last_replay_at = time.monotonic()
            self._log_event(
                "info", "playback_recovery",
                recovered=len(self._players), failed=0,
                preserved_tracks=0, skipped_reason="session_resumed",
            )
            return

        for _ in range(20):
            if self.is_connected and self.is_healthy:
                break
            await asyncio.sleep(0.5)

        recovered = 0
        failed = 0
        skipped = 0
        preserved_tracks = 0
        for player in self.players.copy().values():
            if (
                not force
                and getattr(player, "is_playing", False)
                and getattr(player, "_lavalink_connected", True)
            ):
                # Still receiving playerUpdate from Lavalink: do not touch it.
                skipped += 1
                continue
            try:
                if player._voice_state:
                    await player._dispatch_voice_update(player._voice_state)

                if player.current:
                    await player.play(
                        track=player.current,
                        start=min(player._last_position, player.current.length),
                    )
                    if player.is_paused:
                        await player.set_pause(True)
                recovered += 1
            except Exception as e:
                failed += 1
                preserved_tracks += (1 if player.current else 0) + int(
                    getattr(getattr(player, "queue", None), "count", 0) or 0
                )
                self._log_event(
                    "warning", "playback_recovery_failed",
                    guild=getattr(getattr(player, "guild", None), "id", "?"),
                    error_kind=classify_node_error(e),
                    detail=safe_error_detail(e),
                )
            await asyncio.sleep(0.5)

        self._last_replay_at = time.monotonic()
        self._log_event(
            "info", "playback_recovery",
            recovered=recovered, failed=failed, skipped=skipped,
            preserved_tracks=preserved_tracks,
        )

    async def build_track(
        self,
        identifier: str,
        requester: Member = None
    ) -> Track:
        """
        Builds a track using a valid track identifier

        You can also pass in a discord.py Context object to get a
        Context object on the track it builds.
        """

        data = await self.send(RequestMethod.GET, f"decodetrack?encodedTrack={identifier}")
        return Track(track_id=identifier, info=data, requester=requester)

    async def get_tracks(
        self,
        query: str,
        *,
        requester: Optional[Union[Member, User]] = None,
        search_type: SearchType = None
    ) -> Union[List[Track], Playlist]:
        """
        Fetches tracks from the node's REST api to parse into Lavalink.

        You can also pass in a discord.py Context object to get a
        Context object on any track you search.
        """
        if requester is None:
            requester = getattr(getattr(self, "bot", None), "user", None)

        if not search_type:
            search_type = Config().search_platform

        cache_key = query.strip().lower() if query else ""
        if cache_key:
            cached = NodePool._RESOLVER_CACHE.get(cache_key)
            if cached and (time.time() - cached.get("time", 0)) < 7200:
                c_type = cached.get("type")
                if c_type == "tracks" and cached.get("tracks"):
                    return [
                        Track(track_id=t["encoded"], info=t["info"], requester=requester)
                        for t in cached["tracks"]
                    ]
                elif c_type == "playlist" and cached.get("tracks"):
                    return Playlist(
                        playlist_info=cached.get("info", {}),
                        tracks=cached["tracks"],
                        requester=requester
                    )

        def _store_in_cache(resolved_val):
            if not cache_key or not resolved_val:
                return resolved_val
            try:
                if len(NodePool._RESOLVER_CACHE) > 500:
                    cutoff = time.time() - 7200
                    expired = [k for k, v in NodePool._RESOLVER_CACHE.items() if v.get("time", 0) < cutoff]
                    for k in expired:
                        NodePool._RESOLVER_CACHE.pop(k, None)
                    if len(NodePool._RESOLVER_CACHE) > 500:
                        for k in list(NodePool._RESOLVER_CACHE.keys())[:100]:
                            NodePool._RESOLVER_CACHE.pop(k, None)

                if isinstance(resolved_val, Playlist):
                    NodePool._RESOLVER_CACHE[cache_key] = {
                        "time": time.time(),
                        "type": "playlist",
                        "info": resolved_val.playlist_info,
                        "tracks": [{"encoded": t.track_id, "info": t.info} for t in resolved_val.tracks]
                    }
                elif isinstance(resolved_val, list):
                    NodePool._RESOLVER_CACHE[cache_key] = {
                        "time": time.time(),
                        "type": "tracks",
                        "tracks": [{"encoded": t.track_id, "info": t.info} for t in resolved_val]
                    }
            except Exception:
                pass
            return resolved_val

        from music_bot.services.spotify_service import SPOTIFY_URL_REGEX, SpotifyService
        is_spotify = bool(SPOTIFY_URL_REGEX.search(query)) if query else False
        if is_spotify:
            try:
                sp_match = SpotifyService.match_spotify_link(query)
                if sp_match:
                    query = SpotifyService.get_canonical_url(sp_match[0], sp_match[1])
            except Exception:
                pass

        if not URL_REGEX.match(query) and ':' not in query:
            query = f"{search_type}:{query}"

        response: dict[str, Any] = await self.send(RequestMethod.GET, f"loadtracks?identifier={quote(query)}")
        data = response.get("data")
        load_type = response.get("loadType")

        if not load_type:
            if is_spotify:
                return _store_in_cache(await self._resolve_spotify_tracks(query, requester=requester))
            raise TrackLoadError("There was an error while trying to load this track.")
        
        elif load_type == "empty":
            if is_spotify:
                return _store_in_cache(await self._resolve_spotify_tracks(query, requester=requester))
            # Multi-provider fallback: If primary provider returned empty results,
            # try alternative providers (YouTube Music ytmsearch, SoundCloud scsearch, Spotify spsearch)
            if not URL_REGEX.match(query):
                raw_query = query.split(":", 1)[1] if ":" in query else query
                current_prefix = query.split(":", 1)[0] if ":" in query else ""
                fallback_providers = ["ytmsearch", "scsearch", "spsearch"]
                for alt_provider in fallback_providers:
                    if alt_provider == current_prefix:
                        continue
                    try:
                        alt_query = f"{alt_provider}:{raw_query}"
                        alt_resp = await self.send(RequestMethod.GET, f"loadtracks?identifier={quote(alt_query)}")
                        alt_type = alt_resp.get("loadType")
                        alt_data = alt_resp.get("data")
                        if alt_type == "search" and alt_data:
                            return _store_in_cache([Track(track_id=track["encoded"], info=track["info"], requester=requester) for track in alt_data])
                        elif alt_type == "track" and alt_data:
                            return _store_in_cache([Track(track_id=alt_data["encoded"], info=alt_data["info"], requester=requester)])
                    except Exception:
                        continue
            return None

        elif load_type == "error":
            if is_spotify:
                return _store_in_cache(await self._resolve_spotify_tracks(query, requester=requester))

            # Multi-provider fallback: If YouTube/primary provider encounters a fault or rate-limit,
            # try alternative providers (SoundCloud scsearch, YouTube Music ytmsearch, Spotify spsearch)
            if not URL_REGEX.match(query):
                raw_query = query.split(":", 1)[1] if ":" in query else query
                current_prefix = query.split(":", 1)[0] if ":" in query else ""
                fallback_providers = ["scsearch", "ytmsearch", "spsearch"]
                for alt_provider in fallback_providers:
                    if alt_provider == current_prefix:
                        continue
                    try:
                        alt_query = f"{alt_provider}:{raw_query}"
                        alt_resp = await self.send(RequestMethod.GET, f"loadtracks?identifier={quote(alt_query)}")
                        alt_type = alt_resp.get("loadType")
                        alt_data = alt_resp.get("data")
                        if alt_type == "search" and alt_data:
                            return _store_in_cache([Track(track_id=track["encoded"], info=track["info"], requester=requester) for track in alt_data])
                        elif alt_type == "track" and alt_data:
                            return _store_in_cache([Track(track_id=alt_data["encoded"], info=alt_data["info"], requester=requester)])
                    except Exception:
                        continue

            self._last_error_time = time.time()
            err_msg = data.get('message', 'Failed to load track') if isinstance(data, dict) else 'Failed to load track'
            err_sev = data.get('severity', 'fault') if isinstance(data, dict) else 'fault'
            raise TrackLoadError(f"{err_msg} [{err_sev}]")

        elif load_type in ("playlist", "recommendations"):
            raw_tracks = data.get("tracks", []) if isinstance(data, dict) else []
            if not raw_tracks and is_spotify:
                return _store_in_cache(await self._resolve_spotify_tracks(query, requester=requester))
            return _store_in_cache(Playlist(playlist_info=data.get("info", {}), tracks=raw_tracks, requester=requester))

        elif load_type == "search":
            tracks = [Track(track_id=track["encoded"], info=track["info"], requester=requester) for track in data]
            # Smart Original Preference: If user didn't ask for a remix or DJ edit,
            # prioritize original official releases over amateur DJ bootlegs/remixes.
            clean_q = query.split(":", 1)[1] if ":" in query else query
            q_lower = clean_q.lower()
            wants_remix = any(k in q_lower for k in ("remix", "bootleg", "mashup", "slowed", "sped up", "reverb", "club mix")) or "dj " in q_lower or q_lower.startswith("dj")
            if not wants_remix and len(tracks) > 0:
                remix_keywords = ("remix", "dj ", "dj-", "(dj", "[dj", "bootleg", "mashup", "slowed", "sped up", "reverb", "bass boost", "club mix", "dance mix", "edit")
                def is_remix(t: Track) -> bool:
                    t_title = getattr(t, "title", "").lower()
                    t_author = getattr(t, "author", "").lower()
                    return any(rk in t_title or rk in t_author for rk in remix_keywords)

                originals = [t for t in tracks if not is_remix(t)]
                remixes = [t for t in tracks if is_remix(t)]
                if originals:
                    return _store_in_cache(originals + remixes)

                # If all primary results were DJ remixes, query YouTube Music for the original studio master
                if not URL_REGEX.match(query):
                    try:
                        ytm_query = f"ytmsearch:{clean_q}"
                        ytm_resp = await self.send(RequestMethod.GET, f"loadtracks?identifier={quote(ytm_query)}")
                        if ytm_resp.get("loadType") == "search" and ytm_resp.get("data"):
                            ytm_tracks = [Track(track_id=t["encoded"], info=t["info"], requester=requester) for t in ytm_resp["data"]]
                            ytm_originals = [t for t in ytm_tracks if not is_remix(t)]
                            if ytm_originals:
                                return _store_in_cache(ytm_originals + [t for t in ytm_tracks if is_remix(t)])
                    except Exception:
                        pass

            return _store_in_cache(tracks)

        elif load_type == "track":
            return _store_in_cache([Track(track_id=data["encoded"], info=data["info"], requester=requester)])
    
    async def _resolve_spotify_tracks(
        self,
        query: str,
        *,
        requester: Optional[Union[Member, User]] = None
    ) -> Union[List[Track], Playlist]:
        """Resolves Spotify track, album, or playlist metadata to playable Lavalink audio streams."""
        from music_bot.services.spotify_service import SpotifyService, SpotifyTrack, SpotifyCollection
        meta = await SpotifyService.resolve_url(query)
        if not meta:
            raise TrackLoadError("Could not resolve Spotify URL. The track, album, or playlist may be invalid, deleted, or private.")

        if isinstance(meta, SpotifyTrack):
            for prefix in ("ytsearch:", "scsearch:"):
                try:
                    q = f"{prefix}{meta.search_query}"
                    response = await self.send(RequestMethod.GET, f"loadtracks?identifier={quote(q)}")
                    ltype = response.get("loadType")
                    ldata = response.get("data")
                    cand = None
                    if ltype == "search" and ldata:
                        cand = Track(track_id=ldata[0]["encoded"], info=ldata[0]["info"], requester=requester)
                    elif ltype == "track" and ldata:
                        cand = Track(track_id=ldata["encoded"], info=ldata["info"], requester=requester)

                    if cand:
                        cand.title = meta.title
                        cand.author = meta.artist
                        cand.uri = meta.url or cand.uri
                        if meta.thumbnail_url:
                            cand.thumbnail = meta.thumbnail_url
                        if requester:
                            cand.requester = requester
                        return [cand]
                except Exception as e:
                    self._logger.debug(f"[SpotifyNodeResolver] {prefix} failed for '{meta.title}': {e}")
                    continue

            raise TrackLoadError(f"Could not find a playable audio stream for Spotify track '{meta.title}' by '{meta.artist}'.")

        elif isinstance(meta, SpotifyCollection):
            sem = asyncio.Semaphore(5)
            nodes_pool = [self] + [n for n in NodePool._nodes.values() if n != self and getattr(n, "is_connected", False) and getattr(n, "_available", False)]

            async def _resolve_one(sp_t: SpotifyTrack) -> Optional[Track]:
                async with sem:
                    for prefix in ("ytsearch:", "scsearch:"):
                        q = f"{prefix}{sp_t.search_query}"
                        for target_node in nodes_pool:
                            try:
                                response = await target_node.send(RequestMethod.GET, f"loadtracks?identifier={quote(q)}")
                                ltype = response.get("loadType")
                                ldata = response.get("data")
                                cand = None
                                if ltype == "search" and ldata:
                                    cand = Track(track_id=ldata[0]["encoded"], info=ldata[0]["info"], requester=requester)
                                elif ltype == "track" and ldata:
                                    cand = Track(track_id=ldata["encoded"], info=ldata["info"], requester=requester)

                                if cand:
                                    cand.title = sp_t.title
                                    cand.author = sp_t.artist
                                    cand.uri = sp_t.url or cand.uri
                                    if sp_t.thumbnail_url:
                                        cand.thumbnail = sp_t.thumbnail_url
                                    if requester:
                                        cand.requester = requester
                                    return cand
                            except Exception as err:
                                self._logger.debug(f"[SpotifyCollection] Error on node [{target_node._identifier}] for '{sp_t.title}': {err}")
                                continue

                    # Fallback to AudioResolver to locate direct stream URL across providers
                    try:
                        from music_bot.services.resolver_service import AudioResolver
                        res_list = await AudioResolver.search(sp_t.search_query, limit=1)
                        if res_list and res_list[0].get("url"):
                            direct_q = res_list[0]["url"]
                            for target_node in nodes_pool:
                                try:
                                    d_resp = await target_node.send(RequestMethod.GET, f"loadtracks?identifier={quote(direct_q)}")
                                    d_type = d_resp.get("loadType")
                                    d_data = d_resp.get("data")
                                    cand = None
                                    if d_type == "search" and d_data:
                                        cand = Track(track_id=d_data[0]["encoded"], info=d_data[0]["info"], requester=requester)
                                    elif d_type == "track" and d_data:
                                        cand = Track(track_id=d_data["encoded"], info=d_data["info"], requester=requester)
                                    if cand:
                                        cand.title = sp_t.title
                                        cand.author = sp_t.artist
                                        cand.uri = sp_t.url or cand.uri
                                        if sp_t.thumbnail_url:
                                            cand.thumbnail = sp_t.thumbnail_url
                                        if requester:
                                            cand.requester = requester
                                        return cand
                                except Exception:
                                    continue
                    except Exception:
                        pass

                    self._logger.warning(
                        f"[SpotifyCollection] Skipping unresolvable playlist track '{sp_t.title}' by '{sp_t.artist}' (ID: {sp_t.id}): no playable audio stream found."
                    )
                    return None

            tasks = [_resolve_one(t) for t in meta.tracks]
            results = await asyncio.gather(*tasks)
            resolved_tracks = [t for t in results if t is not None]

            if not resolved_tracks:
                raise TrackLoadError(f"Could not resolve any playable audio tracks for Spotify collection '{meta.title}'.")

            return Playlist.from_tracks(
                name=meta.title,
                tracks=resolved_tracks,
                uri=meta.url,
                thumbnail=meta.thumbnail_url,
                playlist_info={"name": meta.title, "selectedTrack": -1}
            )

        raise TrackLoadError(f"Unsupported Spotify item type for query: {query}")

    async def update_refresh_yt_access_token(self, token: YTToken) -> dict:
        if not self._available:
            raise NodeNotAvailable(f"The node '{self._identifier}' is unavailable.")
        
        uri: str = f"{self._rest_uri}/youtube"
        async with self._session.request(
            method="POST",
            url=uri,
            headers={"Authorization": self._password},
            json={"refreshToken": token.token}
        ) as resp:
            if resp.status >= 300:
                raise NodeException(f"Getting errors from Lavalink REST api")

class NodePool:
    """The base class for the node pool.
       This holds all the nodes that are to be used by the bot.
    """

    _nodes: Dict[str, Node] = {}

    def __repr__(self):
        return f"<Voicelink.NodePool node_count={self.node_count}>"

    @property
    def nodes(self) -> Dict[str, Node]:
        """Property which returns a dict with the node identifier and the Node object."""
        return self._nodes

    @property
    def node_count(self) -> Optional[Node]:
        return len(self._nodes.values())
    
    @staticmethod
    def _is_voice_quarantined(node) -> bool:
        """True while a node is barred after repeated voice WebSocket drops."""
        return float(getattr(node, "_voice_quarantine_until", 0.0) or 0.0) > time.time()

    @classmethod
    def get_best_node(cls, *, algorithm: NodeAlgorithm) -> Node:
        """Fetches the best node based on an NodeAlgorithm.
         This option is preferred if you want to choose the best node
         from a multi-node setup using either the node's latency
         or the node's voice region.
         Use NodeAlgorithm.BY_PING if you want to get the best node
         based on the node's latency.
         Use NodeAlgorithm.by_region if you want to get the best node
         based on the node's voice region. This method will only work
         if you set a voice region when you create a node.
         Use NodeAlgorithm.BY_PLAYERS if you want to get the best node
         based on how players it has. This method will return a node with
         the least amount of players
        """
        now = time.time()
        available_nodes = [
            node for node in cls._nodes.values()
            if getattr(node, "_available", False)
            and getattr(node, "is_connected", False)
            and getattr(node, "is_healthy", True)
            and not cls._is_voice_quarantined(node)
            and (
                not getattr(node, "_last_error_time", 0)
                or (now - node._last_error_time) > 60
            )
        ]

        if not available_nodes:
            raise NoNodesAvailable("There are no healthy, connected nodes available.")

        if algorithm == NodeAlgorithm.BY_PING:
            tested_nodes = {node: node.latency for node in available_nodes}
            return min(tested_nodes, key=tested_nodes.get)

        elif algorithm == NodeAlgorithm.BY_PLAYERS:
            tested_nodes = {node: len(node.players.keys()) for node in available_nodes}
            return min(tested_nodes, key=tested_nodes.get)

    @classmethod
    def has_available_node(cls, *, identifier: str = None) -> bool:
        nodes = [
            node for node in cls._nodes.values()
            if getattr(node, "_available", False)
            and getattr(node, "is_connected", False)
            and getattr(node, "is_healthy", True)
            and not cls._is_voice_quarantined(node)
        ]
        if identifier:
            nodes = [node for node in nodes if node._identifier == identifier]
        return len(nodes) > 0

    @classmethod
    def get_recovery_status(cls) -> str:
        """Return a coarse status used for accurate user-facing messages.

        Values: ``ready``, ``auth_failed``, ``reconnecting``, ``unavailable``.
        No credentials or hostnames are exposed by this helper.
        """
        nodes = list(cls._nodes.values())
        if cls.has_available_node():
            return "ready"
        if any(classify_node_error(getattr(n, "_last_error", "")) == "auth" for n in nodes):
            return "auth_failed"
        now = time.monotonic()
        if any(
            getattr(n, "_reconnecting", False)
            or getattr(n, "_connecting", False)
            or getattr(n, "_retry_after", 0.0) > now
            for n in nodes
        ):
            return "reconnecting"
        return "unavailable"

    @classmethod
    def get_node(cls, *, identifier: str = None) -> Node:
        """Fetches a node from the node pool using it's identifier.
           If no identifier is provided, it will choose a node at random.
        """

        now = time.time()
        available_nodes = {
            node
            for node in cls._nodes.values()
            if getattr(node, "_available", False)
            and getattr(node, "is_connected", False)
            and getattr(node, "is_healthy", True)
            and not cls._is_voice_quarantined(node)
            and (
                not getattr(node, "_last_error_time", 0)
                or (now - node._last_error_time) > 60
            )
        }

        if identifier:
            available_nodes = {
                node for node in available_nodes
                if node._identifier == identifier
            }

        # Never fall back to a merely-open WebSocket: unhealthy nodes must not
        # receive new searches or players while their REST endpoint is failing.
        if not available_nodes:
            raise NoNodesAvailable("There are no healthy, connected nodes available.")

        def node_score(n):
            local_p = len(n.players.keys())
            lat = getattr(n, "latency_ms", 50.0) or 50.0
            if not getattr(n, "is_healthy", True):
                lat += 10000.0
            if getattr(n, "_last_error_time", 0) and (now - n._last_error_time) < 120:
                lat += 50000.0
            if str(getattr(n, "_host", "")).endswith(".onrender.com"):
                lat += 100000.0
            if (now - float(getattr(n, "_last_voice_drop_ts", 0.0) or 0.0)) < 120.0:
                lat += min(int(getattr(n, "_voice_drop_events", 0) or 0), 10) * 5000.0
            return (local_p * 40) + lat

        return min(available_nodes, key=node_score)

    _sentinel_task: Optional[asyncio.Task] = None
    _RESOLVER_CACHE: Dict[str, Any] = {}

    @classmethod
    def get_nodes_telemetry(cls) -> list:
        """Returns structured health telemetry across all cluster nodes."""
        telemetry = []
        for n in cls._nodes.values():
            telemetry.append({
                "identifier": n._identifier,
                "host": n._host,
                "is_connected": n.is_connected,
                "is_healthy": getattr(n, "is_healthy", True),
                "latency_ms": getattr(n, "latency_ms", 0.0),
                "server_players": getattr(n, "server_players", 0),
                "local_players": len(n.players.keys()),
                "last_probe_time": getattr(n, "last_probe_time", 0.0)
            })
        return telemetry

    @classmethod
    async def probe_node_health(cls, node: Node) -> bool:
        """Pings /v4/stats on a node, measuring real HTTP latency and health."""
        if (
            not node
            or not getattr(node, "_available", False)
            or not node.is_connected
        ):
            return False
        if cls._is_voice_quarantined(node):
            return False
        start_t = time.monotonic()
        try:
            resp = await node.send(RequestMethod.GET, "stats")
            if not isinstance(resp, dict):
                raise ValueError("Lavalink stats probe returned an invalid response.")
            latency = round((time.monotonic() - start_t) * 1000.0, 1)
            node.latency_ms = latency
            node.server_players = resp.get("players", 0) if isinstance(resp, dict) else 0
            node.is_healthy = True
            node.consecutive_probe_failures = 0
            node.last_probe_time = time.time()
            node._last_error_time = 0.0
            node._retry_after = 0.0
            if (time.time() - float(getattr(node, "_last_voice_drop_ts", 0.0) or 0.0)) > 300.0:
                node._voice_drop_events = 0
            return True
        except Exception:
            node.consecutive_probe_failures = getattr(node, "consecutive_probe_failures", 0) + 1
            node.is_healthy = False
            node.latency_ms = 9999.0
            node._last_error_time = time.time()
            return False

    @classmethod
    async def run_sentinel_cycle(cls):
        """Runs a health cycle across all cluster nodes and migrates players away from degraded nodes."""
        for node in list(cls._nodes.values()):
            if node.is_connected:
                await cls.probe_node_health(node)

        # Hot-failover: check if any active playing session is on a degraded or unhealthy node
        for node in list(cls._nodes.values()):
            if not getattr(node, "is_healthy", True) or getattr(node, "latency_ms", 0) > 2500:
                for guild_id, player in list(node._players.items()):
                    if player and getattr(player, "is_playing", False):
                        healthy_nodes = [
                            n for n in cls._nodes.values()
                            if getattr(n, "_available", False)
                            and getattr(n, "is_healthy", True)
                            and not cls._is_voice_quarantined(n)
                            and n.is_connected
                            and n != node
                        ]
                        if healthy_nodes:
                            best = min(
                                healthy_nodes,
                                key=lambda x: (
                                    getattr(x, "latency_ms", 9999)
                                    + min(int(getattr(x, "_voice_drop_events", 0) or 0), 10) * 5000
                                ),
                            )
                            try:
                                await player.change_node(best._identifier)
                            except Exception:
                                pass

    @classmethod
    def start_sentinel_watchdog(cls, bot: Client):
        """Starts background sentinel health probe watchdog."""
        if cls._sentinel_task and not cls._sentinel_task.done():
            return
        loop = getattr(bot, "loop", None)
        if loop and getattr(loop, "is_running", lambda: False)():
            async def _watchdog_loop():
                while not bot.is_closed():
                    try:
                        await cls.run_sentinel_cycle()
                    except Exception:
                        pass
                    await asyncio.sleep(20)
            cls._sentinel_task = loop.create_task(_watchdog_loop())

    @classmethod
    async def create_node(
        cls,
        *,
        bot: Client,
        host: str,
        port: str,
        password: str,
        identifier: str,
        secure: bool = False,
        heartbeat: int = 30,
        yt_ratelimit: dict = None,
        session: Optional[aiohttp.ClientSession] = None,
        resume_key: Optional[str] = None,
        logger: Optional[logging.Logger] = None
    ) -> Node:
        """Creates a Node object to be then added into the node pool.
        """
        if identifier in cls._nodes.keys():
            existing = cls._nodes[identifier]
            if not existing.is_connected:
                await existing.connect()
            return existing
        
        if not logger:
            logger = logging.getLogger("musicmaid")
            
        node = Node(
            pool=cls, bot=bot, host=host, port=port, password=password,
            identifier=identifier, secure=secure, heartbeat=heartbeat, yt_ratelimit=yt_ratelimit,
            session=session, resume_key=resume_key, logger=logger
        )

        # Register before the handshake so concurrent callers reuse this node
        # instead of creating a second socket for the same identifier.
        cls._nodes[node._identifier] = node
        try:
            await node.connect()
        except BaseException:
            # Keep rejected-credential nodes registered so the pool can report
            # an accurate auth-failed status instead of a generic outage.
            auth_failure = classify_node_error(getattr(node, "_last_error", "")) == "auth"
            if not node.is_connected and not getattr(node, "_reconnecting", False) and not auth_failure:
                cls._nodes.pop(node._identifier, None)
            raise
        return node