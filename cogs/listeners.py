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
import discord
import voicelink
import function as func

from discord.ext import commands

from voicelink import MongoDBHandler, Config
from voicelink.utils import TempCtx

class Listeners(commands.Cog):
    """Music Cog."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.voicelink = voicelink.NodePool()
        # Track objects may reject ad-hoc attributes; track recovery attempts externally.
        self._recovery_attempted: set[int] = set()
        self._jumpin_cooldowns: dict[tuple[int, int], float] = {}
        self._node_connect_locks: dict[str, asyncio.Lock] = {}
        self._node_auth_failed: set[str] = set()
        self._last_atlas_snapshot: float = 0.0

        bot.loop.create_task(self.start_nodes())
        bot.loop.create_task(self.restore_last_session_players())
        bot.loop.create_task(self.self_healing_watchdog())

    async def ensure_nodes_connected(self) -> None:
        """Immediately verifies and connects all configured nodes."""
        for n in Config().nodes.values():
            ident = n.get("identifier")
            node = self.voicelink._nodes.get(ident)
            if not node or not node.is_connected:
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
                        if not player.is_playing and getattr(player, "current", None) is None and not player.queue.is_empty:
                            func.logger.info(f"[Watchdog] Detected stalled queue ({player.queue.count} tracks) in guild {guild.id}. Resuming playback automatically...")
                            player._track_is_stuck = False
                            player._paused = False
                            await player.do_next()

                # 2. Reconnection watchdog for disconnected nodes and missing configured nodes
                cfg_nodes = Config().nodes
                for ident, conf in cfg_nodes.items():
                    node = self.voicelink._nodes.get(ident)
                    if not node or not node.is_connected:
                        if node and getattr(node, "_websocket", None) and not node._websocket.closed:
                            continue
                        self.bot.loop.create_task(self._connect_node(conf))

                # Also reconnect any orphaned node in _nodes
                for node in list(self.voicelink._nodes.values()):
                    if not node.is_connected and getattr(node, "_websocket", None) and node._websocket.closed:
                        func.logger.info(f"[Watchdog] Attempting reconnection for offline node [{node._identifier}]...")
                        self.bot.loop.create_task(node.connect())

                # Persist active queue/player state to Atlas every 60 seconds.
                # Render's local filesystem is ephemeral, so JSON files are only a legacy fallback.
                if time.monotonic() - self._last_atlas_snapshot >= 60:
                    snapshots = []
                    for active_node in list(self.voicelink._nodes.values()):
                        for active_player in list(active_node._players.values()):
                            if getattr(active_player, "current", None):
                                try:
                                    snapshots.append(active_player.data)
                                except Exception as snapshot_err:
                                    func.logger.warning(
                                        f"[Atlas] Skipped player snapshot for guild "
                                        f"{getattr(getattr(active_player, 'guild', None), 'id', 'unknown')}: "
                                        f"{type(snapshot_err).__name__}"
                                    )
                    await MongoDBHandler.save_last_sessions(snapshots)
                    self._last_atlas_snapshot = time.monotonic()
                    func.logger.info(
                        f"[Atlas] Persisted {len(snapshots)} active player session(s)."
                    )
            except Exception as e:
                func.logger.debug(f"[Watchdog] Monitor check error: {e}")

            await asyncio.sleep(15)
        
    async def _connect_node(self, n: dict) -> None:
        ident = n.get("identifier", "LAVALINK")
        if ident in self._node_auth_failed:
            return

        lock = self._node_connect_locks.setdefault(ident, asyncio.Lock())
        async with lock:
            existing = self.voicelink._nodes.get(ident)
            if existing and existing.is_connected:
                return

            for attempt in range(1, 11):
                try:
                    await self.voicelink.create_node(bot=self.bot, **n)
                    func.logger.info(f'Node [{ident}] is connected!')
                    return
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    error_text = str(e).casefold()
                    # Lavalink reports this exact wording for a bad credential:
                    # "The password for node 'X' is invalid." Do not retry it every watchdog tick.
                    auth_failure = any(
                        marker in error_text
                        for marker in (
                            "invalid password",
                            "password for node",
                            "password is invalid",
                            "unauthorized",
                            "authentication failed",
                            "http 401",
                            "status code 401",
                        )
                    )
                    if auth_failure:
                        self._node_auth_failed.add(ident)
                        func.logger.error(
                            f"Node [{ident}] authentication failed; retries paused until configuration/restart."
                        )
                        return
                    if attempt >= 10:
                        func.logger.warning(
                            f'Node [{ident}] connection failed (watchdog will retry later): {e}'
                        )
                    else:
                        await asyncio.sleep(min(2 ** (attempt - 1), 15))

    async def start_nodes(self) -> None:
        """Connect and initiate all nodes concurrently with retries after bot is ready."""
        await self.bot.wait_until_ready()
        for n in Config().nodes.values():
            self.bot.loop.create_task(self._connect_node(n))

    async def restore_last_session_players(self) -> None:
        """Re-establish connections for players from the last session."""
        await self.bot.wait_until_ready()
        try:
            players = await MongoDBHandler.get_last_sessions()
        except Exception as atlas_err:
            func.logger.error(
                f"[Atlas] Could not load saved player sessions: {type(atlas_err).__name__}"
            )
            players = []

        # Backward compatibility for a pre-Atlas snapshot created by an older version.
        if not players:
            players = func.open_json(Config.LAST_SESSION_FILE_DIR)
        if not players:
            return

        restoration_complete = True
        for data in players:
            try:
                channel_id = data.get("channel_id")
                if not channel_id:
                    restoration_complete = False
                    continue

                channel = self.bot.get_channel(channel_id)
                if not channel:
                    restoration_complete = False
                    continue
                elif not any(False if member.bot or member.voice.self_deaf else True for member in channel.members):
                    restoration_complete = False
                    continue

                dj_member = channel.guild.get_member(data.get("dj"))
                if not dj_member:
                    restoration_complete = False
                    continue

                # Get the guild settings
                settings = await MongoDBHandler.get_settings(channel.guild.id)

                # Connect to the channel and initialize the player.
                player: voicelink.Player = await channel.connect(
                    cls=voicelink.Player(self.bot, channel, TempCtx(dj_member, channel), settings)
                )

                # Restore the queue.
                queue_data = data.get("queue", {})
                for track_data in queue_data.get("tracks", []):
                    track_id = track_data.get("track_id")
                    if not track_id:
                        continue

                    decoded_track = voicelink.Track.decode(track_id)
                    requester = channel.guild.get_member(track_data.get("requester_id"))
                    track = voicelink.Track(track_id=track_id, info=decoded_track, requester=requester)
                    player.queue._queue.append(track)
                
                # Restore queue settings.
                player.queue._position = queue_data.get("position", 0) - 1
                repeat_mode = queue_data.get("repeat_mode", "OFF")
                try:
                    loop_mode = voicelink.LoopType[repeat_mode]
                except KeyError:
                    loop_mode = voicelink.LoopType.OFF
                player.queue._repeat.set_mode(loop_mode)
                player.queue._repeat_position = queue_data.get("repeat_position")

                # Restore player settings
                player.dj = dj_member
                player.settings['autoplay'] = data.get('autoplay', False)

                # Resume playback or invoke the controller based on the player's state.
                if not player.is_playing:
                    await player.do_next()

                    if is_paused := data.get("is_paused"):
                        await player.set_pause(is_paused, self.bot.user)
                    
                    if position := data.get("position"):
                        await player.seek(int(position), self.bot.user)

                await asyncio.sleep(5)

            except Exception as e:
                restoration_complete = False
                func.logger.error(f"Error encountered while restoring a player for channel ID {channel_id}.", exc_info=e)

        # Never discard the Atlas snapshot if even one guild could not be restored.
        if restoration_complete:
            try:
                await MongoDBHandler.clear_last_sessions()
                if os.path.exists(Config.LAST_SESSION_FILE_DIR):
                    os.remove(Config.LAST_SESSION_FILE_DIR)
                func.logger.info("[Atlas] Cleared saved sessions after successful restoration.")
            except Exception as cleanup_err:
                func.logger.warning(
                    f"[Atlas] Session restore succeeded but snapshot cleanup failed: {type(cleanup_err).__name__}"
                )
        else:
            func.logger.warning("[Atlas] Keeping the saved snapshot because restoration was incomplete.")

    @commands.Cog.listener()
    @commands.Cog.listener()
    async def on_voicelink_track_start(self, player: voicelink.Player, track, _=None):
        """Announce active track with interactive music player controller, and update bot & voice status."""
        try:
            preannounced = bool(getattr(track, "_now_playing_announced", False)) if track else False
            if preannounced:
                try:
                    delattr(track, "_now_playing_announced")
                except AttributeError:
                    pass
            elif track and player.context:
                await player.context.send(
                    f"🎶 **Now Playing:** [{track.title}]({track.uri}) — **{track.author}** "
                    f"(`{track.formatted_length}`)"
                )
        except Exception as announce_err:
            func.logger.warning(
                f"Could not announce track start in guild {player.guild.id}: {announce_err}"
            )

        try:
            # 1. Post/repost the interactive music controller with playback buttons and track card
            await player.invoke_controller(current_track=track, repost=True)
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

    async def on_voicelink_track_end(self, player: voicelink.Player, track, reason: str = ""):
        import re
        if reason == "replaced":
            return

        if getattr(track, "_recovered", False):
            return

        if reason == "loadFailed":
            func.logger.warning(f"[Playback] Track '{getattr(track, 'title', '')}' failed (loadFailed). Attempting SoundCloud stream recovery.")
            track_key = id(track) if track else None
            if track and track_key not in self._recovery_attempted:
                if len(self._recovery_attempted) > 2048:
                    self._recovery_attempted.clear()
                self._recovery_attempted.add(track_key)
                clean_title = re.sub(r'\(.*?\)|\[.*?\]', '', getattr(track, "title", "")).strip()
                author = getattr(track, "author", "")
                recovery_query = f"scsearch:{clean_title} {author}".strip() if clean_title else f"scsearch:{track.title}"
                try:
                    alt_tracks = await player.get_tracks(recovery_query, requester=getattr(track, "requester", None))
                    if alt_tracks:
                        alt = alt_tracks[0] if isinstance(alt_tracks, list) else alt_tracks
                        self._recovery_attempted.add(id(alt))
                        func.logger.info(f"[Playback Recovery] Seamlessly playing SoundCloud fallback: {alt.title}")
                        await player.play(alt)
                        return
                except Exception as rec_err:
                    func.logger.warning(f"[Playback Recovery] Fallback failed: {rec_err}")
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
    async def on_voicelink_track_stuck(self, player: voicelink.Player, track, _):
        player._track_is_stuck = False
        player._current = None
        await asyncio.sleep(0.05)
        await player.do_next()

    @commands.Cog.listener()
    async def on_voicelink_track_exception(self, player: voicelink.Player, track, error: dict):
        try:
            # Automatic fallback: if YouTube stream extraction fails due to datacenter IP blocks,
            # seamlessly recover using SoundCloud so playback continues uninterrupted!
            track_key = id(track) if track else None
            if track and track_key not in self._recovery_attempted:
                if len(self._recovery_attempted) > 2048:
                    self._recovery_attempted.clear()
                self._recovery_attempted.add(track_key)
                clean_title = re.sub(r'\(.*?\)|\[.*?\]', '', getattr(track, "title", "")).strip()
                author = getattr(track, "author", "")
                recovery_query = f"scsearch:{clean_title} {author}".strip() if clean_title else f"scsearch:{track.title}"
                func.logger.info(f"[Recovery] Attempting stream recovery for '{track.title}' via SoundCloud: {recovery_query}")
                try:
                    alt_tracks = await player.get_tracks(recovery_query, requester=getattr(track, "requester", None))
                    if alt_tracks:
                        alt = alt_tracks[0] if isinstance(alt_tracks, list) else alt_tracks
                        self._recovery_attempted.add(id(alt))
                        func.logger.info(f"[Recovery] Succeeded! Playing recovered track: {alt.title}")
                        await player.play(alt)
                        return
                except Exception as rec_err:
                    func.logger.warning(f"[Recovery] Failed for '{track.title}': {rec_err}")

            if getattr(player, "context", None):
                err_msg = error.get('message', 'Audio stream error') if isinstance(error, dict) else str(error)
                try:
                    await player.context.send(f"⚠️ {err_msg}. The next song will begin shortly.", delete_after=10)
                except Exception:
                    pass
        except Exception as e:
            func.logger.warning(f"Error handling track exception: {e}")
        finally:
            player._track_is_stuck = False
            player._current = None
            await asyncio.sleep(0.05)
            await player.do_next()

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
        if member.bot:
            return
        
        if before.channel == after.channel:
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
                                color=discord.Color.from_rgb(124, 58, 237)
                            )
                            view = JumpInView(bot=self.bot, member=member)
                            await target_ch.send(content=member.mention, embed=embed, view=view)
                except Exception as e:
                    func.logger.debug(f"[JumpIn] Notification trigger skipped: {e}")
                    
        if not is_joined:
            if not player.is_paused and len([m for m in player.channel.members if not m.bot or not m.voice.self_deaf]) == 0:
                player._schedule_inactive_cleanup_timer()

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
