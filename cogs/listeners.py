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

import os
import asyncio
import time
import inspect
import re
import unicodedata
from difflib import SequenceMatcher
from typing import Optional
import discord
import voicelink
import function as func

from discord.ext import commands

from voicelink import MongoDBHandler, Config
from voicelink.utils import TempCtx
from voicelink.node_status import (
    NODE_RECOVERED,
    classify_node_error,
    pending_playback,
    safe_error_detail,
)


_RECOVERY_NOISE_WORDS = {
    "official", "video", "audio", "lyrics", "lyric", "music", "hd", "hq",
    "remastered", "remaster", "version", "full", "song", "feat", "featuring",
    "ft", "with",
}


def _recovery_text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    normalized = unicodedata.normalize("NFKC", value.casefold())
    return " ".join(re.findall(r"[^\W_]+", normalized, flags=re.UNICODE))


def _recovery_tokens(value: object) -> set[str]:
    return {
        token
        for token in _recovery_text(value).split()
        if token not in _RECOVERY_NOISE_WORDS
    }


def _fuzzy_token_match(requested: str, candidate: str) -> bool:
    if requested == candidate:
        return True
    shorter = min(len(requested), len(candidate))
    longer = max(len(requested), len(candidate))
    if not shorter or shorter / longer < 0.75:
        return False
    return SequenceMatcher(None, requested, candidate).ratio() >= 0.82


def _recovery_title_match(candidate_title: object, requested_title: object) -> float:
    """Score title relevance so a failed song is not replaced by an unrelated hit."""
    candidate = _recovery_text(candidate_title)
    requested = _recovery_text(requested_title)
    if not candidate or not requested:
        return 0.0

    candidate_tokens = _recovery_tokens(candidate_title)
    requested_tokens = _recovery_tokens(requested_title)
    if not requested_tokens:
        padded_candidate = f" {candidate} "
        padded_requested = f" {requested} "
        return float(padded_requested in padded_candidate or padded_candidate in padded_requested)

    matched_tokens = sum(
        any(_fuzzy_token_match(token, candidate_token) for candidate_token in candidate_tokens)
        for token in requested_tokens
    )
    requested_score = matched_tokens / len(requested_tokens)
    candidate_is_contained = bool(candidate_tokens) and candidate_tokens.issubset(requested_tokens)
    return max(requested_score, float(candidate_is_contained))


def _select_recovery_track(raw_tracks: object, requested_title: object):
    """Return the best relevant result, or None instead of playing a wrong song."""
    if not raw_tracks:
        return None
    if isinstance(raw_tracks, list):
        candidates = raw_tracks
    elif hasattr(raw_tracks, "tracks"):
        candidates = list(getattr(raw_tracks, "tracks") or [])
    else:
        candidates = [raw_tracks]

    ranked = [
        (_recovery_title_match(getattr(candidate, "title", ""), requested_title), index, candidate)
        for index, candidate in enumerate(candidates)
        if candidate
    ]
    if not ranked:
        return None

    score, _, selected = max(ranked, key=lambda item: (item[0], -item[1]))
    return selected if score >= 0.55 else None


async def _announce_now_playing(player, track) -> None:
    """Post/update one now-playing line, but only for tracks that actually play.

    Dead YouTube tracks are skipped within ~1s of starting, so announcing on the
    raw track-start event floods the channel with "Now Playing" messages for
    songs nobody hears. Wait briefly, re-check the player, and edit a single
    message instead of sending a new one per track.
    """
    try:
        await asyncio.sleep(2.0)
        if getattr(player, "current", None) is not track or not getattr(player, "is_playing", False):
            return
        from utils.emojis import get_emoji
        clean_uri = f"<{track.uri}>" if getattr(track, "uri", None) else ""
        content = (
            f"{get_emoji('musicbeat')} **Now Playing:** [{track.title}]({clean_uri}) "
            f"— **{track.author}** (`{track.formatted_length}`)"
        )
        message = getattr(player, "_now_playing_message", None)
        if message is not None:
            try:
                await message.edit(content=content)
                return
            except Exception:
                player._now_playing_message = None
        player._now_playing_message = await player.context.send(content)
    except asyncio.CancelledError:
        raise
    except Exception:
        pass


class Listeners(commands.Cog):
    """Music Cog."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.voicelink = voicelink.NodePool()
        # Track objects may reject ad-hoc attributes; track recovery attempts externally.
        self._recovery_attempted: set[int] = set()
        # TrackEnd(loadFailed) and TrackException can describe the same failed Lavalink track.
        # Claim each guild/track pair once so recovery and queue advancement cannot race.
        self._failed_track_event_claims: dict[tuple[int, int], float] = {}
        # Prevent repeated stuck events from restarting the same source track forever.
        self._stuck_recovery_attempted: dict[tuple[int, str], float] = {}
        self._jumpin_cooldowns: dict[tuple[int, int], float] = {}
        # Authentication failures are configuration errors. Suppress repeated
        # reconnect attempts until the process restarts with corrected credentials.
        self._node_auth_failures: set[str] = set()
        self._node_connecting: set[str] = set()
        self._node_retry_after: dict[str, float] = {}
        self._node_health_state: dict[str, bool] = {}
        self._node_recovery_notified_at: dict[str, float] = {}
        self._last_render_keepalive: float = 0.0
        self._last_session_save: float = 0.0

        bot.loop.create_task(self.start_nodes())
        bot.loop.create_task(self.restore_last_session_players())
        bot.loop.create_task(self.self_healing_watchdog())

    def _claim_failed_track_event(self, player, track) -> bool:
        """Return True for the first failure event observed for a guild/track pair."""
        if track is None:
            return True
        guild_id = getattr(getattr(player, "guild", None), "id", None)
        if guild_id is None:
            return True

        now = time.monotonic()
        claims = self._failed_track_event_claims
        if len(claims) >= 1024:
            cutoff = now - 300.0
            self._failed_track_event_claims = {
                key: claimed_at for key, claimed_at in claims.items()
                if claimed_at >= cutoff
            }
            claims = self._failed_track_event_claims
            if len(claims) >= 2048:
                claims.clear()

        key = (int(guild_id), id(track))
        if key in claims:
            return False
        claims[key] = now
        return True

    async def ensure_nodes_connected(self) -> None:
        """Immediately verifies and connects all configured nodes."""
        for n in Config().nodes.values():
            ident = n.get("identifier")
            if ident in self._node_auth_failures:
                continue
            if ident in self._node_connecting or time.time() < self._node_retry_after.get(ident, 0.0):
                continue
            node = self.voicelink._nodes.get(ident)
            if node and (
                node.is_connected
                or getattr(node, "_connecting", False)
                or getattr(node, "_reconnecting", False)
            ):
                continue
            func.logger.info(
                f"[Lavalink] event=reconnection_started node={ident} reason=preflight_check"
            )
            self.bot.loop.create_task(self._connect_node(n))

    async def self_healing_watchdog(self) -> None:
        """Periodic background self-healing monitor for audio nodes and stalled queues."""
        await self.bot.wait_until_ready()
        await asyncio.sleep(10)
        while not self.bot.is_closed():
            try:
                # 1. Self-healing stalled queue unfreezer
                for guild in self.bot.guilds:
                    player: voicelink.Player = getattr(guild, "voice_client", None)
                    if player and hasattr(player, "queue") and hasattr(player, "do_next"):
                        voice_channel = getattr(getattr(guild, "me", None), "voice", None)
                        discord_connected = bool(getattr(voice_channel, "channel", None))
                        lavalink_connected = bool(getattr(player, "_lavalink_connected", getattr(player, "_is_connected", False)))
                        if not discord_connected:
                            continue
                        if getattr(player, "current", None) is not None and not lavalink_connected:
                            # A current track that lost voice output is handled by
                            # voice recovery; do not also restart it from here.
                            continue
                        if time.time() < float(getattr(player, "_stream_circuit_open_until", 0.0) or 0.0):
                            continue
                        if not player.is_playing and getattr(player, "current", None) is None and not player.queue.is_empty:
                            func.logger.info(f"[Watchdog] Detected stalled queue ({player.queue.count} tracks) in guild {guild.id}. Resuming playback automatically...")
                            player._track_is_stuck = False
                            player._paused = False
                            await player.do_next()

                # 2. Reconnection watchdog for disconnected nodes and missing configured nodes
                cfg_nodes = Config().nodes
                for ident, conf in cfg_nodes.items():
                    if ident in self._node_auth_failures:
                        continue
                    node = self.voicelink._nodes.get(ident)
                    if not node or not node.is_connected:
                        if node and (getattr(node, "_connecting", False) or getattr(node, "_reconnecting", False)):
                            continue
                        if node and getattr(node, "_websocket", None) and not node._websocket.closed:
                            continue
                        self.bot.loop.create_task(self._connect_node(conf))

                # Also reconnect any orphaned node in _nodes
                for node in list(self.voicelink._nodes.values()):
                    if (node._identifier not in self._node_auth_failures
                            and not node.is_connected
                            and not getattr(node, "_connecting", False)
                            and not getattr(node, "_reconnecting", False)
                            and getattr(node, "_websocket", None)
                            and node._websocket.closed):
                        func.logger.info(f"[Watchdog] Attempting reconnection for offline node [{node._identifier}]...")
                        conf = cfg_nodes.get(node._identifier)
                        if conf:
                            self.bot.loop.create_task(self._connect_node(conf))
                        else:
                            self.bot.loop.create_task(self._connect_orphaned_node(node))

                # 2b. Recovery transition: a node that was down is healthy again.
                for ident, node in list(self.voicelink._nodes.items()):
                    healthy = bool(node.is_connected and getattr(node, "is_healthy", False))
                    was_healthy = self._node_health_state.get(ident)
                    self._node_health_state[ident] = healthy
                    # A cold start can become healthy before the first watchdog
                    # tick; still drain requests saved during that window.
                    recovering = was_healthy is False or (
                        was_healthy is None and pending_playback.size() > 0
                    )
                    if healthy and recovering:
                        func.logger.info(f"[Lavalink] event=node_recovered node={ident}")
                        self.bot.loop.create_task(self._on_node_recovered(node))

                # 2c. Accurate voice-channel status while audio recovers.
                for guild in self.bot.guilds:
                    player = getattr(guild, "voice_client", None)
                    if player and getattr(player, "channel", None) and getattr(player, "current", None):
                        node = getattr(player, "node", None)
                        degrading = (
                            node is None
                            or not getattr(node, "is_healthy", True)
                            or getattr(player, "_lavalink_connected", True) is False
                        )
                        if degrading and not getattr(player, "_recovery_status_set", False):
                            player._recovery_status_set = True
                            self.bot.loop.create_task(
                                self._set_voice_status(player, "⚠️ Recovering audio…")
                            )
                        elif not degrading and getattr(player, "_recovery_status_set", False):
                            player._recovery_status_set = False
                            self.bot.loop.create_task(self._set_voice_status(player, ""))

                # 3. Adaptive Render keep-alive: 60s while music plays, 150s idle.
                now_ts = time.time()
                active_voice = any(
                    bool(getattr(getattr(g, "voice_client", None), "is_playing", False))
                    for g in self.bot.guilds
                )
                keepalive_interval = 60.0 if active_voice else 150.0
                if now_ts - getattr(self, "_last_render_keepalive", 0.0) >= keepalive_interval:
                    self._last_render_keepalive = now_ts
                    self.bot.loop.create_task(self._ping_render_nodes(cfg_nodes))

                # 4. Persist active 24/7 sessions for restart auto-resume
                if now_ts - getattr(self, "_last_session_save", 0.0) >= 60:
                    self._last_session_save = now_ts
                    self.save_last_session_players()
            except Exception as e:
                func.logger.debug(f"[Watchdog] Monitor check error: {e}")

            await asyncio.sleep(15)

    async def _set_voice_status(self, player, text: str) -> None:
        """Safely update a voice channel's status text."""
        try:
            import discord
            route = discord.http.Route("PUT", f"/channels/{player.channel.id}/voice-status")
            await self.bot.http.request(route, json={"status": text})
        except Exception:
            pass

    def _schedule_session_snapshot(self) -> None:
        """Throttled snapshot of the active session for later recall."""
        now = time.time()
        if now - float(getattr(self, "_last_track_snapshot_ts", 0.0) or 0.0) < 2.0:
            return
        self._last_track_snapshot_ts = now
        try:
            self.bot.loop.create_task(
                asyncio.to_thread(self.save_last_session_players, prune_when_empty=False)
            )
        except Exception as exc:
            func.logger.debug(f"[SessionSnapshot] Failed to schedule snapshot: {exc}")

    async def _ping_render_nodes(self, cfg_nodes: dict) -> None:
        """Keep Render-hosted Lavalink nodes warm to prevent free-tier cold-start timeouts."""
        import aiohttp
        render_hosts = [
            conf for conf in (cfg_nodes or {}).values()
            if str(conf.get("host", "")).endswith(".onrender.com")
        ]
        if not render_hosts:
            return
        timeout = aiohttp.ClientTimeout(total=5)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for conf in render_hosts:
                scheme = "https" if conf.get("secure", True) else "http"
                url = f"{scheme}://{conf['host']}/version"
                try:
                    async with session.get(url, headers={"Authorization": str(conf.get("password", ""))}) as resp:
                        func.logger.debug(f"[KeepAlive] Pinged {conf.get('identifier', conf['host'])} -> HTTP {resp.status}")
                except Exception as exc:
                    func.logger.debug(f"[KeepAlive] Ping skipped for {conf.get('identifier', conf['host'])}: {exc}")
        
    async def _connect_orphaned_node(self, node) -> None:
        """Reconnect an existing node without leaking an unhandled task exception."""
        ident = getattr(node, "_identifier", "LAVALINK")
        try:
            await node.connect()
        except Exception as e:
            func.logger.warning(
                f"[Lavalink] event=reconnection_failed node={ident} "
                f"reason=orphan detail={safe_error_detail(e)}"
            )
            error_text = str(e).lower()
            if "429" in error_text or "rate-limited" in error_text or "too many requests" in error_text:
                self._node_retry_after[ident] = time.time() + 120.0

    async def _on_node_recovered(self, node) -> None:
        """Restore playback and replay ``/play`` requests held during an outage."""
        ident = getattr(node, "_identifier", "LAVALINK")
        try:
            # Node.connect() already replays after a real socket recovery.
            # A mere /stats health flap must never restart a healthy song.
            players = list(getattr(node, "_players", {}).values())
            needs_replay = any(
                player is not None and (
                    not getattr(player, "is_playing", False)
                    or not getattr(player, "_lavalink_connected", True)
                )
                for player in players
            )
            if needs_replay and time.monotonic() - getattr(node, "_last_replay_at", 0.0) > 60.0:
                await node.reconnect()

            from voicelink.utils import dispatch_message, format_to_ms

            notified = getattr(self, "_node_recovery_notified_at", None)
            if notified is None:
                notified = self._node_recovery_notified_at = {}

            guild_ids = {int(g) for g in pending_playback.guild_ids()}
            guild_ids.update(int(g) for g in getattr(node, "_players", {}))
            for guild_id in guild_ids:
                player = getattr(node, "_players", {}).get(guild_id)
                if player is None:
                    guild = self.bot.get_guild(guild_id)
                    player = getattr(guild, "voice_client", None) if guild else None
                if player is None or getattr(player, "node", None) is not node:
                    continue

                context = getattr(player, "context", None)
                now = time.monotonic()
                if (
                    context is not None
                    and now - notified.get(ident, 0.0) > 120.0
                ):
                    notified[ident] = now
                    try:
                        await dispatch_message(context, NODE_RECOVERED)
                    except Exception:
                        pass

                # drain() removes entries first, so a retry cannot enqueue twice.
                for entry in pending_playback.drain(guild_id):
                    try:
                        guild = self.bot.get_guild(guild_id)
                        requester = guild.get_member(entry.requester_id) if guild else None
                        tracks = await player.get_tracks(entry.query, requester=requester)
                        if not tracks:
                            continue
                        if hasattr(tracks, "tracks"):
                            tracks = tracks.tracks
                        await player.add_track(
                            tracks[0],
                            start_time=format_to_ms(entry.start),
                            end_time=format_to_ms(entry.end),
                        )
                        if not player.is_playing and not player.current:
                            await player.do_next()
                    except Exception as exc:
                        func.logger.warning(
                            f"[Recovery] Could not restore queued request in guild "
                            f"{guild_id}: {safe_error_detail(exc)}"
                        )
            func.logger.info(
                f"[Lavalink] event=playback_recovery node={ident} "
                f"pending={pending_playback.size()}"
            )
        except Exception as exc:
            func.logger.warning(
                f"[Lavalink] event=playback_recovery_failed node={ident} "
                f"detail={safe_error_detail(exc)}"
            )

    async def _connect_node(self, n: dict) -> None:
        ident = n.get("identifier", "LAVALINK")
        existing = self.voicelink._nodes.get(ident)
        if existing and existing.is_connected:
            return
        if ident in self._node_auth_failures or ident in self._node_connecting:
            return
        if time.time() < self._node_retry_after.get(ident, 0.0):
            return

        self._node_connecting.add(ident)
        func.logger.info(f"[Lavalink] event=reconnection_started node={ident} reason=watchdog")
        for attempt in range(1, 11):
            try:
                await self.voicelink.create_node(bot=self.bot, **n)
                connected_node = self.voicelink._nodes.get(ident)
                if connected_node is not None and connected_node.is_connected:
                    self._node_health_state[ident] = True
                    func.logger.info(
                        f"[Lavalink] event=node_connected node={ident} attempt={attempt}"
                    )
                else:
                    func.logger.debug(f'Node [{ident}] connection already in progress.')
                break
            except Exception as e:
                error_text = str(e).lower()
                error_kind = classify_node_error(e)
                detail = safe_error_detail(e)
                # Authentication failures are configuration errors, not transient outages.
                # Stop retrying immediately so a bad password cannot hammer the node.
                if error_kind == "auth":
                    self._node_auth_failures.add(ident)
                    self._node_health_state[ident] = False
                    func.logger.error(
                        f"[Lavalink] event=authentication_failed node={ident} "
                        f"attempt={attempt} detail=credentials rejected; "
                        "retries disabled for this process"
                    )
                    break
                if "429" in error_text or "rate-limited" in error_text:
                    func.logger.warning(f"Node [{ident}] is temporarily rate-limited (429). Retries backed off.")
                    self._node_retry_after[ident] = time.time() + 120
                    break
                if (
                    any(marker in error_text for marker in ("http 500", "http 502", "http 503", "http 504"))
                    or "proxy error" in error_text
                    or ("upstream" in error_text and "error" in error_text)
                ):
                    self._node_retry_after[ident] = time.time() + 120
                    func.logger.warning(f"Node [{ident}] upstream returned a server error; backing off retries for 2m: {detail}")
                    break
                if "http 404" in error_text or "handshake failed: http 404" in error_text:
                    self._node_retry_after[ident] = time.time() + 300
                    func.logger.warning(f"Node [{ident}] returned HTTP 404 on handshake; backing off retries for 5m. {detail}")
                    break
                if any(marker in error_text for marker in (
                    "http 500", "http 502", "http 503", "http 504",
                    "proxy error", "upstream", "bad gateway", "service unavailable",
                    "gateway timeout",
                )):
                    self._node_retry_after[ident] = time.time() + 60
                    func.logger.warning(
                        f"Node [{ident}] upstream returned a server error; "
                        "backing off retries for 60s."
                    )
                    break
                if any(marker in error_text for marker in (
                    "connection refused", "connection failed", "cannot connect",
                )):
                    self._node_retry_after[ident] = time.time() + 30
                    func.logger.warning(
                        f"Node [{ident}] is unreachable; backing off retries for 30s."
                    )
                    break
                if attempt >= 10:
                    func.logger.warning(
                        f"[Lavalink] event=reconnection_failed node={ident} "
                        f"attempt={attempt} kind={error_kind} detail={detail}"
                    )
                else:
                    await asyncio.sleep(0.5)
        self._node_connecting.discard(ident)

    async def start_nodes(self) -> None:
        """Connect and initiate all nodes concurrently with retries after bot is ready."""
        await self.bot.wait_until_ready()
        for n in Config().nodes.values():
            self.bot.loop.create_task(self._connect_node(n))
        try:
            from voicelink.pool import NodePool
            NodePool.start_sentinel_watchdog(self.bot)
        except Exception as e:
            func.logger.debug(f"[Sentinel] Watchdog init error: {e}")

    def save_last_session_players(self) -> None:
        """Persist active players so 24/7 sessions can auto-resume after restart."""
        try:
            import json
            player_data = []
            for _, node in voicelink.NodePool._nodes.items():
                for _, player in node._players.copy().items():
                    try:
                        if not player or not getattr(player, "guild", None) or not getattr(player, "channel", None):
                            continue
                        if not player.is_247 and not player.is_playing and player.queue.is_empty:
                            continue
                        player_data.append(player.data)
                    except Exception:
                        continue

            if not player_data:
                if os.path.exists(Config.LAST_SESSION_FILE_DIR):
                    os.remove(Config.LAST_SESSION_FILE_DIR)
                return

            tmp_path = f"{Config.LAST_SESSION_FILE_DIR}.tmp"
            with open(tmp_path, "w", encoding="utf8") as f:
                json.dump(player_data, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, Config.LAST_SESSION_FILE_DIR)
        except Exception as e:
            func.logger.debug(f"[24/7 Resume] Failed to save session snapshot: {e}")

    def recall_last_session(self, player: voicelink.Player) -> Optional[dict]:
        """
        Recall the last track from the saved session (last-session.json).
        Returns a dict with track info, or None if no saved session.
        Used by the JumpInView "Resume Last" button.
        """
        try:
            import json
            from cogs.listeners import Config
            if not os.path.exists(Config.LAST_SESSION_FILE_DIR):
                return None
            players = func.open_json(Config.LAST_SESSION_FILE_DIR)
            if not players:
                return None
            # Return the first (most recent) player's active track
            first = players[0]
            queue = first.get("queue", {})
            tracks = queue.get("tracks", [])
            if not tracks:
                return None
            # Return the currently playing track (first in queue)
            current = first.get("current", {})
            if current:
                return current
            # Fall back to the most recent track in the queue
            return tracks[0]
        except Exception:
            return None

    async def restore_last_session_players(self) -> None:
        """Re-establish connections for players from the last session."""
        await self.bot.wait_until_ready()
        # Give Lavalink nodes a moment to connect after startup.
        for _ in range(30):
            if any(getattr(n, "is_connected", False) for n in self.voicelink._nodes.values()):
                break
            await asyncio.sleep(2)
        players = func.open_json(Config.LAST_SESSION_FILE_DIR)
        if not players:
            return

        restored = 0
        for data in players:
            channel_id = data.get("channel_id")
            try:
                if not channel_id:
                    continue

                channel = self.bot.get_channel(channel_id)
                if not channel:
                    continue

                # Get the guild settings
                settings = await MongoDBHandler.get_settings(channel.guild.id)

                # Persisted 24/7 state takes precedence for restart auto-resume.
                if data.get("is_247"):
                    settings["24/7"] = True
                    settings["is_247"] = True
                if data.get("idle_radio_preset"):
                    settings["idle_radio_preset"] = data.get("idle_radio_preset")

                is_247 = bool(settings.get("24/7", False) or settings.get("is_247", False))
                queue_tracks = data.get("queue", {}).get("tracks", [])
                can_resume = is_247 or any(
                    (not m.bot or not m.voice.self_deaf) for m in getattr(channel, "members", [])
                )
                if not can_resume:
                    continue

                dj_member = channel.guild.get_member(data.get("dj"))
                requester_ctx = TempCtx(dj_member, channel) if dj_member else None

                # Avoid duplicate reconnect if a player already exists.
                existing: voicelink.Player = channel.guild.voice_client
                if existing and existing.channel and existing.channel.id != channel.id and not is_247:
                    continue

                if existing and existing.channel and existing.channel.id == channel.id:
                    player = existing
                else:
                    # Connect to the channel and initialize the player.
                    player: voicelink.Player = await channel.connect(
                        cls=voicelink.Player(self.bot, channel, requester_ctx, settings)
                    )

                if dj_member:
                    player.dj = dj_member

                # Restore the queue.
                queue_data = data.get("queue", {})
                if not player.queue._queue:
                    for track_data in queue_tracks:
                        track_id = track_data.get("track_id")
                        if not track_id:
                            continue

                        decoded_track = voicelink.Track.decode(track_id)
                        requester = channel.guild.get_member(track_data.get("requester_id"))
                        track = voicelink.Track(track_id=track_id, info=decoded_track, requester=requester)
                        player.queue._queue.append(track)
                    
                    # Restore queue settings.
                    player.queue._position = max(-1, queue_data.get("position", 0) - 1)
                    repeat_mode = queue_data.get("repeat_mode", "OFF")
                    try:
                        loop_mode = voicelink.LoopType[repeat_mode]
                    except KeyError:
                        loop_mode = voicelink.LoopType.OFF
                    player.queue._repeat.set_mode(loop_mode)
                    player.queue._repeat_position = queue_data.get("repeat_position")

                # Restore player settings
                player.settings['autoplay'] = data.get('autoplay', False)
                if "volume" in data:
                    try:
                        await player.set_volume(max(0, min(150, int(data.get("volume", 100)))))
                    except Exception:
                        pass

                # 24/7 auto-resume: rejoin VC and resume/start idle radio after restart.
                if not player.is_playing:
                    current_track_id = data.get("current_track_id")
                    if current_track_id and not player.queue._queue:
                        try:
                            decoded_track = voicelink.Track.decode(current_track_id)
                            requester = channel.guild.get_member(data.get("dj"))
                            player.queue._queue.append(voicelink.Track(track_id=current_track_id, info=decoded_track, requester=requester))
                            player.queue._position = -1
                        except Exception:
                            pass

                    if not player.queue.is_empty:
                        await player.do_next()

                        if is_paused := data.get("is_paused"):
                            await player.set_pause(is_paused, self.bot.user)
                        
                        if position := data.get("position"):
                            try:
                                await player.seek(int(position), self.bot.user)
                            except Exception:
                                pass
                    elif is_247 and hasattr(player, "_play_idle_radio"):
                        await player._play_idle_radio()

                restored += 1
                func.logger.info(f"[24/7 Resume] Restored player for guild {channel.guild.id} in #{channel.name} (247={is_247}, queue={len(queue_tracks)}).")
                await asyncio.sleep(2)

            except Exception as e:
                func.logger.error(f"Error encountered while restoring a player for channel ID {channel_id}.", exc_info=e)

        if restored:
            func.logger.info(f"[24/7 Resume] Restored {restored} session player(s) after restart.")

        # Delete the last session file if it exists.
        try:
            if os.path.exists(Config.LAST_SESSION_FILE_DIR):
                os.remove(Config.LAST_SESSION_FILE_DIR)

        except Exception as del_error:
            func.logger.error("Failed to remove session file: %s", Config.LAST_SESSION_FILE_DIR, exc_info=del_error)

        # Delete the last session file if it exists.
        try:
            if os.path.exists(Config.LAST_SESSION_FILE_DIR):
                os.remove(Config.LAST_SESSION_FILE_DIR)

        except Exception as del_error:
            func.logger.error("Failed to remove session file: %s", Config.LAST_SESSION_FILE_DIR, exc_info=del_error)

    @commands.Cog.listener()
    async def on_voicelink_track_start(self, player: voicelink.Player, track, _=None):
        """Announce active track with interactive music player controller, and update bot & voice status."""
        if track is not None:
            guild_id = getattr(getattr(player, "guild", None), "id", None)
            if guild_id is not None:
                self._failed_track_event_claims.pop((int(guild_id), id(track)), None)
        try:
            if track and getattr(player, "context", None) and hasattr(player.context, "send"):
                announce_key = (
                    getattr(track, "title", None),
                    getattr(track, "uri", None) or getattr(track, "track_id", None),
                )
                now = time.time()
                last_key = getattr(player, "_last_announced_key", None)
                last_ts = getattr(player, "_last_announced_ts", 0.0)
                # Throttle rapid skip/fail churn and never repeat the same track.
                if announce_key != last_key and (now - last_ts) >= 6.0:
                    player._last_announced_key = announce_key
                    player._last_announced_ts = now
                    asyncio.create_task(_announce_now_playing(player, track))

            # 1. Post/repost the interactive music controller with playback buttons and track card
            if hasattr(player, "invoke_controller"):
                res = player.invoke_controller(current_track=track, repost=True)
                if inspect.isawaitable(res):
                    await res
            if hasattr(player, "start_progress_ticker"):
                player.start_progress_ticker()
        except Exception as e:
            func.logger.warning(f"Could not post active controller on track start in guild {player.guild.id}: {e}")

        # 2. Auto-update Bot Presence status to show current song
        try:
            if track:
                await self.bot.change_presence(
                    activity=discord.Activity(
                        type=discord.ActivityType.listening,
                        name=f"{track.title} | Rem 🎧💜"
                    ),
                    status=discord.Status.online
                )
        except Exception as pres_err:
            func.logger.debug(f"[Bot Presence] Track start status error: {pres_err}")

        # 3. Dynamic Discord Voice Channel Status
        try:
            if player.channel and hasattr(self.bot, "http") and track:
                status_text = f"🎶 {track.title}"[:100]
                route = discord.http.Route("PUT", f"/channels/{player.channel.id}/voice-status")
                await self.bot.http.request(route, json={"status": status_text})
        except Exception as vc_err:
            func.logger.debug(f"[VC Status] Update voice channel status notice: {vc_err}")

        # 4. Record track playback to persistent music history for truthful telemetry & analytics
        try:
            from music_bot.database.db import MusicDatabase, MUSIC_DATABASE_PATH
            from pathlib import Path
            mdb = MusicDatabase(Path(MUSIC_DATABASE_PATH))
            requester_id = getattr(getattr(track, "requester", None), "id", 0)
            await mdb.record_history(
                guild_id=player.guild.id,
                title=getattr(track, "title", "Unknown Track"),
                url=getattr(track, "uri", "") or getattr(track, "url", ""),
                artist=getattr(track, "author", None) or getattr(track, "artist", "Unknown Artist"),
                requester_id=requester_id
            )
        except Exception as rec_err:
            func.logger.debug(f"[Analytics] Failed to record track history: {rec_err}")

    @commands.Cog.listener()
    async def on_voicelink_track_end(self, player: voicelink.Player, track, reason: str = ""):
        import re
        if hasattr(player, "stop_progress_ticker"):
            player.stop_progress_ticker()

        if reason in ("replaced", "cleanup", "stopped"):
            return

        if getattr(track, "_recovered", False) and reason in ("loadFailed", "replaced", "stopped"):
            return

        try:
            track_len = int(getattr(track, "length", 0) or 0)
        except (TypeError, ValueError):
            track_len = 0
        try:
            track_pos = int(getattr(player, "position", 0) or getattr(player, "_last_position", 0) or 0)
        except (TypeError, ValueError):
            track_pos = 0
        is_premature = (track_len > 25000 and track_pos < (track_len - 15000))

        if reason == "finished" and not is_premature:
            player._consecutive_stream_failures = 0

        if is_premature and reason == "finished":
            func.logger.warning(
                f"[Playback] Track '{getattr(track, 'title', '')}' cut off prematurely at {track_pos/1000:.1f}s / {track_len/1000:.1f}s. "
                "Upstream stream dropped. Triggering seamless audio recovery..."
            )
            reason = "loadFailed"

        if reason == "loadFailed" and track is not None and not self._claim_failed_track_event(player, track):
            func.logger.debug(
                f"[Playback] Ignoring duplicate loadFailed event for guild {player.guild.id}, "
                f"track '{getattr(track, 'title', 'unknown')}'."
            )
            return

        if reason == "loadFailed":
            func.logger.warning(f"[Playback] Track '{getattr(track, 'title', '')}' failed (loadFailed). Attempting cluster stream recovery.")
            if track and (
                getattr(track, "source", "") in ("youtube", "ytm", "youtube music")
                or "youtube" in str(getattr(track, "uri", "") or "").lower()
                or "youtu.be" in str(getattr(track, "uri", "") or "").lower()
            ):
                player._last_yt_400_ts = time.time()
            track_key = id(track) if track else None
            # Cluster Node Failover: switch to a healthy alternate node even if track is None
            from voicelink.pool import NodePool
            alt_nodes = [
                n for n in NodePool._nodes.values()
                if getattr(n, "_available", False)
                and getattr(n, "is_connected", False)
                and getattr(n, "is_healthy", True)
                and n != getattr(player, "_node", None)
                and (time.time() - getattr(n, "_last_error_time", 0.0)) > 60
            ]
            if not alt_nodes:
                alt_nodes = [
                    n for n in NodePool._nodes.values()
                    if getattr(n, "_available", False)
                    and getattr(n, "is_connected", False)
                    and getattr(n, "is_healthy", True)
                    and n != getattr(player, "_node", None)
                ]
            if alt_nodes:
                alt_nodes.sort(key=lambda x: (
                1 if str(getattr(x, "_host", "")).endswith(".onrender.com") else 0,
                float(getattr(x, "latency_ms", 50.0)) if isinstance(getattr(x, "latency_ms", 50.0), (int, float)) else 50.0,
            ))
                target_node = alt_nodes[0]
                func.logger.warning(f"[LoadFailed Failover] Switching player in guild {player.guild.id} to node [{target_node._identifier}]...")
                try:
                    await player.change_node(target_node._identifier)
                except Exception as fn_err:
                    func.logger.debug(f"[LoadFailed Failover] change_node failed: {fn_err}")

            if track and not getattr(track, "_recovered", False) and track_key not in self._recovery_attempted:
                if len(self._recovery_attempted) > 2048:
                    self._recovery_attempted.clear()
                self._recovery_attempted.add(track_key)

                clean_title = re.sub(r'\(.*?\)|\[.*?\]', '', getattr(track, "title", "")).split("|")[0].strip()
                author = getattr(track, "author", "")
                base_q = f"{clean_title} {author}".strip() if clean_title else getattr(track, "title", "")
                for recovery_query in [f"scsearch:{base_q}", f"spsearch:{base_q}", f"ytmsearch:{base_q}", f"ytsearch:{base_q}"]:
                    try:
                        alt_tracks = await player.get_tracks(recovery_query, requester=getattr(track, "requester", None))
                        if alt_tracks:
                            alt = _select_recovery_track(alt_tracks, clean_title or getattr(track, "title", ""))
                            if alt is None:
                                continue
                            self._recovery_attempted.add(id(alt))
                            if track:
                                track._recovered = True
                            alt._recovered = True
                            func.logger.info(f"[Playback Recovery] Seamlessly playing fallback ({recovery_query}): {alt.title}")
                            await player.play(alt, start=int(track_pos or 0))
                            if hasattr(player, "invoke_controller"):
                                await player.invoke_controller(alt)
                            if hasattr(player, "start_progress_ticker"):
                                player.start_progress_ticker()
                            return
                    except Exception as rec_err:
                        func.logger.warning(f"[Playback Recovery] Fallback failed on {recovery_query}: {rec_err}")

                try:
                    from music_bot.services.resolver_service import AudioResolver
                    res_list = await AudioResolver.search(base_q, limit=1)
                    if res_list:
                        candidate_url = res_list[0].get("stream_url") or res_list[0].get("url")
                        direct_tracks = None
                        if candidate_url:
                            direct_tracks = await player.get_tracks(candidate_url, requester=getattr(track, "requester", None))
                        if direct_tracks:
                            d_trk = _select_recovery_track(direct_tracks, clean_title or getattr(track, "title", ""))
                            if d_trk is not None:
                                d_trk._recovered = True
                                await player.play(d_trk, start=int(track_pos or 0))
                                if hasattr(player, "invoke_controller"):
                                    await player.invoke_controller(d_trk)
                                if hasattr(player, "start_progress_ticker"):
                                    player.start_progress_ticker()
                                return
                except Exception:
                    pass
            failures = int(getattr(player, "_consecutive_stream_failures", 0) or 0) + 1
            player._consecutive_stream_failures = failures
            if failures >= 3:
                player._stream_circuit_open_until = time.time() + 120.0
                player._track_is_stuck = False
                player._current = None
                func.logger.warning(
                    f"[Playback] Circuit breaker tripped in guild {player.guild.id} after {failures} consecutive loadFailed events; pausing auto-advance for 2m."
                )
                return
            await asyncio.sleep(0.05)

        # Feature 4: Clear Voice Channel Status and reset bot presence when queue finishes
        try:
            if getattr(getattr(player, "queue", None), "is_empty", False):
                if player.channel and hasattr(self.bot, "http"):
                    import discord
                    route = discord.http.Route("PUT", f"/channels/{player.channel.id}/voice-status")
                    await self.bot.http.request(route, json={"status": ""})
                await self.bot.change_presence(
                    activity=discord.Activity(
                        type=discord.ActivityType.listening,
                        name="/play | Rem 🎧💜"
                    ),
                    status=discord.Status.online
                )
        except Exception:
            pass

        # Feature 7: 24/7 Lo-Fi / Ambient Radio Fallback on Queue Finish (Zero Dead Silence)
        if getattr(getattr(player, "queue", None), "is_empty", False) and not getattr(player, "is_playing", False):
            if getattr(player, "is_247", False) or (hasattr(player, "settings") and player.settings.get("24/7", False)):
                if hasattr(player, "_play_idle_radio"):
                    await player._play_idle_radio()
                    return

        await player.do_next()

    @commands.Cog.listener()
    async def on_voicelink_track_stuck(self, player: voicelink.Player, track, threshold: float = 0):
        """Recover a stuck track once, but never restart the same media indefinitely."""
        import re

        if not track:
            player._track_is_stuck = False
            player._current = None
            await player.do_next()
            return

        track_identifier = (
            getattr(track, "identifier", None)
            or getattr(track, "uri", None)
            or getattr(track, "track_id", None)
            or getattr(track, "title", "unknown")
        )
        current_track = getattr(player, "_current", None)
        if current_track is not None and current_track is not track:
            current_identifier = (
                getattr(current_track, "identifier", None)
                or getattr(current_track, "uri", None)
                or getattr(current_track, "track_id", None)
            )
            if current_identifier and str(current_identifier) != str(track_identifier):
                # A delayed stuck event from the previous track must not clear a
                # newer track that has already started successfully.
                player._track_is_stuck = False
                return

        track_identifier = (
            getattr(track, "identifier", None)
            or getattr(track, "uri", None)
            or getattr(track, "track_id", None)
            or getattr(track, "title", "unknown")
        )
        recovery_key = (int(player.guild.id), str(track_identifier))
        now = time.time()

        # Expire old keys so a user can retry the same song in a later session.
        self._stuck_recovery_attempted = {
            key: attempted_at
            for key, attempted_at in self._stuck_recovery_attempted.items()
            if now - attempted_at < 300
        }

        recovered = False
        if recovery_key in self._stuck_recovery_attempted:
            func.logger.warning(
                f"[Stuck Recovery] Already attempted '{getattr(track, 'title', '')}' "
                "recently; skipping repeated restart and advancing the queue."
            )
        else:
            self._stuck_recovery_attempted[recovery_key] = now
            if len(self._stuck_recovery_attempted) > 2048:
                oldest = sorted(self._stuck_recovery_attempted, key=self._stuck_recovery_attempted.get)
                for key in oldest[:512]:
                    self._stuck_recovery_attempted.pop(key, None)

            from voicelink.pool import NodePool
            alt_nodes = [
                node for node in NodePool._nodes.values()
                if getattr(node, "_available", False)
                and getattr(node, "is_connected", False)
                and getattr(node, "is_healthy", True)
                and node is not player._node
                and (now - getattr(node, "_last_error_time", 0.0)) > 60
            ]
            if not alt_nodes:
                alt_nodes = [
                    node for node in NodePool._nodes.values()
                    if getattr(node, "_available", False)
                    and getattr(node, "is_connected", False)
                    and getattr(node, "is_healthy", True)
                    and node is not player._node
                ]
            if alt_nodes:
                alt_nodes.sort(key=lambda x: (
                1 if str(getattr(x, "_host", "")).endswith(".onrender.com") else 0,
                float(getattr(x, "latency_ms", 50.0)) if isinstance(getattr(x, "latency_ms", 50.0), (int, float)) else 50.0,
            ))
                target_node = alt_nodes[0]
                func.logger.warning(
                    f"[Stuck Failover] Switching player in guild {player.guild.id} "
                    f"to recently healthy node [{target_node._identifier}]..."
                )
                try:
                    await player.change_node(target_node._identifier)
                except Exception as fn_err:
                    func.logger.warning(f"[Stuck Failover] Node switch failed: {fn_err}")

            clean_title = re.sub(r'\(.*?\)|\[.*?\]', '', getattr(track, "title", "")).split("|")[0].strip()
            author = getattr(track, "author", "")
            base_q = f"{clean_title} {author}".strip() if clean_title else getattr(track, "title", "")

            for recovery_query in (f"ytmsearch:{base_q}", f"ytsearch:{base_q}", f"scsearch:{base_q}"):
                try:
                    candidates = await player.get_tracks(
                        recovery_query, requester=getattr(track, "requester", None)
                    )
                    if hasattr(candidates, "tracks"):
                        candidates = candidates.tracks
                    if not isinstance(candidates, list):
                        candidates = [candidates] if candidates else []

                    # Search backends can return the exact same video under a new
                    # encoded track ID. Compare the source identifier and URI too.
                    alt = next(
                        (
                            candidate for candidate in candidates
                            if candidate
                            and getattr(candidate, "track_id", None)
                            and getattr(candidate, "identifier", None) != getattr(track, "identifier", None)
                            and getattr(candidate, "uri", None) != getattr(track, "uri", None)
                        ),
                        None,
                    )
                    if not alt:
                        continue

                    alt._recovered = True
                    track._recovered = True
                    func.logger.info(
                        f"[Stuck Recovery] Playing a different source candidate: {alt.title}"
                    )
                    await player.play(alt, start=0)
                    recovered = True
                    break
                except Exception as rec_err:
                    func.logger.warning(
                        f"[Stuck Recovery] Fallback failed for '{getattr(track, 'title', '')}' "
                        f"via {recovery_query}: {rec_err}"
                    )

            if not recovered:
                try:
                    from music_bot.services.resolver_service import AudioResolver
                    results = await AudioResolver.search(base_q, limit=1)
                    if results and results[0].get("url"):
                        direct_tracks = await player.get_tracks(
                            results[0]["url"], requester=getattr(track, "requester", None)
                        )
                        if hasattr(direct_tracks, "tracks"):
                            direct_tracks = direct_tracks.tracks
                        if not isinstance(direct_tracks, list):
                            direct_tracks = [direct_tracks] if direct_tracks else []
                        direct = next(
                            (
                                candidate for candidate in direct_tracks
                                if candidate
                                and getattr(candidate, "identifier", None) != getattr(track, "identifier", None)
                                and getattr(candidate, "uri", None) != getattr(track, "uri", None)
                            ),
                            None,
                        )
                        if direct:
                            direct._recovered = True
                            await player.play(direct, start=0)
                            recovered = True
                except Exception as resolver_err:
                    func.logger.warning(f"[Stuck Recovery] Direct fallback failed: {resolver_err}")

        if recovered:
            player._track_is_stuck = False
            return

        # The failed source has had its one recovery attempt. Clear it and let the
        # normal queue advance; never call play() on that same source again here.
        player._track_is_stuck = False
        player._current = None
        await player.do_next()

    @commands.Cog.listener()
    async def on_voicelink_websocket_closed(self, payload):
        guild = payload.get("guild") if isinstance(payload, dict) else getattr(payload, "guild", None)
        player = (payload.get("player") if isinstance(payload, dict) else getattr(payload, "player", None)) or getattr(guild, "voice_client", None)
        code = payload.get("code") if isinstance(payload, dict) else getattr(payload, "code", None)
        reason = payload.get("reason") if isinstance(payload, dict) else getattr(payload, "reason", None)
        by_remote = payload.get("byRemote") if isinstance(payload, dict) else getattr(payload, "by_remote", None)
        guild_id = getattr(guild, "id", None) or getattr(getattr(player, "guild", None), "id", None)
        cur_node = getattr(player, "_node", None)
        node_id = getattr(cur_node, "_identifier", "?")
        if code in (4006, 1006):
            func.logger.info(
                f"[VoiceWSClosed] guild={guild_id} node={node_id} code={code} byRemote={by_remote} reason={reason}"
            )
        else:
            func.logger.warning(
                f"[VoiceWSClosed] guild={guild_id} node={node_id} code={code} byRemote={by_remote} reason={reason}"
            )
        if player and cur_node and code in (1006, 4006, 4009, 4015, 4017):
            now_ts = time.time()

            # 4006/1006 are commonly Discord voice-session websocket replacements or
            # transient voice WS drops, not definitive Lavalink transport failures.
            # Re-dispatch the existing session before switching nodes; immediate node
            # hopping causes the same voice token to churn across nodes.
            if code in (1006, 4006):
                last_key = f"_last_ws_{code}_ts"
                events_key = f"_ws_{code}_events"
                last_evt = float(getattr(player, last_key, 0.0) or 0.0)
                if now_ts - last_evt < 5.0:
                    func.logger.debug(
                        f"[VoiceWSClosed] Guild {guild_id} is in a 5s {code} re-register cooldown."
                    )
                    return
                # Escalate to failover if closes keep repeating (session invalidation/churn).
                recent = [ts for ts in getattr(player, events_key, []) if now_ts - float(ts) < 120.0]
                recent.append(now_ts)
                setattr(player, events_key, recent[-10:])
                setattr(player, last_key, now_ts)

                if len(recent) >= 3:
                    func.logger.warning(
                        f"[VoiceWSClosed Recovery] Guild {guild_id} hit repeated {code} closes ({len(recent)} in 120s); escalating to node failover."
                    )
                else:
                    voice_state = getattr(player, "_voice_state", None)
                    if voice_state and voice_state.get("sessionId") and voice_state.get("event"):
                        func.logger.info(
                            f"[VoiceWSClosed Recovery] Re-registering guild {guild_id} voice session on [{node_id}] after code {code}..."
                        )
                        try:
                            await player._dispatch_voice_update(voice_state)
                            player._disconnected_update_streak = 0
                            # If the voice session was replaced/dropped, Lavalink can keep
                            # the player object but lose actual voice output. Nudge playback
                            # back to life when we have a current track but no active play.
                            track = getattr(player, "_current", None)
                            if track is not None and not getattr(player, "_lavalink_connected", False):
                                try:
                                    start_ms = int(getattr(player, "_last_position", 0) or getattr(track, "position", 0) or 0)
                                    await player.play(track, start=start_ms)
                                    func.logger.info(
                                        f"[VoiceWSClosed Recovery] Replayed current track for guild {guild_id} on [{node_id}] after code {code} (pos={start_ms})."
                                    )
                                except Exception as replay_err:
                                    func.logger.warning(
                                        f"[VoiceWSClosed Recovery] Replay after code {code} failed on [{node_id}] for guild {guild_id}: {replay_err}"
                                    )
                                    # Fall through to failover.
                                    raise
                            return
                        except Exception as redispatch_err:
                            func.logger.warning(
                                f"[VoiceWSClosed Recovery] voice re-registration/replay failed on [{node_id}] after code {code}: {redispatch_err}"
                            )
                            # Fall through to failover only after re-register fails.
                    else:
                        func.logger.warning(
                            f"[VoiceWSClosed Recovery] Missing voice state for guild {guild_id} after code {code}; falling back to node failover."
                        )

            last_ws_failover = float(getattr(player, "_last_ws_failover_ts", 0.0) or 0.0)
            if now_ts - last_ws_failover < 30.0:
                func.logger.debug(
                    f"[VoiceWSClosed] Guild {guild_id} is in a 30s WebSocket failover cooldown."
                )
                return
            player._last_ws_failover_ts = now_ts
            cur_node._last_error_time = now_ts
            from voicelink.pool import NodePool
            alt_nodes = [
                n for n in NodePool._nodes.values()
                if getattr(n, "_available", False)
                and getattr(n, "is_connected", False)
                and getattr(n, "is_healthy", True)
                and n != cur_node
                and (time.time() - getattr(n, "_last_error_time", 0.0)) > 60
            ]
            alt_nodes.sort(key=lambda x: (
                1 if str(getattr(x, "_host", "")).endswith(".onrender.com") else 0,
                float(getattr(x, "latency_ms", 50.0)) if isinstance(getattr(x, "latency_ms", 50.0), (int, float)) else 50.0,
            ))
            if alt_nodes:
                target_node = alt_nodes[0]
                func.logger.warning(f"[VoiceWSClosed Failover] Switching guild {guild_id} from [{node_id}] to [{target_node._identifier}]...")
                try:
                    await player.change_node(target_node._identifier)
                except Exception as fn_err:
                    func.logger.debug(f"[VoiceWSClosed Failover] change_node failed: {fn_err}")

    @commands.Cog.listener()
    async def on_voicelink_track_exception(self, player: voicelink.Player, track, error: dict):
        """Recover a failed track without immediately advancing past the fallback."""
        import re
        if track is not None and not self._claim_failed_track_event(player, track):
            func.logger.debug(
                f"[Playback] Ignoring duplicate failure event for guild {player.guild.id}, "
                f"track '{getattr(track, 'title', 'unknown')}'."
            )
            return
        if getattr(player, "_node", None) is not None:
            player._node._last_error_time = time.time()
        track_key = id(track) if track else None
        recovered = False

        if track and not getattr(track, "_recovered", False) and track_key not in self._recovery_attempted:
            if len(self._recovery_attempted) > 2048:
                self._recovery_attempted.clear()
            self._recovery_attempted.add(track_key)

            from voicelink.pool import NodePool
            alt_nodes = [
                n for n in NodePool._nodes.values()
                if getattr(n, "_available", False)
                and getattr(n, "is_connected", False)
                and getattr(n, "is_healthy", True)
                and n != player._node
                and (time.time() - getattr(n, "_last_error_time", 0.0)) > 60
            ]
            if not alt_nodes:
                alt_nodes = [
                    n for n in NodePool._nodes.values()
                    if getattr(n, "_available", False)
                    and getattr(n, "is_connected", False)
                    and getattr(n, "is_healthy", True)
                    and n != player._node
                ]
            if alt_nodes:
                alt_nodes.sort(key=lambda x: (
                1 if str(getattr(x, "_host", "")).endswith(".onrender.com") else 0,
                float(getattr(x, "latency_ms", 50.0)) if isinstance(getattr(x, "latency_ms", 50.0), (int, float)) else 50.0,
            ))
                target_node = alt_nodes[0]
                func.logger.warning(f"[Exception Failover] Switching player in guild {player.guild.id} to node [{target_node._identifier}]...")
                try:
                    await player.change_node(target_node._identifier)
                except Exception as fn_err:
                    func.logger.debug(f"[Exception Failover] change_node failed: {fn_err}")

            clean_title = re.sub(r'\(.*?\)|\[.*?\]', '', getattr(track, "title", "")).split("|")[0].strip()
            author = getattr(track, "author", "")
            base_q = f"{clean_title} {author}".strip() if clean_title else getattr(track, "title", "")

            raw_err = error.get("message", "") if isinstance(error, dict) else str(error or "")
            raw_err_lower = raw_err.lower()
            is_yt_client_error = any(
                token in raw_err_lower
                for token in (
                    "all clients failed",
                    "allclientsfailedexception",
                    "player api response: 400",
                    "sign in",
                    "403",
                    "youtube",
                )
            )
            if is_yt_client_error:
                player._last_yt_400_ts = time.time()
                queries = [f"scsearch:{base_q}"]
                if clean_title and clean_title != base_q:
                    queries.append(f"scsearch:{clean_title}")
                # Spotify metadata search is an independent fallback when YouTube's
                # player clients are blocked; keep SoundCloud as the first choice.
                queries.append(f"spsearch:{base_q}")
            else:
                queries = [f"ytmsearch:{base_q}", f"ytsearch:{base_q}", f"scsearch:{base_q}"]

            for recovery_query in queries:
                func.logger.info(f"[Recovery] Attempting stream recovery for '{getattr(track, 'title', '')}' via {recovery_query}")
                try:
                    alt_tracks = await player.get_tracks(recovery_query, requester=getattr(track, "requester", None))
                    if alt_tracks:
                        alt = _select_recovery_track(alt_tracks, clean_title or getattr(track, "title", ""))
                        if alt and getattr(alt, "track_id", None) and alt is not track:
                            if track:
                                track._recovered = True
                            alt._recovered = True
                            await player.play(alt)
                            recovered = True
                            func.logger.info(f"[Recovery] Succeeded! Playing recovered track: {alt.title}")
                            break
                except Exception as rec_err:
                    func.logger.warning(f"[Recovery] Failed for '{getattr(track, 'title', 'unknown track')}' on {recovery_query}: {rec_err}")

            if not recovered:
                try:
                    from music_bot.services.resolver_service import AudioResolver
                    res_list = await AudioResolver.search(base_q, limit=1)
                    if res_list:
                        candidate_url = res_list[0].get("stream_url") or res_list[0].get("url")
                        direct_tracks = None
                        if candidate_url:
                            direct_tracks = await player.get_tracks(candidate_url, requester=getattr(track, "requester", None))
                        if direct_tracks:
                            d_trk = _select_recovery_track(direct_tracks, clean_title or getattr(track, "title", ""))
                            if d_trk is not None:
                                d_trk._recovered = True
                                await player.play(d_trk)
                                recovered = True
                except Exception:
                    pass

        # A successful fallback owns the player now. Do not clear its current track
        # or call do_next(), otherwise the recovered song is immediately skipped.
        if recovered:
            player._track_is_stuck = False
            return

        failures = int(getattr(player, "_consecutive_stream_failures", 0) or 0) + 1
        player._consecutive_stream_failures = failures
        now_ts = time.time()
        last_notice_ts = float(getattr(player, "_last_stream_err_notice_ts", 0.0) or 0.0)

        err_msg = error.get('message', 'Audio stream error') if isinstance(error, dict) else str(error)
        err_msg = re.split(r'\s+at\s+[a-zA-Z0-9_$.]+\(', err_msg, maxsplit=1)[0].strip()
        if "all clients failed" in err_msg.lower() or "player api response: 400" in err_msg.lower():
            err_msg = "YouTube stream temporarily unavailable (HTTP 400)"
        elif len(err_msg) > 180:
            err_msg = err_msg[:177].rstrip() + "..."

        if failures >= 3:
            player._stream_circuit_open_until = now_ts + 120.0
            if getattr(player, "context", None) and (now_ts - last_notice_ts) >= 30.0:
                player._last_stream_err_notice_ts = now_ts
                try:
                    await player.context.send(
                        f"⚠️ Multiple consecutive tracks failed ({err_msg}). Playback paused to avoid skipping your queue."
                    )
                except Exception:
                    pass
            player._track_is_stuck = False
            player._current = None
            return

        if getattr(player, "context", None) and (now_ts - last_notice_ts) >= 30.0:
            player._last_stream_err_notice_ts = now_ts
            try:
                await player.context.send(f"⚠️ {err_msg}. The next song will begin shortly.")
            except Exception:
                pass

        player._track_is_stuck = False
        player._current = None
        await asyncio.sleep(0.05)
        await player.do_next()

    async def _maybe_auto_recall_on_join(self, player, member) -> None:
        """Restore a saved session when someone joins the bot's idle voice channel."""
        try:
            if getattr(player, "current", None) or not getattr(getattr(player, "queue", None), "is_empty", True):
                return
            now = time.time()
            if now - float(getattr(player, "_vc_recall_attempted_at", 0.0) or 0.0) < 60.0:
                return
            from voicelink.session_recall import _load_snapshot

            snapshot = _load_snapshot(int(player.guild.id), int(getattr(player.channel, "id", 0) or 0))
            if not snapshot:
                return
            player._vc_recall_attempted_at = now

            async def _restore():
                from voicelink.session_recall import recall_session_for_player
                await recall_session_for_player(player, requester=member)

            self.bot.loop.create_task(_restore())
            func.logger.info(
                f"[SessionRecall] Scheduling auto-recall for guild {player.guild.id} after {member.id} joined."
            )
        except Exception as exc:
            func.logger.debug(f"[SessionRecall] Auto-recall on join skipped: {exc}")

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if member.bot:
            return
        
        if before.channel == after.channel:
            # AI Voiceover Ducking: in-channel mute/unmute voice activity detection
            player: voicelink.Player = member.guild.voice_client
            if player and getattr(player, "ducking_enabled", False) and after.channel and getattr(getattr(player, "channel", None), "id", None) == after.channel.id:
                if before.self_mute != after.self_mute:
                    if not after.self_mute:
                        # Listener unmuted to speak: smoothly duck music to clear vocal frequency
                        await player.duck_audio(True, duration=0.15)
                    else:
                        # Listener muted: if no one else is currently unmuted, restore music volume
                        unmuted = [
                            m for m in player.channel.members
                            if not m.bot and not getattr(getattr(m, "voice", None), "self_mute", False) and not getattr(getattr(m, "voice", None), "mute", False)
                        ]
                        if not unmuted:
                            await player.duck_audio(False, duration=0.30)
            return

        player: voicelink.Player = member.guild.voice_client
        if not player:
            return

        is_joined = True
        
        if not before.channel and after.channel:
            if after.channel.id != player.channel.id:
                return

        elif before.channel and not after.channel:
            is_joined = False
        
        elif before.channel and after.channel:
            if after.channel.id != player.channel.id:
                is_joined = False
                
        if is_joined and not member.bot:
            await self._maybe_auto_recall_on_join(player, member)

        if is_joined and player.settings.get("24/7", False):
            if player.is_paused and len([m for m in player.channel.members if not m.bot or not m.voice.self_deaf]) == 1:
                await player.set_pause(False, member)

        # Interactive "Jump back in" notification when a listener connects
        if is_joined and not member.bot:
            now = time.time()
            last_ping = self._jumpin_cooldowns.get((member.guild.id, member.id), 0)
            if now - last_ping > 300:  # 5 min cooldown
                self._jumpin_cooldowns[(member.guild.id, member.id)] = now
                try:
                    user_data = await self.bot.db.get_user(member.id)
                    if user_data.get("jumpin_notify", True) is not False:
                        target_ch = getattr(player, "bound_channel", None)
                        if not target_ch and hasattr(player.channel, "send"):
                            target_ch = player.channel
                        if target_ch and hasattr(target_ch, "send"):
                            from voicelink.views.jumpin import JumpInView
                            embed = discord.Embed(
                                title="🎵 Jump back in",
                                description=(
                                    "First **Create VC** or **Pick an existing Voice Channel** below, "
                                    "then resume or search for a song — or click **Mute Notification** to silence these prompts."
                                ),
                                color=discord.Color.from_rgb(124, 58, 237),
                            )
                            view = JumpInView(bot=self.bot, member=member)
                            await target_ch.send(content=member.mention, embed=embed, view=view)
                except Exception as e:
                    func.logger.debug(f"[JumpIn] Notification trigger skipped: {e}")
                    
        if not is_joined:
            if getattr(player, "ducking_enabled", False) and getattr(player, "ducking_active", False) and getattr(player, "channel", None):
                unmuted = [
                    m for m in player.channel.members
                    if not m.bot and not getattr(getattr(m, "voice", None), "self_mute", False) and not getattr(getattr(m, "voice", None), "mute", False)
                ]
                if not unmuted:
                    await player.duck_audio(False, duration=0.30)
            if not player.is_paused and len([m for m in player.channel.members if not m.bot or not m.voice.self_deaf]) == 0:
                # Stay connected in the voice channel when users leave; never auto-disconnect.
                player._cancel_inactive_cleanup_timer()

        # if dj is not in the channel, find a new DJ
        if player.dj not in player.channel.members:
            for m in player.channel.members:
                if not m.bot or not m.voice.self_deaf:
                    player.dj = m
                    break
                    
        if player.is_ipc_connected:
            await player._ipc_client.send({
                "op": "updateGuild",
                "user": {
                    "userId": str(member.id),
                    "avatarUrl": member.display_avatar.url,
                    "name": member.name,
                },
                "channelName": member.voice.channel.name if is_joined else "",
                "guildId": str(member.guild.id),
                "isJoined": is_joined
            })

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Listeners(bot))
