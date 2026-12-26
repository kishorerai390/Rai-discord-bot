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



import time, logging, asyncio
import discord



from math import ceil

from random import shuffle, choice

from typing import Any, Dict, List, Optional, Union, Tuple, TYPE_CHECKING



from discord import (

    Client,

    Guild,

    VoiceChannel,

    VoiceProtocol,

    Member,

    User,

    Message,

    PartialMessage,

    Interaction,

    errors,

    ChannelType

)



from discord.ext import commands



from . import events

from .config import Config

from .pool import Node, NodePool

from .node_status import (
    NODE_AUTH_FAILED,
    NODE_RECONNECTING,
    NODE_UNAVAILABLE,
    is_temporary_node_error,
)

from .objects import Track, Playlist

from .filters import Filter, Filters

from .enums import SearchType, LoopType, RequestMethod

from .events import VoicelinkEvent, TrackEndEvent, TrackStartEvent, TrackExceptionEvent

from .exceptions import VoicelinkException, NodeException, FilterInvalidArgument, TrackInvalidPosition, FilterTagAlreadyInUse, DuplicateTrack

from .placeholders import PlayerPlaceholder

from .queue import Queue, QUEUE_TYPES

from .mongodb import MongoDBHandler

from .language import LangHandler

from .views import InteractiveController
from .views.controller import InteractiveLayoutController

from .utils import format_ms, dispatch_message



if TYPE_CHECKING:

    from .ipc import IPCClient



def _recovery_track_candidates(raw_tracks: object) -> List[Track]:
    """Normalize Lavalink search results without discarding matching tracks."""
    if not raw_tracks:
        return []
    if isinstance(raw_tracks, list):
        candidates = raw_tracks
    elif hasattr(raw_tracks, "tracks"):
        candidates = list(getattr(raw_tracks, "tracks") or [])
    else:
        candidates = [raw_tracks]
    return [candidate for candidate in candidates if candidate and getattr(candidate, "track_id", None)]


def _title_key(value: object) -> str:
    return " ".join(value.casefold().split()) if isinstance(value, str) else ""


async def _re_resolve_track_for_node(node: Node, track: Track) -> Optional[Track]:
    """Re-resolve a failed track using the target node's own source data."""
    requester = getattr(track, "requester", None)
    original_uri = str(getattr(track, "uri", "") or "")
    if original_uri.startswith(("http://", "https://")):
        try:
            raw_tracks = await node.get_tracks(original_uri, requester=requester)
            candidates = _recovery_track_candidates(raw_tracks)
            if candidates:
                return candidates[0]
        except Exception:
            pass

    title = str(getattr(track, "title", "") or "").strip()
    author = str(getattr(track, "author", "") or "").strip()
    query_base = f"{title} {author}".strip()
    if not query_base:
        return None

    # SoundCloud is a useful independent source when a node cannot load a
    # YouTube stream. Require a title match rather than accepting an unrelated hit.
    try:
        raw_tracks = await node.get_tracks(f"scsearch:{query_base}", requester=requester)
        wanted_title = _title_key(title)
        for candidate in _recovery_track_candidates(raw_tracks):
            if _title_key(getattr(candidate, "title", "")) == wanted_title:
                return candidate
    except Exception:
        pass
    return None


def _resolve_requested_voice_channel(

    ctx: Union[commands.Context, Interaction],

    channel: Optional[VoiceChannel] = None

) -> Optional[VoiceChannel]:

    if channel is not None:

        return channel

    voice_state = getattr(ctx, "author", None)

    if voice_state is not None:

        voice_state = getattr(voice_state, "voice", None)

    else:

        user = getattr(ctx, "user", None)

        voice_state = getattr(user, "voice", None) if user else None



    return getattr(voice_state, "channel", None) if voice_state else None





async def connect_channel(ctx: Union[commands.Context, Interaction], channel: VoiceChannel = None):

    texts = await LangHandler.get_lang(ctx.guild.id, "voice.connection.noChannel", "voice.connection.noPermission")

    channel = _resolve_requested_voice_channel(ctx, channel)

    if not channel:

        raise VoicelinkException(texts[0])



    check = channel.permissions_for(ctx.guild.me)

    if check.connect == False or check.speak == False:

        raise VoicelinkException(texts[1])



    # Pre-flight check: ensure at least one Lavalink audio node is ready before connecting

    if not NodePool.has_available_node():

        bot = ctx.bot if isinstance(ctx, commands.Context) else ctx.client

        listeners_cog = bot.get_cog("Listeners")

        if listeners_cog and hasattr(listeners_cog, "ensure_nodes_connected"):

            bot.loop.create_task(listeners_cog.ensure_nodes_connected())

        # Wake any sleeping Render-hosted node immediately on a play request.
        if listeners_cog and hasattr(listeners_cog, "_ping_render_nodes"):

            bot.loop.create_task(listeners_cog._ping_render_nodes(Config().nodes))



        # Allow connecting node up to 4 seconds to complete handshake

        for _ in range(8):

            await asyncio.sleep(0.5)

            if NodePool.has_available_node():

                break



    if not NodePool.has_available_node():

        status = NodePool.get_recovery_status()

        if status == "auth_failed":

            raise VoicelinkException(NODE_AUTH_FAILED)

        if status == "reconnecting":

            raise VoicelinkException(NODE_RECONNECTING)

        raise VoicelinkException(NODE_UNAVAILABLE)



    settings = await MongoDBHandler.get_settings(channel.guild.id)

    player: Player = await channel.connect(

        cls=Player(

            ctx.bot if isinstance(ctx, commands.Context) else ctx.client,

            channel, ctx, settings

        ))



    if player.volume != 100:

        await player.set_volume(player.volume)



    if player.is_ipc_connected:

        await player.send_ws({"op": "createPlayer", "memberIds": [str(member.id) for member in channel.members]})



    return player



DEFAULT_CONTROLLER = {

    "embeds": {

        "active": {

            "color": "0x06b6d4",

            "title": {

                "name": "🎵 Now Playing",

                "url": "@@track_url@@"

            },

            "description": "**[@@track_name@@](@@track_url@@)**\n\n👤 **Artist:** @@track_author@@\n⏱️ **Duration:** @@track_duration@@\n🎧 **Requester:** @@track_requester_mention@@\n\n`Volume: @@volume@@% | Loop: @@loop_mode@@ | Autoplay: @@autoplay_mode@@ | Queue: @@queue_length@@ | Filters: @@active_filters@@`",

            "thumbnail": "@@track_thumbnail@@",

            "footer": {

                "text": "Rem 🎧 • Queue: @@queue_length@@ tracks",

                "icon_url": "https://rai-discord-bot.onrender.com/public/rem_avatar_static.png"

            }

        },

        "inactive": {

            "title": {

                "name": "💜 Rem — Your Anime Music Companion",

                "url": "https://rai-discord-bot.onrender.com/"

            },

            "description": "### Ready for music! (•ᴗ•) 🌸\nJoin a voice channel and type `/play <song name or link>` to stream with Rem!",

            "thumbnail": "https://rai-discord-bot.onrender.com/public/rem_avatar_static.png",

            "footer": {

                "text": "Rem 🎧💜 • Your Anime Music Companion",

                "icon_url": "@@bot_icon@@"

            }

        }

    }

}



class Player(VoiceProtocol):

    """The base player class for Voicelink.

       In order to initiate a player, you must pass it in as a cls when you connect to a channel.

       i.e: ```py

       await ctx.author.voice.channel.connect(cls=voicelink.Player)

       ```

    """



    def __call__(self, client: Client, channel: VoiceChannel):

        self.client: Client = client

        self.channel: VoiceChannel = channel



        return self



    def __init__(

        self, 

        client: Optional[Client] = None, 

        channel: Optional[VoiceChannel] = None, 

        ctx: Union[commands.Context, Interaction] = None,

        settings: dict[str, Any] = None

    ):

        self.client: Client = client

        self._bot: Client = client

        self._ipc_client: IPCClient = self._bot.ipc_client

        self._ipc_connection: bool = False

        

        self.context = ctx
        self.dj: Optional[Member] = ctx.user if isinstance(ctx, Interaction) else (ctx.author if ctx else None)
        self.channel: VoiceChannel = channel
        self._guild = channel.guild if channel else (getattr(ctx, "guild", None) if ctx else None)

        self.settings: dict = settings or {}
        self.joinTime: float = round(time.time())
        raw_vol = self.settings.get('volume', 100)

        self._volume: int = 80 if (raw_vol is None or raw_vol <= 0) else raw_vol

        self.queue: Queue = QUEUE_TYPES.get(self.settings.get("queue_type", "queue").lower())(

            self.settings.get("max_queue", Config().max_queue),

            self.settings.get("duplicate_track", True), self.get_msg

        )



        self._node = NodePool.get_node()

        self._current: Optional[Track] = None

        self._filters: Filters = Filters()

        self._paused: bool = False

        self._is_connected: bool = False
        # _is_connected also remains true when Discord voice is present. Keep
        # Lavalink's own voice transport state separate for recovery checks.
        self._lavalink_connected: bool = False

        self._ping: float = 0.0

        self._track_is_stuck = False

        self.hype_count: int = 0

        self.maid_personality: str = "maid"



        self._position: int = 0

        self._last_position: int = 0

        self._last_update: int = 0

        self._ending_track: Optional[Track] = None



        self._voice_state: dict = {}



        self.controller: Union[Message, PartialMessage] = None

        self._updating: bool = False

        self._updating_track_key = None

        self._pending_controller_track = None

        self._pending_controller_repost: bool = False

        self._last_controller_track_key = None

        self._last_controller_invoke_ts: float = 0.0

        self._last_controller_repost_key = None

        self._controller_rate_limited_until: float = 0.0



        self.pause_votes = set()

        self.resume_votes = set()

        self.skip_votes = set()

        self.previous_votes = set()

        self.shuffle_votes = set()

        self.stop_votes = set()



        self._ph = PlayerPlaceholder(client, self)

        self._logger: Optional[logging.Logger] = getattr(self._node, "_logger", None) or logging.getLogger("Voicelink")

        self._inactive_cleanup_task: Optional[asyncio.Task[None]] = None
        self._progress_updater_task: Optional[asyncio.Task[None]] = None

        # Audio Crossfade & DJ Transitions Engine
        cf_settings = self.settings.get("crossfade", {}) if isinstance(self.settings, dict) else {}
        self.crossfade_enabled: bool = cf_settings.get("enabled", True)
        self.crossfade_duration: float = max(1.0, min(10.0, float(cf_settings.get("duration", 3.0))))
        self.dj_transition_style: str = str(cf_settings.get("style", "smooth")).lower()
        self._target_volume: int = self._volume
        self._crossfading_out: bool = False
        self._fading_in: bool = False
        self._fade_task: Optional[asyncio.Task] = None

        # AI Smart Audio Ducking ("DJ Voiceover Mode")
        duck_settings = self.settings.get("ducking", {}) if isinstance(self.settings, dict) else {}
        self.ducking_enabled: bool = bool(duck_settings.get("enabled", False))
        self.ducking_level: float = max(0.05, min(0.80, float(duck_settings.get("level", 0.25))))
        self.ducking_active: bool = False
        self._duck_task: Optional[asyncio.Task] = None

        # EBU R128 Smart Loudness Leveling ("No Ear-Bleed")
        loud_settings = self.settings.get("loudness_leveling", {}) if isinstance(self.settings, dict) else {}
        self.loudness_enabled: bool = bool(loud_settings.get("enabled", True))
        self.loudness_profile: str = str(loud_settings.get("profile", "studio")).lower()
        if self.loudness_profile not in ("studio", "club", "night"):
            self.loudness_profile = "studio"



    def __repr__(self):

        return (

            f"<Voicelink.player bot={self.bot} guildId={self.guild.id} "

            f"is_connected={self.is_connected} is_playing={self.is_playing}>"

        )



    @property
    def position(self) -> float:
        """Property which returns the player's position in a track in milliseconds"""
        if not self._current:
            return float(self._last_position or 0)

        discord_connected = bool(getattr(getattr(getattr(self.guild, "me", None), "voice", None), "channel", None))
        if not (self._is_connected or discord_connected):
            return 0

        last_pos = self._last_position if self._last_position is not None else 0
        last_upd = self._last_update if self._last_update is not None else (time.time() * 1000)

        if self.is_paused:
            return min(last_pos, getattr(self._current, "length", 0) or 0)

        difference = max(0, (time.time() * 1000) - last_upd)
        position = last_pos + difference

        trk_len = getattr(self._current, "length", 0) or 0
        if trk_len > 0 and position > trk_len:
            return trk_len

        return position

    @property
    def is_playing(self) -> bool:
        """Property which returns whether or not the player is actively playing a track."""
        discord_connected = bool(getattr(getattr(getattr(self.guild, "me", None), "voice", None), "channel", None))
        return (self._is_connected or discord_connected) and self._current is not None



    @property

    def is_connected(self) -> bool:

        """Property which returns whether or not the player is connected"""

        return self._is_connected



    @property

    def is_paused(self) -> bool:

        """Property which returns whether or not the player has a track which is paused or not."""

        return self._is_connected and self._paused



    @property

    def current(self) -> Optional[Track]:

        """Property which returns the currently playing track"""

        return self._current



    @property

    def node(self) -> Node:

        """Property which returns the node the player is connected to"""

        return self._node



    @property

    def guild(self) -> Guild:

        """Property which returns the guild associated with the player"""

        return self._guild



    @property

    def volume(self) -> int:

        """Property which returns the players current volume"""

        return self._volume



    @property

    def filters(self) -> Filters:

        """Property which returns the helper class for interacting with filters"""

        return self._filters



    @property

    def bot(self) -> Client:

        """Property which returns the bot associated with this player instance"""

        return self._bot



    @property

    def is_dead(self) -> bool:

        """Returns a bool representing whether the player is dead or not.

           A player is considered dead if it has been destroyed and removed from stored players.

        """

        return self.guild.id not in self._node._players



    @property

    def ping(self) -> float:

        """Calculates and returns the player's current ping in seconds."""

        return round(self._ping / 1000, 2)

    

    @property

    def autoplay(self) -> bool:

        """Indicates whether the player is set to autoplay."""

        return self.settings.get("autoplay", False)

    @autoplay.setter
    def autoplay(self, value: bool) -> None:
        self.settings["autoplay"] = bool(value)

    

    @property

    def data(self) -> dict:

        """Returns a dictionary containing the player's data."""

        return {

            "guild_id": self._guild.id,

            "channel_id": self.channel.id,

            "queue": {

                "tracks": [track.data for track in self.queue._queue],

                "position": self.queue._position,

                "repeat_mode": self.queue._repeat.current.name,

                "repeat_position": self.queue._repeat_position

            },

            "dj": self.dj.id,

            "is_paused": self.is_paused,

            "position": self.position,

            "autoplay": self.autoplay,
            "volume": self.volume,
            "is_247": self.is_247,
            "idle_radio_preset": self.settings.get("idle_radio_preset", "lofi"),
            "current_track_id": self.current.track_id if self.current else None,

        }

    

    @property

    def is_ipc_connected(self) -> bool:

        """Indicates whether the Inter-Process Communication (IPC) connection is active."""

        return bool(self._ipc_client and getattr(self._ipc_client, "_is_connected", False) and self._ipc_connection)

        

    def get_msg(self, *keys) -> Union[list[str], str]:

        """Retrieves a localized message or list of messages based on the given keys

           for the guild associated with this player.

        """

        return LangHandler._get_lang(self.settings.get("lang"), *keys)



    def required(self, leave: bool = False):

        """

        Calculates the number of votes required for a specific action in the voice channel.



        If `leave` is True and the channel has three members, the requirement adjusts to 2 votes.

        """

        if self.settings.get('disabled_vote'):

            return 0

        members = getattr(getattr(self, "channel", None), "members", []) or []
        human_count = sum(1 for m in members if not getattr(m, "bot", False))
        if human_count <= 0:
            return 1

        try:
            ratio = int(self.settings.get("vote_skip_ratio", 50))
        except (TypeError, ValueError):
            ratio = 50
        ratio = max(10, min(100, ratio))

        required = max(1, ceil(human_count * (ratio / 100.0)))

        if leave and human_count >= 3:

            required = max(required, 2)

        return required

    

    def is_user_join(self, user: Member):

        """Checks if a user is present in the voice channel or has 'Manage Server' permission."""

        if not self.channel:

            return bool(user.guild_permissions.manage_guild)

        if user not in self.channel.members:

            if not user.guild_permissions.manage_guild:

                return False        

        return True

    

    def is_privileged(self, user: Member, check_user_join: bool = True) -> bool:

        """

        Determines if a user has privileged access.



        Privileged access is granted if the user is in the bot access list, 

        has 'Manage Server' permission, or meets the DJ role criteria in the settings.

        Raises an exception if `check_user_join` is True and the user is not in the channel.

        """

        if user.id in Config().bot_access_user:

            return True

        

        manage_perm = user.guild_permissions.manage_guild

        if check_user_join and not self.is_user_join(user):

            raise VoicelinkException(self.get_msg('voice.connection.notInChannel').format(user.mention, self.channel.mention))

            

        if 'dj' in self.settings and self.settings['dj']:

            return manage_perm or (self.settings['dj'] in [role.id for role in user.roles])

        return self.dj.id == user.id or manage_perm

    

    def build_embed(self, current_track: Track = None):

        """Builds an embed based on the current track state."""

        ctrl = self.settings.get("default_controller") or Config().controller or DEFAULT_CONTROLLER

        if not isinstance(ctrl, dict) or not ctrl.get("embeds"):

            ctrl = DEFAULT_CONTROLLER

        

        embeds = ctrl.get("embeds") or DEFAULT_CONTROLLER["embeds"]

        mode = "active" if current_track else "inactive"

        embed_form = embeds.get(mode) or DEFAULT_CONTROLLER["embeds"][mode]

        

        embed = PlayerPlaceholder.build_embed(embed_form, self._ph)

        if not embed.title and not embed.description:

            from utils.emojis import get_emoji
            if current_track:

                embed.title = f"{get_emoji('musicbeat')} Now Playing: {current_track.title[:100]}"

                embed.description = f"**Artist:** `{current_track.author}` • **Duration:** `{current_track.formatted_length}`"

            else:

                embed.title = f"{get_emoji('whitebutterfly')} Rem — Your Anime Music Companion {get_emoji('angelwblobbored')}"

                embed.description = "Ready to play! (•ᴗ•) Connect to a voice channel and use `/play`."

        if not embed.color:

            embed.color = Config().embed_color



        # Authoritatively enforce the live Rem bot avatar for controller branding

        bot_avatar = self.bot.user.display_avatar.url if self.bot and self.bot.user else "https://rai-discord-bot.onrender.com/public/rem_avatar_static.png"

        if not current_track:

            embed.set_thumbnail(url=bot_avatar)

            if embed.footer:

                embed.set_footer(text=embed.footer.text, icon_url=bot_avatar)

        else:

            if not embed.thumbnail or not embed.thumbnail.url or 'dIFBwU7' in str(embed.thumbnail.url):

                embed.set_thumbnail(url=bot_avatar)

            if embed.footer and (not embed.footer.icon_url or 'dIFBwU7' in str(embed.footer.icon_url)):

                embed.set_footer(text=embed.footer.text, icon_url=bot_avatar)



        if embed.footer:
            embed.set_footer(text=embed.footer.text, icon_url=bot_avatar)

        if embed.url and not (isinstance(embed.url, str) and embed.url.strip().lower().startswith(('http://', 'https://'))):
            embed.url = None

        # Compact JukeBox-style Now Playing card with custom emojis
        if current_track:
            from utils.emojis import get_emoji
            embed.title = f"{get_emoji('spotifypause')} Paused" if getattr(self, "is_paused", False) else f"{get_emoji('musicbeat')} Now Playing"
            embed.color = discord.Color.from_rgb(6, 182, 212)

            dur = getattr(current_track, "length", 0) or 0
            dur_sec = max(1, int(dur / 1000))
            hrs, rem_sec = divmod(dur_sec, 3600)
            mins, secs = divmod(rem_sec, 60)
            dur_str = f"{hrs}h {mins}m" if hrs else f"{mins}:{secs:02d}"

            track_url = getattr(current_track, "uri", "") or ""
            track_title = getattr(current_track, "title", "Unknown Track")
            author = getattr(current_track, "author", "Unknown Artist")
            requester = getattr(current_track, "requester", None)
            req_mention = requester.mention if requester else "Unknown"

            vol = getattr(self, "volume", 100)
            repeat = getattr(self.queue, "repeat", "off")
            loop_str = str(repeat).capitalize() if repeat else "Off"
            auto_str = "On" if getattr(self, "autoplay", False) else "Off"
            queue_len = getattr(self.queue, "count", len(self.queue))
            queue_str = f"{queue_len}" if queue_len else "0"
            filters_obj = getattr(self, "filters", None)
            filter_names = [getattr(f, "tag", str(f)) for f in filters_obj.get_filters()] if (filters_obj and hasattr(filters_obj, "get_filters")) else []
            fx_part = f" • 🎛️ {', '.join(filter_names)}" if filter_names else ""

            title_line = f"**[{track_title}](<{track_url}>)**" if track_url else f"**{track_title}**"
            embed.description = (
                f"{title_line} — *{author}* (`{dur_str}`)\n"
                f"{get_emoji('heartweb')} {req_mention} • 🔊 {vol}% • 🔁 {loop_str} • {get_emoji('whitesparklies')} {auto_str} • {get_emoji('spotifyqueueadd')} {queue_str}{fx_part}"
            )
            if embed.footer:
                embed.set_footer(text=f"Rem 🎧 • Queue: {queue_str}", icon_url=bot_avatar)

        return embed



    async def send(self, method: RequestMethod, query: str = None, data: Union[Dict, str] = {}) -> Dict:

        """Sends an HTTP request to the node with the given method, query, and data with automatic 404 recovery."""

        uri: str = f"sessions/{self._node._session_id}/players/{self._guild.id}" + (f"?{query}" if query else "")

        try:

            return await self._node.send(method, query=uri, data=data)

        except NodeException as e:

            if "404" in str(e):

                self._logger.warning(f"Player in {self.guild.name}({self.guild.id}) received 404 from node [{self._node._identifier}]. Attempting session recovery...")

                if hasattr(self._node, "_players"):

                    self._node._players[self._guild.id] = self



                if self._voice_state.get("sessionId") and self._voice_state.get("event"):

                    evt = self._voice_state["event"]

                    channel_id = str(self.channel.id) if self.channel else (str(self.guild.me.voice.channel.id) if self.guild.me and self.guild.me.voice and self.guild.me.voice.channel else None)

                    voice_data = {

                        "token": evt.get("token"),

                        "endpoint": evt.get("endpoint"),

                        "sessionId": self._voice_state["sessionId"],

                    }

                    if channel_id:

                        voice_data["channelId"] = channel_id



                    try:

                        if method == RequestMethod.PATCH and isinstance(data, dict):

                            merged = dict(data)

                            merged["voice"] = voice_data

                            return await self._node.send(method, query=uri, data=merged)

                        else:

                            recreate_uri = f"sessions/{self._node._session_id}/players/{self._guild.id}"

                            await self._node.send(RequestMethod.PATCH, query=recreate_uri, data={"voice": voice_data})

                            return await self._node.send(method, query=uri, data=data)

                    except Exception as rec_err:

                        self._logger.warning(f"Session re-registration failed on [{self._node._identifier}]: {rec_err}")



                alt_nodes = [n for n in NodePool._nodes.values() if getattr(n, "_available", False) and n != self._node]

                if alt_nodes:

                    best_alt = alt_nodes[0]

                    self._logger.info(f"Failing over to node [{best_alt._identifier}] after 404 on [{self._node._identifier}]")

                    await self.change_node(best_alt._identifier)

                    new_uri = f"sessions/{self._node._session_id}/players/{self._guild.id}" + (f"?{query}" if query else "")

                    return await self._node.send(method, query=new_uri, data=data)

            raise

        

    async def _update_state(self, data: dict) -> None:

        """Updates the player's state based on the provided data."""

        state: dict = data.get("state")

        self._last_update = time.time() * 1000

        discord_connected = bool(getattr(getattr(getattr(self.guild, "me", None), "voice", None), "channel", None))
        self._lavalink_connected = bool(state.get("connected"))
        self._is_connected = self._lavalink_connected or discord_connected

        if state.get("position") is not None:
            self._last_position = state.get("position")

        self._ping = state.get("ping")

        if self._current and not self._lavalink_connected:
            self._disconnected_update_streak = getattr(self, "_disconnected_update_streak", 0) + 1
            streak = self._disconnected_update_streak
            if streak in (3, 15) and getattr(self, "_node", None) is not None:
                node = self._node
                node._voice_drop_events = int(getattr(node, "_voice_drop_events", 0) or 0) + 1
                node._last_voice_drop_ts = time.time()
                # Auto-quarantine a consistently voice-degraded node when an
                # alternate is available, so other players stop landing on it.
                if streak == 15:
                    alternates = [
                        n for n in NodePool._nodes.values()
                        if n is not node
                        and getattr(n, "_available", False)
                        and getattr(n, "is_connected", False)
                        and getattr(n, "is_healthy", True)
                        and not NodePool._is_voice_quarantined(n)
                    ]
                    if alternates:
                        node.is_healthy = False
                        node._voice_quarantine_until = time.time() + 90.0
                        self._logger.warning(
                            f"[VoiceAuto] Quarantined node [{getattr(node, '_identifier', '?')}] "
                            f"for 90s after guild {self.guild.id} voice-drop streak={streak}."
                        )
            if discord_connected and not self._paused and streak in (3, 15):
                self._logger.warning(
                    f"[Voice] Lavalink playerUpdate in guild {self.guild.id} on node [{getattr(self._node, '_identifier', '?')}] reports connected=False (pos={self._last_position}, ping={self._ping}, streak={streak})"
                )
            else:
                self._logger.debug(
                    f"[Voice] Lavalink playerUpdate in guild {self.guild.id} on node [{getattr(self._node, '_identifier', '?')}] reports connected=False (pos={self._last_position}, ping={self._ping}, streak={streak})"
                )
            if (
                discord_connected
                and not self._paused
                and streak == 3
                and not getattr(self, "_voice_failover_in_progress", False)
            ):
                # Lightweight recovery: re-register existing voice session on the same node
                # before attempting heavier node failover.
                voice_state = getattr(self, "_voice_state", None)
                if voice_state and voice_state.get("sessionId") and voice_state.get("event"):
                    async def _same_node_reregister():
                        try:
                            self._logger.info(
                                f"[VoiceRecovery] Re-registering voice session on [{getattr(self._node, '_identifier', '?')}] for guild {self.guild.id} after connected=False streak={streak}."
                            )
                            await self._dispatch_voice_update(voice_state)
                        except Exception as e:
                            self._logger.debug(f"[VoiceRecovery] Same-node re-register failed for guild {self.guild.id}: {e}")
                    asyncio.create_task(_same_node_reregister())
            if (
                discord_connected
                and not self._paused
                and streak >= 8
                and not getattr(self, "_voice_failover_in_progress", False)
                and (time.time() - getattr(self, "_last_voice_failover_ts", 0.0)) >= 30.0
            ):
                asyncio.create_task(self._failover_disconnected_node())
        else:
            self._disconnected_update_streak = 0

        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) update state with data {data}")

        if self.is_ipc_connected:
            await self.send_ws({
                "op": "playerUpdate",
                "lastUpdate": self._last_update,
                "isConnected": self._is_connected,
                "lastPosition": self._last_position
            })

    async def _failover_disconnected_node(self) -> None:
        """Fail over to another healthy node when the current node repeatedly reports connected=False."""
        if getattr(self, "_voice_failover_in_progress", False):
            return
        self._voice_failover_in_progress = True
        self._last_voice_failover_ts = time.time()
        track = self._current
        start_ms = int(self._last_position or 0)
        try:
            old_node = self._node
            old_id = getattr(old_node, "_identifier", "?")
            now_ts = time.time()
            if old_node is not None:
                old_node._last_error_time = now_ts
            candidates = [
                node
                for node in NodePool._nodes.values()
                if node is not old_node
                and getattr(node, "is_connected", False)
                and getattr(node, "_available", False)
                and getattr(node, "is_healthy", True)
                and (now_ts - getattr(node, "_last_error_time", 0.0)) >= 60.0
            ]
            if not candidates:
                now2 = time.time()
                last_notice = float(getattr(self, "_last_no_failover_notice_ts", 0.0) or 0.0)
                if now2 - last_notice >= 60.0:
                    self._last_no_failover_notice_ts = now2
                    self._logger.warning(
                        f"[VoiceFailover] Node [{old_id}] reported connected=False in guild {self.guild.id}, but no alternate connected node is available."
                    )
                else:
                    self._logger.debug(
                        f"[VoiceFailover] Node [{old_id}] still connected=False in guild {self.guild.id}; no alternate connected node available (suppressed)."
                    )

                # No alternate node: try re-registering voice state on the current node.
                # This recovers cases where Lavalink lost the Discord voice WS but the
                # bot is still in the channel and the node itself is otherwise usable.
                voice_state = getattr(self, "_voice_state", None)
                if (
                    voice_state
                    and voice_state.get("sessionId")
                    and voice_state.get("event")
                    and bool(getattr(getattr(getattr(self.guild, "me", None), "voice", None), "channel", None))
                ):
                    try:
                        self._logger.info(
                            f"[VoiceFailover] Re-registering voice session on current node [{old_id}] for guild {self.guild.id} (no alternate node)."
                        )
                        await self._dispatch_voice_update(voice_state)
                        # Give Lavalink a moment to report connected state.
                        await asyncio.sleep(2.0)
                        if getattr(self, "_lavalink_connected", False):
                            self._disconnected_update_streak = 0
                            return
                        # If we have a track but node still reports disconnected, try replaying on same node.
                        if track is not None and not getattr(self, "_lavalink_connected", False):
                            await self.play(track, start=start_ms)
                    except Exception as re_register_err:
                        self._logger.warning(
                            f"[VoiceFailover] Same-node voice re-register failed for guild {self.guild.id} on [{old_id}]: {re_register_err}"
                        )
                return

            candidates.sort(
                key=lambda n: (
                    1 if ".onrender.com" in (getattr(n, "_host", "") or "").lower() else 0,
                    len(getattr(n, "_players", {})),
                )
            )
            target_node = candidates[0]
            new_id = getattr(target_node, "_identifier", "?")

            try:
                if getattr(old_node, "_session_id", None):
                    await old_node.send("DELETE", query=f"sessions/{old_node._session_id}/players/{self.guild.id}")
            except Exception:
                pass

            if hasattr(old_node, "_players"):
                old_node._players.pop(self.guild.id, None)
            self._node = target_node
            if hasattr(target_node, "_players"):
                target_node._players[self.guild.id] = self
            self._disconnected_update_streak = 0

            self._logger.warning(
                f"[VoiceFailover] Switching guild {self.guild.id} from [{old_id}] to [{new_id}] after repeated connected=False updates (pos={start_ms})."
            )
            if self._voice_state.get("sessionId") and self._voice_state.get("event"):
                await self._dispatch_voice_update(self._voice_state)
            if track is not None:
                # Avoid duplicate play dispatch if the source node already recovered
                # the session while this failover was in flight.
                if self._node is target_node and not getattr(self, "_lavalink_connected", False):
                    try:
                        replay_track = await _re_resolve_track_for_node(target_node, track) or track
                        await self.play(replay_track, start=start_ms)
                    except Exception as replay_err:
                        self._logger.warning(
                            f"[VoiceFailover] Replay on [{new_id}] failed for guild {self.guild.id}: {replay_err}. Attempting same-node voice re-register."
                        )
                        # Fall back to current-node re-register instead of leaving playback dead.
                        if self._voice_state.get("sessionId") and self._voice_state.get("event"):
                            await self._dispatch_voice_update(self._voice_state)
                else:
                    self._logger.info(
                        f"[VoiceFailover] Skipping replay for guild {self.guild.id}; playback already active or node changed during failover."
                    )
        except Exception as exc:
            self._logger.warning(f"[VoiceFailover] Failed to switch node in guild {self.guild.id}: {exc}")
        finally:
            self._voice_failover_in_progress = False



    async def _dispatch_voice_update(self, voice_data: Dict[str, Any] = None):

        """Dispatches a voice update to the node."""

        state = voice_data or self._voice_state

        session_id = state.get("sessionId")

        event = state.get("event")

        if not session_id or not event:

            return



        token = event.get("token")

        endpoint = event.get("endpoint")

        if not token or not endpoint:

            return



        channel_id = str(self.channel.id) if self.channel else (str(self.guild.me.voice.channel.id) if self.guild.me and self.guild.me.voice and self.guild.me.voice.channel else None)

        data = {

            "token": token,

            "endpoint": endpoint,

            "sessionId": session_id,

        }

        if channel_id:

            data["channelId"] = channel_id

        

        await self.send(method=RequestMethod.PATCH, data={"voice": data})

        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) dispatched voice update to {endpoint}")



    async def on_voice_server_update(self, data: dict):

        """Handles a voice server update event."""

        self._voice_state["event"] = data

        await self._dispatch_voice_update()



    async def on_voice_state_update(self, data: dict):

        """Handles a voice state update event."""

        if not (channel_id := data.get("channel_id")):

            await self.teardown()

            self._voice_state.clear()

            return



        self.channel = self.guild.get_channel(int(channel_id))

        if session_id := data.get("session_id"):

            self._voice_state["sessionId"] = session_id

        await self._dispatch_voice_update()



    async def _dispatch_event(self, data: dict):

        """Dispatches an event based on the type of event data received."""

        event_type = data.get("type")
        if event_type == "SegmentsLoaded":
            await self._handle_sponsorblock_segments(data.get("segments") or [])
            return
        if event_type == "SegmentSkipped":
            return

        event_class = getattr(events, event_type, None) if isinstance(event_type, str) else None

        # Lavalink forks/plugins may emit events unknown to this Voicelink build
        # (for example PlayerConnectedEvent). Ignore them safely instead of
        # crashing the websocket event task and interrupting subsequent playback.
        if not callable(event_class):
            self._logger.warning(
                "Ignoring unsupported Voicelink event type %r from node %s",
                event_type,
                getattr(self._node, "_identifier", "unknown"),
            )
            return

        event: VoicelinkEvent = event_class(data, self)



        if isinstance(event, TrackEndEvent):

            if event.reason == "loadFailed":

                if hasattr(self, "_node") and self._node:

                    self._node._last_error_time = time.time()

                self._logger.warning(f"TrackEndEvent loadFailed on node {getattr(self._node, '_identifier', '')}; marked node for failover.")

            if event.reason != "replaced":
                self._current = None

        

        if isinstance(event, TrackExceptionEvent) and event.exception["message"] == "This content isn’t available.":

            if self._node.yt_ratelimit:

                await self._node.yt_ratelimit.flag_active_token()



        event.dispatch(self._bot)



        if isinstance(event, TrackStartEvent):

            self._ending_track = self._current



        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) dispatched event {event_type}.")



    async def do_next(self):

        """Processes the next track in the queue."""

        if getattr(self, "_processing_next", False) or self._current or self.is_playing or not self.channel:

            return

        

        self._processing_next = True

        try:

            track = None

            while True:

                if self._current or self.is_playing or not self.channel:

                    return

                

                if self._paused:

                    self._paused = False



                if self._track_is_stuck:

                    await asyncio.sleep(0.05)

                    self._track_is_stuck = False



                if not self.guild.me.voice:

                    await self.connect(timeout=0.0, reconnect=True)

                

                self.pause_votes.clear()

                self.resume_votes.clear()

                self.skip_votes.clear()

                self.previous_votes.clear()

                self.shuffle_votes.clear()

                self.stop_votes.clear()



                track = self.queue.get()

                # Pre-play node health gate: if the current node has recent voice drops,
                # try to switch to a healthier node from the pool before starting playback.
                if getattr(self, "_node", None) is not None:
                    node = self._node
                    last_drop = float(getattr(node, "_last_voice_drop_ts", 0.0) or 0.0)
                    if (time.time() - last_drop) < 120.0 and getattr(node, "_voice_drop_events", 0) >= 2:
                        # Attempt failover to a node with zero recent voice drops
                        from voicelink.pool import NodePool
                        better = NodePool.get_best_node(algorithm=NodeAlgorithm.latency)
                        if better is not None and better._identifier != getattr(node, "_identifier", None):
                            self._logger.warning(
                                f"[PrePlayGate] Node [{getattr(node, '_identifier', '?')}] has recent voice drops "
                                f"(events={getattr(node, '_voice_drop_events', 0)}, age={int(time.time() - last_drop)}s); "
                                f"switching to [{getattr(better, '_identifier', '?')}]"
                            )
                            self._node = better
                            # Reset the track's node reference so the PATCH goes to the new node
                            track._node = better

                if not track:

                    if self.autoplay and await self.get_recommendations():

                        continue

                    if self.queue.is_empty:

                        if self.is_247:

                            await self._play_idle_radio()
                            return
                        else:

                            self._schedule_inactive_cleanup_timer()
                            asyncio.create_task(self.prompt_auto_dj())

                    self.stop_progress_ticker()
                    await self.invoke_controller()
                    await self.update_voice_status(remove_status=True)
                    return

                else:

                    try:
                        # Volume Safety & Smart Volume Normalization (Feature 10)
                        if self.volume <= 0:
                            await self.set_volume(80)
                        await self._apply_smart_volume_normalization(track)
                        await self.play(track, start=track.position)
                        self._consecutive_play_failures = 0
                    except Exception as e:
                        if is_temporary_node_error(e):
                            # A node outage is temporary: keep the requested
                            # track at the front of the queue for automatic
                            # replay after recovery instead of silently
                            # skipping it.
                            try:
                                self.queue.put_at_front(track)
                            except Exception:
                                pass
                            self._consecutive_play_failures = 0
                            self.stop_progress_ticker()
                            self._logger.warning(
                                f"[Recovery] Guild {self.guild.id}: kept "
                                f"'{getattr(track, 'title', 'track')}' in queue "
                                f"while the audio node recovers."
                            )
                            return
                        consecutive = getattr(self, "_consecutive_play_failures", 0) + 1
                        self._consecutive_play_failures = consecutive
                        self._logger.error(f"Something went wrong while playing music in {self.guild.name}({self.guild.id})", exc_info=e)
                        if getattr(self, "context", None):
                            try:
                                await self.context.send(f"❌ **Playback Failed:** Failed to start `{getattr(track, 'title', 'Track')}`: {e}", delete_after=10)
                            except Exception:
                                pass
                        if consecutive >= 3:
                            self._logger.warning(f"Rapid skip cascade detected in {self.guild.id} after {consecutive} failures. Switching player to healthy fallback node.")
                            self._consecutive_play_failures = 0
                            from .pool import NodePool
                            alt_nodes = [n for n in NodePool._nodes.values() if getattr(n, "_available", False) and getattr(n, "is_connected", False) and n != self._node and (time.time() - getattr(n, "_last_error_time", 0.0)) > 60]
                            if alt_nodes:
                                try:
                                    await self.change_node(alt_nodes[0]._identifier)
                                    # Seamlessly retry playing the current track on the newly connected node!
                                    try:
                                        search_q = f"ytmsearch:{track.title} {track.author}"
                                        cands = await self._node.get_tracks(search_q, requester=getattr(track, "requester", None))
                                        if cands:
                                            new_t = cands[0] if isinstance(cands, list) else cands
                                            await self.play(new_t, start=track.position)
                                            self._consecutive_play_failures = 0
                                            break
                                    except Exception:
                                        pass
                                except Exception as fn_err:
                                    self._logger.debug(f"change_node fallback error: {fn_err}")
                            await asyncio.sleep(0.5)

                            # Halt rapid cascade so remaining queue is preserved
                            self.stop_progress_ticker()
                            await self.invoke_controller()
                            await self.update_voice_status()
                            return

                        # Do not announce a failed track as Now Playing or leave it
                        # as the active item. Move on to the next queued item instead.
                        continue

                    if not getattr(getattr(track, "requester", None), "bot", False):

                        self._bot.loop.create_task(MongoDBHandler.update_user(track.requester.id, {

                            "$push": {"history": {"$each": [track.track_id], "$slice": -25}}

                        }))

                    break

            # Pre-fetch Spotify-style Autoplay recommendations while current track plays for 0-gap transitions
            if self.autoplay and self.queue.count <= 1 and track is not None:
                asyncio.create_task(self.get_recommendations(track=track))

            asyncio.create_task(self._ensure_premium_vc_bitrate())
            if track is not None:
                asyncio.create_task(self._apply_mood_auto_fx(track))
                if not getattr(track, "position", 0):
                    asyncio.create_task(self._fade_in_playback())
            asyncio.create_task(self.invoke_controller())
            self.start_progress_ticker()
            asyncio.create_task(self.update_voice_status())



            # Realtime Gateway telemetry broadcast to connected Web Dashboard & Frontends

            try:

                from web.realtime import RealtimeGateway

                rt = RealtimeGateway.get_instance()

                if rt:

                    self._bot.loop.create_task(rt.broadcast("MUSIC_UPDATED", {

                        "guild_id": str(self.guild.id),

                        "track": getattr(track, "title", None) if track else None,

                        "action": "TRACK_START" if track else "IDLE",

                    }))

            except Exception:

                pass



            if self.is_ipc_connected:

                await self.send_ws({

                    "op": "trackUpdate", 

                    "currentQueuePosition": self.queue._position if track else self.queue._position + 1,

                    "trackId": track.track_id if track else None,

                    "isPaused": self._paused

                })

        finally:

            self._processing_next = False



    @staticmethod
    def _track_controller_key(track):
        if track is None:
            return "idle"
        return getattr(track, "track_id", None) or getattr(track, "uri", None) or getattr(track, "title", None) or "unknown"

    @staticmethod
    def _is_rate_limit_error(exc: Exception) -> tuple[bool, float]:
        status = getattr(exc, "status", None)
        if status == 429 or "429" in str(exc) or "Too Many Requests" in str(exc):
            retry_after = getattr(exc, "retry_after", None)
            try:
                delay = float(retry_after) if retry_after is not None else 15.0
            except (TypeError, ValueError):
                delay = 15.0
            return True, max(5.0, min(delay, 120.0))
        return False, 0.0

    async def _send_controller_message(self, embed, view, vc_chat, target_ctx, text_channel):
        """Send a new controller message with fallback channels, halting immediately on Discord 429."""
        guild_name = getattr(getattr(self, "guild", None), "name", "unknown")

        if vc_chat:
            try:
                send_kwargs = {"view": view} if embed is None else {"embed": embed, "view": view}
                return await vc_chat.send(**send_kwargs)
            except Exception as e:
                is_rl, retry_after = self._is_rate_limit_error(e)
                if is_rl:
                    self._controller_rate_limited_until = time.monotonic() + retry_after
                    self._logger.warning(
                        f"Posting controller to vc_chat #{getattr(vc_chat, 'name', 'vc')} rate-limited (429) in {guild_name}; pausing controller updates for {retry_after:.1f}s"
                    )
                    return None
                self._logger.warning(f"Posting controller to vc_chat #{getattr(vc_chat, 'name', 'vc')} failed ({e}), falling back to target_ctx")

        if target_ctx and embed is not None:
            try:
                sent = await dispatch_message(target_ctx, content=embed, view=view, delete_after=None, requires_fetch=True)
                if sent:
                    return sent
            except Exception as e:
                is_rl, retry_after = self._is_rate_limit_error(e)
                if is_rl:
                    self._controller_rate_limited_until = time.monotonic() + retry_after
                    self._logger.warning(
                        f"dispatch_message via target_ctx rate-limited (429) in {guild_name}; pausing controller updates for {retry_after:.1f}s"
                    )
                    return None
                self._logger.warning(f"dispatch_message via target_ctx failed ({e}), falling back to direct channel send")

        if text_channel:
            try:
                send_kwargs = {"view": view} if embed is None else {"embed": embed, "view": view}
                return await text_channel.send(**send_kwargs)
            except Exception as e:
                is_rl, retry_after = self._is_rate_limit_error(e)
                if is_rl:
                    self._controller_rate_limited_until = time.monotonic() + retry_after
                    self._logger.warning(
                        f"Direct controller send rate-limited (429) in {guild_name}; pausing controller updates for {retry_after:.1f}s"
                    )
                    return None
                raise
        return None

    async def invoke_controller(self, current_track=None, *, repost: bool = False):
        """Sends or updates the music controller message in the designated channel."""
        voice_ch = self.channel or (self.guild.me.voice.channel if self.guild and self.guild.me and self.guild.me.voice else None)

        if not self.settings.get('controller', True) or not voice_ch:
            return

        now = time.monotonic()
        if now < getattr(self, "_controller_rate_limited_until", 0.0):
            return

        target_track = current_track if current_track is not None else self.current
        track_key = self._track_controller_key(target_track)

        # Do not drop a track-start refresh when another controller edit is in flight,
        # but ignore duplicate triggers for the exact same track.
        if getattr(self, "_updating", False):
            if track_key != getattr(self, "_updating_track_key", None):
                self._pending_controller_track = target_track
                self._pending_controller_repost = getattr(self, "_pending_controller_repost", False) or repost
            return

        if (
            track_key == getattr(self, "_last_controller_track_key", None)
            and (now - getattr(self, "_last_controller_invoke_ts", 0.0)) < 2.5
            and (not repost or track_key == getattr(self, "_last_controller_repost_key", None))
        ):
            return

        self._updating = True
        self._updating_track_key = track_key
        self._last_controller_track_key = track_key
        self._last_controller_invoke_ts = now
        if repost:
            self._last_controller_repost_key = track_key

        try:
            current_track = target_track
            if current_track is not None:
                embed = None
                view = InteractiveLayoutController(self, current_track)
            else:
                embed, view = self.build_embed(None), InteractiveController(self)
                if not embed.color:
                    embed.color = Config().embed_color

            edit_kwargs = {"view": view} if embed is None else {"embed": embed, "view": view}

            # Edit in place for button/state refreshes; repost at bottom on track start (repost=True)
            # unless pinned in a dedicated music_request_channel.
            should_repost = bool(repost and not self.settings.get("music_request_channel"))
            if self.controller and not should_repost:
                try:
                    await self.controller.edit(**edit_kwargs)
                    return
                except errors.NotFound:
                    self.controller = None
                except Exception as e:
                    is_rl, retry_after = self._is_rate_limit_error(e)
                    if is_rl:
                        self._controller_rate_limited_until = time.monotonic() + retry_after
                        self._logger.warning(
                            f"Editing controller rate-limited (429) in {self.guild.name}; pausing controller updates for {retry_after:.1f}s"
                        )
                        return
                    self._logger.debug(f"Could not edit controller in place: {e}")
                    self.controller = None
            elif self.controller and should_repost:
                try:
                    await self.controller.delete()
                except errors.NotFound:
                    pass
                except Exception as e:
                    is_rl, retry_after = self._is_rate_limit_error(e)
                    if is_rl:
                        self._controller_rate_limited_until = time.monotonic() + retry_after
                        self._logger.warning(
                            f"Deleting old controller rate-limited (429) in {self.guild.name}; pausing controller updates for {retry_after:.1f}s"
                        )
                        return
                self.controller = None



            # Prioritize voice channel integrated text chat so controls post directly into the VC chat

            vc_chat = self.channel if (self.channel and hasattr(self.channel, "send") and hasattr(self.channel, "permissions_for") and getattr(self.channel.permissions_for(self.guild.me), "send_messages", False)) else None

            target_ctx = self.context

            text_channel = vc_chat or getattr(target_ctx, "channel", None)

            if not text_channel and self.guild:

                text_channel = self.guild.system_channel or next((c for c in self.guild.text_channels if c.permissions_for(self.guild.me).send_messages), None)

            if target_ctx and text_channel and hasattr(target_ctx, "channel") and target_ctx.channel != text_channel:

                try:

                    target_ctx.channel = text_channel

                except Exception:

                    pass



            if not self.controller:

                if request_channel_data := self.settings.get("music_request_channel"):

                    if channel := self.bot.get_channel(request_channel_data.get("text_channel_id")):

                        try:

                            self.controller = await channel.fetch_message(request_channel_data.get("controller_msg_id"))

                            await self.controller.edit(**edit_kwargs)

                        except errors.NotFound:

                            self.controller = None

                

                # Send a new controller message directly into the voice channel's integrated text chat if available

                if not self.controller:
                    self.controller = await self._send_controller_message(embed, view, vc_chat, target_ctx, text_channel)



            elif not await self.is_position_fresh():

                try:

                    await self.controller.delete()

                except errors.NotFound:

                    self.controller = None

                    

                self.controller = await self._send_controller_message(embed, view, vc_chat, target_ctx, text_channel)



            else:

                await self.controller.edit(**edit_kwargs)



            if self.controller:
                self._logger.info(f"Music controller active for {self.guild.name} in #{getattr(self.controller.channel, 'name', 'unknown')}")
                if self.is_playing and not self.is_paused:
                    self.start_progress_ticker()

        

        except errors.Forbidden:

            self._logger.warning(f"Missing permission to update the music controller on {self.guild.name}({self.guild.id})")



        except Exception as e:
            is_rl, retry_after = self._is_rate_limit_error(e)
            if is_rl:
                self._controller_rate_limited_until = time.monotonic() + retry_after
                self._logger.warning(
                    f"Music controller rate-limited (429) in {self.guild.name}; pausing controller updates for {retry_after:.1f}s"
                )
            else:
                self._logger.error(f"Something went wrong while sending music controller to {self.guild.name}({self.guild.id})", exc_info=e)

        finally:
            self._updating = False
            self._updating_track_key = None

            pending_track = getattr(self, "_pending_controller_track", None)
            pending_repost = getattr(self, "_pending_controller_repost", False)

            self._pending_controller_track = None
            self._pending_controller_repost = False

            if (
                pending_track is not None
                and self._track_controller_key(pending_track) != track_key
                and time.monotonic() >= getattr(self, "_controller_rate_limited_until", 0.0)
            ):
                await self.invoke_controller(current_track=pending_track, repost=pending_repost)

    def start_progress_ticker(self):
        """Starts a background ticker to periodically auto-update the progress scrubber in the controller embed."""
        if getattr(self, "_progress_updater_task", None) and not self._progress_updater_task.done():
            return
        loop = getattr(getattr(self, "bot", None), "loop", None)
        if loop and hasattr(loop, "create_task") and getattr(loop, "is_running", lambda: False)():
            self._progress_updater_task = loop.create_task(self._progress_ticker_loop())

    def stop_progress_ticker(self):
        """Stops the progress auto-updater."""
        task = getattr(self, "_progress_updater_task", None)
        if task:
            if not task.done():
                task.cancel()
            self._progress_updater_task = None

    async def _start_fade_out(self):
        """Gradually fades out the current track as it nears completion, adding DJ transition flair."""
        if getattr(self, "_crossfading_out", False) or getattr(self, "_fading_in", False):
            return
        if not getattr(self, "crossfade_enabled", True) or getattr(self, "dj_transition_style", "smooth") == "off":
            return
        self._crossfading_out = True
        base_vol = getattr(self, "_target_volume", 80) or getattr(self, "_volume", 80) or 80
        dur = getattr(self, "crossfade_duration", 3.0)
        multipliers = [0.75, 0.50, 0.30, 0.15]
        step_interval = max(0.1, dur / len(multipliers))

        try:
            for mult in multipliers:
                if not self.is_playing or not getattr(self, "_crossfading_out", False):
                    break
                step_vol = max(10, int(base_vol * mult))
                try:
                    await self.send(method=RequestMethod.PATCH, data={"volume": step_vol})
                    self._volume = step_vol
                except Exception:
                    pass

                # DJ Scratch or Riser effect at the tail of the fade-out
                if mult == 0.15 and getattr(self, "dj_transition_style", "smooth") == "scratch":
                    try:
                        await self.send(method=RequestMethod.PATCH, data={"filters": {"timescale": {"pitch": 0.8, "speed": 0.85, "rate": 1.0}}})
                    except Exception:
                        pass
                elif mult == 0.15 and getattr(self, "dj_transition_style", "smooth") == "riser":
                    try:
                        await self.send(method=RequestMethod.PATCH, data={"filters": {"timescale": {"pitch": 1.25, "speed": 1.05, "rate": 1.0}}})
                    except Exception:
                        pass

                await asyncio.sleep(step_interval)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self._logger.debug(f"[Crossfade] Fade-out error: {e}")

    async def _start_fade_in(self):
        """Smoothly ramps volume up on an incoming track, completing continuous DJ crossfade & loudness leveling."""
        base_target = getattr(self, "_target_volume", 80) or 80
        comp = self.get_source_loudness_compensation() if getattr(self, "loudness_enabled", True) else 1.0
        if getattr(self, "ducking_active", False):
            comp *= getattr(self, "ducking_level", 0.25)
        target_vol = max(5, min(500, int(base_target * comp)))

        if not getattr(self, "crossfade_enabled", True) or getattr(self, "dj_transition_style", "smooth") == "off":
            await self.set_volume(base_target)
            return

        self._fading_in = True
        dur = min(3.0, getattr(self, "crossfade_duration", 3.0))
        multipliers = [0.35, 0.60, 0.85, 1.00]
        step_interval = max(0.1, dur / len(multipliers))

        try:
            for mult in multipliers:
                if not self.is_playing:
                    break
                step_vol = max(10, min(500, int(target_vol * mult)))
                try:
                    await self.send(method=RequestMethod.PATCH, data={"volume": step_vol})
                    self._volume = step_vol
                except Exception:
                    pass
                await asyncio.sleep(step_interval)

            self._volume = target_vol
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self._logger.debug(f"[Crossfade] Fade-in error: {e}")
        finally:
            self._fading_in = False
            self._crossfading_out = False

    async def set_crossfade(self, enabled: bool, duration: float = 3.0, style: str = "smooth"):
        """Configures real-time audio crossfading and DJ transitions."""
        self.crossfade_enabled = bool(enabled)
        self.crossfade_duration = max(1.0, min(10.0, float(duration)))
        valid_style = str(style).lower().strip()
        self.dj_transition_style = valid_style if valid_style in ("smooth", "scratch", "riser", "off") else "smooth"
        self.settings["crossfade"] = {
            "enabled": self.crossfade_enabled,
            "duration": self.crossfade_duration,
            "style": self.dj_transition_style,
        }
        try:
            from voicelink import MongoDBHandler
            await MongoDBHandler.update_settings(self.guild.id, {"$set": {"crossfade": self.settings["crossfade"]}})
        except Exception:
            pass
        return self.settings["crossfade"]

    async def duck_audio(self, active: bool, duration: float = 0.2):
        """
        AI Smart Audio Ducking ('DJ Voiceover Mode').
        When active=True, smoothly attenuates volume to ducking_level (e.g. 25%) so voices are heard clearly.
        When active=False, smoothly restores volume back to target volume.
        """
        if getattr(self, "ducking_active", False) == active:
            return

        self.ducking_active = active
        if not self.is_playing or not getattr(self, "node", None):
            return

        if self._duck_task and not self._duck_task.done():
            self._duck_task.cancel()

        self._duck_task = asyncio.create_task(self._run_duck_transition(active, duration))

    async def _run_duck_transition(self, active: bool, duration: float = 0.2):
        try:
            comp = self.get_source_loudness_compensation() if getattr(self, "loudness_enabled", True) else 1.0
            target_vol = int((getattr(self, "_target_volume", None) or getattr(self, "_volume", None) or 80) * comp)
            ducked_vol = max(5, int(target_vol * getattr(self, "ducking_level", 0.25)))
            start_vol = self._volume
            dest_vol = ducked_vol if active else target_vol
            steps = 4
            step_delay = max(0.02, duration / steps)

            for i in range(1, steps + 1):
                interp_vol = int(start_vol + (dest_vol - start_vol) * (i / steps))
                try:
                    await self.send(method=RequestMethod.PATCH, data={"volume": interp_vol})
                    self._volume = interp_vol
                except Exception:
                    pass
                await asyncio.sleep(step_delay)

            self._volume = dest_vol
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self._logger.debug(f"[Ducking] Transition error: {e}")

    async def set_ducking(self, enabled: bool, level: float = 0.25):
        """Configures AI Smart Audio Ducking."""
        self.ducking_enabled = bool(enabled)
        self.ducking_level = max(0.05, min(0.80, float(level)))
        self.settings["ducking"] = {
            "enabled": self.ducking_enabled,
            "level": self.ducking_level
        }
        if not self.ducking_enabled and getattr(self, "ducking_active", False):
            await self.duck_audio(False, duration=0.15)
        try:
            from voicelink import MongoDBHandler
            await MongoDBHandler.update_settings(self.guild.id, {"$set": {"ducking": self.settings["ducking"]}})
        except Exception:
            pass
        return self.settings["ducking"]

    def get_source_loudness_compensation(self, track: Any = None) -> float:
        """
        EBU R128 Smart Loudness Leveling.
        Calculates source-based perceived loudness compensation factor to prevent ear-bleed volume spikes.
        Standard targets:
          - Studio: -14 LUFS (Industry standard, 1.0x factor)
          - Club: -11 LUFS (Energetic & punchy, 1.15x factor)
          - Night: -20 LUFS (Gentle ear-protection, 0.65x factor)
        """
        if not getattr(self, "loudness_enabled", True):
            return 1.0

        profile = getattr(self, "loudness_profile", "studio")
        profile_mult = 1.0
        if profile == "club":
            profile_mult = 1.15
        elif profile == "night":
            profile_mult = 0.65

        t = track or self.current
        if not t:
            return profile_mult

        source = str(getattr(t, "source", "")).lower()
        uri = str(getattr(t, "uri", "")).lower()

        # YouTube audio tracks often peak very hot (-7 to -10 LUFS) compared to studio master (-14 LUFS)
        source_factor = 1.0
        if "youtube" in source or "youtu.be" in uri or "youtube" in uri:
            source_factor = 0.88  # -2.5 dB leveling
        elif "soundcloud" in source or "soundcloud" in uri:
            source_factor = 0.92  # -1.5 dB leveling
        elif "spotify" in source or "spotify" in uri:
            source_factor = 1.00  # Spotify is already -14 LUFS normalized
        elif "apple" in source:
            source_factor = 1.05  # Apple Music is -16 LUFS

        total_comp = round(source_factor * profile_mult, 2)
        return max(0.20, min(1.30, total_comp))

    async def set_loudness_leveling(self, enabled: bool, profile: str = "studio"):
        """Configures EBU R128 Smart Loudness Leveling."""
        self.loudness_enabled = bool(enabled)
        valid_profile = str(profile).lower().strip()
        self.loudness_profile = valid_profile if valid_profile in ("studio", "club", "night") else "studio"
        self.settings["loudness_leveling"] = {
            "enabled": self.loudness_enabled,
            "profile": self.loudness_profile
        }
        try:
            from voicelink import MongoDBHandler
            await MongoDBHandler.update_settings(self.guild.id, {"$set": {"loudness_leveling": self.settings["loudness_leveling"]}})
        except Exception:
            pass

        # If currently playing and not ducked, recalibrate current volume smoothly
        if self.is_playing and not getattr(self, "ducking_active", False) and getattr(self, "node", None):
            try:
                comp = self.get_source_loudness_compensation()
                target_vol = int((getattr(self, "_target_volume", None) or getattr(self, "_volume", None) or 80) * comp)
                vol_int = max(0, min(500, target_vol))
                await self.send(method=RequestMethod.PATCH, data={"volume": vol_int})
                self._volume = vol_int
            except Exception as e:
                self._logger.debug(f"[Loudness] Volume recalibration notice: {e}")

        return self.settings["loudness_leveling"]

    async def _progress_ticker_loop(self):
        """Periodically refreshes the elapsed time and scrubber bar on the controller message, and triggers crossfade."""
        try:
            last_edit_time = 0.0
            while (self.is_playing or self.current) and not getattr(self, "_is_dead", False):
                await asyncio.sleep(1.0)
                if not self.current or self.is_paused:
                    continue

                # Crossfade & DJ Transition: Check if current track is nearing its end
                curr = self.current
                if curr and getattr(self, "crossfade_enabled", True) and not getattr(self, "_crossfading_out", False):
                    dur_ms = getattr(curr, "length", 0) or 0
                    if dur_ms > 15000:
                        pos_ms = getattr(self, "position", 0) or 0
                        fade_threshold_ms = dur_ms - int(getattr(self, "crossfade_duration", 3.0) * 1000)
                        if pos_ms >= fade_threshold_ms:
                            loop = getattr(getattr(self, "bot", None), "loop", None)
                            if loop and hasattr(loop, "create_task"):
                                loop.create_task(self._start_fade_out())

                now = time.time()
                if (now - last_edit_time) < 15.0 or not self.controller or getattr(self, "_updating", False):
                    continue

                try:
                    embed = self.build_embed(self.current)
                    if not embed.color:
                        embed.color = Config().embed_color
                    await self.controller.edit(embed=embed)
                    last_edit_time = time.time()
                except errors.NotFound:
                    self.controller = None
                    break
                except errors.HTTPException as e:
                    if getattr(e, "status", None) == 429:
                        last_edit_time = time.time() + 15.0
                        await asyncio.sleep(5)
                    continue
                except Exception as e:
                    self._logger.debug(f"[ProgressTicker] Transient edit error: {e}")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            self._logger.debug(f"[ProgressTicker] Loop ended with: {e}")



    async def is_position_fresh(self):

        """Checks if the current controller message is among the most recent messages."""

        try:

            if not self.controller:

                return False

            # If voice channel text chat is available but controller is posted elsewhere, refresh it into VC chat

            if self.channel and hasattr(self.channel, "id") and getattr(self.controller.channel, "id", None) != self.channel.id:

                if hasattr(self.channel, "permissions_for") and getattr(self.channel.permissions_for(self.guild.me), "send_messages", False):

                    return False

            channel = getattr(self.controller, "channel", None) or getattr(self.context, "channel", None)

            if not channel:

                return False

            async for message in channel.history(limit=5):

                if message.id == self.controller.id:

                    return True

        except:

            pass



        return False

    

    async def teardown(self):

        """Cleans up the player and associated resources."""

        self.stop_progress_ticker()

        try:

            await MongoDBHandler.update_settings(self.guild.id, {"$set": {

                "last_active": (timeNow := round(time.time())), 

                "played_time": round(self.settings.get("played_time", 0) + ((timeNow - self.joinTime) / 60), 2)

            }})

            

            if self.is_ipc_connected:

                await self.send_ws({"op": "playerClose"})

        except:

            pass



        try:

            await self.update_voice_status(remove_status=True)

            self._cancel_inactive_cleanup_timer()

            if self.controller:

                if self.controller.id == self.settings.get("music_request_channel", {}).get("controller_msg_id"):

                    await self.controller.edit(embed=self.build_embed(), view=None)

                else: 

                    await self.controller.delete()

        except:

            pass



        try:

            await self.destroy()

        except:

            pass



    async def get_tracks(

        self,

        query: str,

        *,

        requester: Optional[Union[Member, User]] = None,

        search_type: SearchType = None

    ) -> Union[List[Track], Playlist]:

        """Fetches tracks from Lavalink with automatic multi-node failover and Spotify metadata resolution."""

        if requester is None:

            requester = getattr(getattr(self, "guild", None), "me", getattr(getattr(self, "_bot", None), "user", None))



        if not search_type:

            search_type = Config().search_platform



        from .pool import NodePool

        from .exceptions import NodeException, NodeNotAvailable, TrackLoadError, NoNodesAvailable

        from music_bot.services.spotify_service import SPOTIFY_URL_REGEX, SpotifyService

        is_spotify = bool(SPOTIFY_URL_REGEX.search(query)) if query else False
        if is_spotify:
            try:
                sp_match = SpotifyService.match_spotify_link(query)
                if sp_match:
                    query = SpotifyService.get_canonical_url(sp_match[0], sp_match[1])
            except Exception:
                pass



        candidates = []
        # Priority 1: Current node if connected and available
        if (
            getattr(self, '_node', None)
            and getattr(self._node, 'is_connected', False)
            and getattr(self._node, '_available', False)
        ):
            candidates.append(self._node)

        # Priority 2: Other nodes that are connected and available
        for n in NodePool._nodes.values():
            if (
                getattr(n, 'is_connected', False)
                and getattr(n, '_available', False)
                and n not in candidates
            ):
                candidates.append(n)

        # Priority 3: Nodes that are connected (grace period in send will wait for handshake)
        if not candidates:
            if (
                getattr(self, '_node', None)
                and getattr(self._node, 'is_connected', False)
                and self._node not in candidates
            ):
                candidates.append(self._node)
            for n in NodePool._nodes.values():
                if getattr(n, 'is_connected', False) and n not in candidates:
                    candidates.append(n)

        # Priority 4: Nodes marked available
        if not candidates:
            for n in NodePool._nodes.values():
                if getattr(n, '_available', False) and n not in candidates:
                    candidates.append(n)

        if not candidates:
            raise NoNodesAvailable('No audio streaming nodes are currently connected.')

        candidates.sort(key=lambda n: (
            0 if getattr(n, "is_healthy", True) else 1,
            1 if str(getattr(n, "_host", "")).endswith(".onrender.com") else 0,
            float(getattr(n, "latency_ms", 50.0) or 50.0),
        ))

        last_err = None

        for node in candidates:

            try:

                tracks = await node.get_tracks(query, requester=requester, search_type=search_type)

                if tracks:

                    if node != self._node:

                        self._logger.info(f"Lavalink node failover: switched player to [{node._identifier}]")

                        old_node = self._node

                        if old_node and hasattr(old_node, "_players"):

                            old_node._players.pop(self.guild.id, None)

                        self._node = node

                        if hasattr(self._node, "_players"):

                            self._node._players[self.guild.id] = self

                        if self._voice_state:

                            try:

                                await self._dispatch_voice_update(self._voice_state)

                            except Exception as ve:

                                self._logger.warning(f"Voice state dispatch during failover failed: {ve}")

                    return tracks

            except (NodeException, NodeNotAvailable, TrackLoadError) as e:

                last_err = e

                self._logger.warning(f"Node [{node._identifier}] failed get_tracks: {e}. Trying fallback node...")

                continue

            except Exception as e:

                last_err = e

                self._logger.warning(f"Node [{node._identifier}] unexpected error: {e}. Trying fallback node...")

                continue



        if is_spotify:

            try:

                self._logger.info(f"[SpotifyFallback] Attempting player metadata resolution for '{query}'...")

                return await self._resolve_spotify_fallback(query, requester=requester, candidates=candidates)

            except Exception as sp_err:

                self._logger.warning(f"[SpotifyFallback] Player resolution failed: {sp_err}")

                last_err = sp_err

        # Multi-platform search fallback for plain-text queries (ytmsearch -> scsearch)
        if query and not query.startswith(("http://", "https://")) and not is_spotify:
            for fallback_type in (SearchType.YOUTUBE_MUSIC, SearchType.SOUNDCLOUD):
                if fallback_type == search_type:
                    continue
                for node in candidates:
                    try:
                        tracks = await node.get_tracks(query, requester=requester, search_type=fallback_type)
                        if tracks:
                            self._logger.info(f"[ResolverFallback] Resolved '{query}' via {fallback_type.name} on [{node._identifier}]")
                            return tracks
                    except Exception:
                        continue

        if last_err:

            raise last_err

        return None



    async def _resolve_spotify_fallback(

        self,

        query: str,

        *,

        requester: Optional[Union[Member, User]] = None,

        candidates: Optional[list] = None

    ) -> Union[List[Track], Playlist]:

        """Resolves Spotify metadata to playable audio streams with order preservation and error resilience."""

        from music_bot.services.spotify_service import SpotifyService, SpotifyTrack, SpotifyCollection

        from .exceptions import TrackLoadError

        from .objects import Playlist



        meta = await SpotifyService.resolve_url(query)

        if not meta:

            raise TrackLoadError("Could not resolve Spotify URL. The track, album, or playlist may be invalid, deleted, or private.")



        from .pool import NodePool
        active_nodes = []
        if candidates:
            active_nodes.extend([n for n in candidates if getattr(n, "is_connected", False) and getattr(n, "_available", False)])
        for n in NodePool._nodes.values():
            if getattr(n, "is_connected", False) and getattr(n, "_available", False) and n not in active_nodes:
                active_nodes.append(n)
        if not active_nodes:
            active_nodes = [n for n in NodePool._nodes.values() if getattr(n, "is_connected", False)]
        if not active_nodes:
            active_nodes = list(NodePool._nodes.values())

        async def _search_candidates(raw_query: str) -> Optional[List[Track]]:
            for n in active_nodes:
                try:
                    res = await n.get_tracks(raw_query, requester=requester)
                    if res:
                        return res if isinstance(res, list) else (res.tracks if hasattr(res, "tracks") else [res])
                except Exception:
                    continue

            # Fallback to AudioResolver to locate direct stream URL across providers
            try:
                from music_bot.services.resolver_service import AudioResolver
                clean_q = raw_query.split(":", 1)[1] if ":" in raw_query else raw_query
                res_list = await AudioResolver.search(clean_q, limit=1)
                if res_list and res_list[0].get("url"):
                    for n in active_nodes:
                        try:
                            direct_res = await n.get_tracks(res_list[0]["url"], requester=requester)
                            if direct_res:
                                return direct_res if isinstance(direct_res, list) else (direct_res.tracks if hasattr(direct_res, "tracks") else [direct_res])
                        except Exception:
                            continue
            except Exception:
                pass

            return None



        if isinstance(meta, SpotifyTrack):

            found_tracks = None

            for prefix in ("ytsearch:", "scsearch:"):

                found_tracks = await _search_candidates(f"{prefix}{meta.search_query}")

                if found_tracks:

                    break



            if not found_tracks:

                raise TrackLoadError(f"Could not find a playable audio stream for Spotify track '{meta.title}' by '{meta.artist}'.")



            best_track = found_tracks[0]

            best_track.title = meta.title

            best_track.author = meta.artist

            best_track.uri = meta.url or best_track.uri

            if meta.thumbnail_url:

                best_track.thumbnail = meta.thumbnail_url

            if requester:

                best_track.requester = requester

            return [best_track]



        elif isinstance(meta, SpotifyCollection):

            sem = asyncio.Semaphore(5)



            async def _resolve_single_track(sp_t: SpotifyTrack) -> Optional[Track]:

                async with sem:

                    for prefix in ("ytmsearch:", "ytsearch:", "scsearch:"):

                        cands = await _search_candidates(f"{prefix}{sp_t.search_query}")

                        if cands:

                            trk = cands[0]

                            trk.title = sp_t.title

                            trk.author = sp_t.artist

                            trk.uri = sp_t.url or trk.uri

                            if sp_t.thumbnail_url:

                                trk.thumbnail = sp_t.thumbnail_url

                            if requester:

                                trk.requester = requester

                            return trk

                    self._logger.warning(

                        f"[SpotifyCollection] Skipping unresolvable playlist track '{sp_t.title}' by '{sp_t.artist}' (ID: {sp_t.id}): no playable audio stream found."

                    )

                    return None



            tasks = [_resolve_single_track(t) for t in meta.tracks]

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



    async def connect(self, *, timeout: float, reconnect: bool, self_deaf: bool = False, self_mute: bool = False):

        """Connects the player to a voice channel."""

        self._node._players[self.guild.id] = self

        self._is_connected = True

        await self.guild.change_voice_state(channel=self.channel, self_deaf=self_deaf, self_mute=self_mute)



        if self.channel:

            self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been connected to {self.channel.name}({self.channel.id}).")

            

    async def stop(self):

        """Stops the currently playing track."""

        self.stop_progress_ticker()
        self._current = None

        try:
            await self.send(method=RequestMethod.PATCH, data={'track': {'encoded': None}})
        except Exception:
            try:
                await self.send(method=RequestMethod.PATCH, data={'encodedTrack': None})
            except Exception:
                pass



    async def disconnect(self, *, force: bool = False):

        """Disconnects the player from voice."""

        try:

            await self.guild.change_voice_state(channel=None)

        finally:

            self.cleanup()

            self._is_connected = False
            self._lavalink_connected = False

            self.channel = None

        

        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been disconnected from a voice channel.")



    async def destroy(self):

        """Disconnects and destroys the player, and runs internal cleanup."""

        

        try:

            await self.disconnect()

        except:

            # 'NoneType' has no attribute '_get_voice_client_key' raised by self.cleanup() ->

            # assume we're already disconnected and cleaned up

            assert self.channel is None and not self.is_connected

        

        self._node._players.pop(self.guild.id, None)

        await self.send(method=RequestMethod.DELETE)

    

    async def play(

        self,

        track: Track,

        *,

        start: int = 0,

        end: int = 0,

        ignore_if_playing: bool = False

    ) -> Track:

        """Plays a track."""

        if not self._node:

            return track



        data = {
            "track": {"encoded": track.track_id},
            "position": int(start or 0)
        }

        if end or track.end_time:
            data["endTime"] = int(end or track.end_time)

        # Ensure voice connection handshake has completed before patching playback
        if not (self._voice_state.get("sessionId") and self._voice_state.get("event")):
            for _ in range(50):
                if self._voice_state.get("sessionId") and self._voice_state.get("event"):
                    break
                await asyncio.sleep(0.1)

        if self._voice_state.get("sessionId") and self._voice_state.get("event"):
            evt = self._voice_state["event"]
            if evt.get("token") and evt.get("endpoint"):
                channel_id = str(self.channel.id) if self.channel else (str(self.guild.me.voice.channel.id) if self.guild.me and self.guild.me.voice and self.guild.me.voice.channel else None)
                voice_payload = {
                    "token": evt["token"],
                    "endpoint": evt["endpoint"],
                    "sessionId": self._voice_state["sessionId"],
                }
                if channel_id:
                    voice_payload["channelId"] = channel_id
                data["voice"] = voice_payload

        try:
            target_vol = getattr(self, "_target_volume", None) or getattr(self, "_volume", None) or 80
            comp = self.get_source_loudness_compensation(track) if getattr(self, "loudness_enabled", True) else 1.0
            if getattr(self, "ducking_active", False):
                comp *= getattr(self, "ducking_level", 0.25)
            final_vol = max(5, min(500, int(target_vol * comp)))
            data["volume"] = final_vol

            # If DSP filters are active, attach only pure DSP audio filters (never volume)
            if hasattr(self, "_filters"):
                active_filters = self._filters.get_all_payloads()
                if active_filters:
                    data["filters"] = active_filters

            await self.send(method=RequestMethod.PATCH, query=f"noReplace={ignore_if_playing}", data=data)
            self._logger.info(
                f"[Play] Patched '{getattr(track, 'title', '')}' on node [{getattr(self._node, '_identifier', '?')}] "
                f"(has_voice={bool(data.get('voice'))}, channelId={(data.get('voice') or {}).get('channelId')}, vol={final_vol})"
            )
            self._current = track
            self._volume = final_vol
            self._last_position = int(start or 0)
            self._last_update = time.time() * 1000
            self._is_connected = True
            return self._current
        except Exception as e:
            err_str = str(e).lower()
            incompatibility_error = (
                "mismatching version" in err_str
                or "failed to decode track" in err_str
                or "missing plugin" in err_str
            )
            if incompatibility_error:
                failed_node = self._node
                if failed_node is not None:
                    failed_node.is_healthy = False
                    failed_node._last_error_time = time.time()
                self._logger.warning(
                    f"[CompatibilityGuard] Node [{getattr(failed_node, '_identifier', '?')}] "
                    "failed track decoding; quarantined for 5 minutes."
                )
            # If a legacy node requires encodedTrack instead of track.encoded, fallback to legacy field
            if "encodedtrack" in err_str:
                try:
                    legacy_data = dict(data)
                    legacy_data.pop("track", None)
                    legacy_data["encodedTrack"] = track.track_id
                    await self.send(method=RequestMethod.PATCH, query=f"noReplace={ignore_if_playing}", data=legacy_data)
                    self._current = track
                    self._volume = final_vol
                    self._last_position = int(start or 0)
                    self._last_update = time.time() * 1000
                    self._is_connected = True
                    return self._current
                except Exception:
                    pass

            self._logger.warning(f"Playback initiation issue for '{track.title}' on node [{getattr(self._node, '_identifier', '')}]: {e}. Attempting seamless audio recovery...")

            # Tier 1: Immediate re-resolution on current node (e.g. for Spotify or foreign encoded tracks)
            # Skip if node threw a client/login/bot-detection block, since re-resolving on the same node will fail with the same error.
            can_re_resolve = not incompatibility_error and not any(
                k in err_str
                for k in ("login", "sign in", "not a bot", "allclientsfailed", "restricted")
            )
            search_q = track.uri if (track.uri and "spotify" not in track.uri) else f"{track.title} {track.author}"
            if can_re_resolve:
                try:
                    resolved = await self._node.get_tracks(search_q, requester=getattr(track, "requester", None))
                    if resolved:
                        new_track = resolved[0] if isinstance(resolved, list) else (resolved.tracks[0] if hasattr(resolved, "tracks") and resolved.tracks else None)
                        if new_track and new_track.track_id != track.track_id:
                            data["track"] = {"encoded": new_track.track_id}
                            data.pop("encodedTrack", None)
                            await self.send(method=RequestMethod.PATCH, query=f"noReplace={ignore_if_playing}", data=data)
                            track.track_id = new_track.track_id
                            self._current = track
                            return self._current
                except Exception as res_err:
                    self._logger.debug(f"Tier 1 re-resolution failed for '{track.title}': {res_err}")

            # Tier 2: Seamless Node Failover to healthy alternate node
            alt_nodes = [
                n for n in NodePool._nodes.values()
                if getattr(n, "_available", False)
                and getattr(n, "is_connected", False)
                and getattr(n, "is_healthy", True)
                and n != self._node
                and (time.time() - getattr(n, "_last_error_time", 0.0)) > 60
            ]
            if not alt_nodes:
                alt_nodes = [
                    n for n in NodePool._nodes.values()
                    if getattr(n, "_available", False)
                    and getattr(n, "is_connected", False)
                    and n != self._node
                ]
            failover_tried = getattr(track, "_node_failover_tried", False)
            if alt_nodes and not failover_tried:
                try:
                    track._node_failover_tried = True
                except Exception:
                    pass
                alt_nodes.sort(key=lambda x: (
                    1 if str(getattr(x, "_host", "")).endswith(".onrender.com") else 0,
                    float(getattr(x, "latency_ms", 50.0) or 50.0),
                ))
                best_alt = alt_nodes[0]
                self._logger.warning(f"Failing over player in guild {self.guild.id} to healthy node [{best_alt._identifier}] for '{track.title}'...")
                try:
                    await self.change_node(best_alt._identifier)
                    re_res = None
                    try:
                        cands = await self._node.get_tracks(search_q, requester=getattr(track, "requester", None))
                        if cands:
                            re_res = cands[0] if isinstance(cands, list) else (cands.tracks[0] if hasattr(cands, "tracks") and cands.tracks else None)
                    except Exception:
                        pass
                    return await self.play(re_res or track, start=start, end=end)
                except Exception as failover_err:
                    self._logger.warning(f"Tier 2 node failover failed: {failover_err}")

            # Tier 3: Universal SoundCloud fallback (SoundCloud never requires sign-in and bypasses YouTube blocks)
            sc_tried = getattr(track, "_sc_fallback_tried", False)
            if not sc_tried and not incompatibility_error:
                try:
                    track._sc_fallback_tried = True
                except Exception:
                    pass
                import re
                clean_title = re.sub(r'\(.*?\)|\[.*?\]', '', getattr(track, "title", "")).strip()
                author = getattr(track, "author", "")
                recovery_query = f"scsearch:{clean_title} {author}".strip() if clean_title else f"scsearch:{track.title}"
                try:
                    alt_tracks = await self.get_tracks(recovery_query, requester=getattr(track, "requester", None))
                    if alt_tracks:
                        alt = alt_tracks[0] if isinstance(alt_tracks, list) else alt_tracks
                        alt._recovered = True
                        self._logger.info(f"Playing Tier 3 SoundCloud fallback for '{track.title}': {alt.title}")
                        return await self.play(alt, start=start, end=end)
                except Exception as fb_err:
                    self._logger.warning(f"Tier 3 SoundCloud fallback search failed: {fb_err}")

            # Tier 4: Direct AudioResolver fallback
            if not incompatibility_error:
                try:
                    from music_bot.services.resolver_service import AudioResolver
                    res_list = await AudioResolver.search(f"{track.title} {track.author}", limit=1)
                    if res_list and res_list[0].get("url"):
                        direct_url = res_list[0]["url"]
                        direct_tracks = await self.get_tracks(direct_url, requester=getattr(track, "requester", None))
                        if direct_tracks:
                            d_trk = direct_tracks[0] if isinstance(direct_tracks, list) else direct_tracks
                            d_trk._recovered = True
                            return await self.play(d_trk, start=start, end=end)
                except Exception as d_err:
                    self._logger.debug(f"Tier 4 AudioResolver fallback failed: {d_err}")

            raise

            raise

        if self._node.yt_ratelimit:

            await self._node.yt_ratelimit.handle_request()



        self._current = track



        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) playing {track.title} from uri {track.uri} with a length of {track.length}")

        return self._current



    def _validate_time(self, track: Track, start_time: int, end_time: int) -> None:

        """Validates the start and end times for a track."""

        if start_time or end_time:

            if not end_time:

                end_time = track.length



            if start_time >= end_time:

                raise VoicelinkException(self.get_msg("time.invalidStartTime"))



            track_length = track.length

            if not 0 <= start_time <= track_length:

                raise VoicelinkException(self.get_msg("time.invalidStartTime", format_ms(track_length)))

            if not 0 <= end_time <= track_length:

                raise VoicelinkException(self.get_msg("time.invalidEndTime", format_ms(track_length)))



            track.position = start_time

            track.end_time = end_time



    def _cancel_inactive_cleanup_timer(self) -> None:

        """Cancels the per-player inactivity cleanup timer (if any)."""

        task: Optional[asyncio.Task] = getattr(self, "_inactive_cleanup_task", None)

        if task and not task.done():

            task.cancel()

        self._inactive_cleanup_task = None



    def _schedule_inactive_cleanup_timer(self) -> None:

        """Schedules per-player cleanup after inactivity."""

        self._cancel_inactive_cleanup_timer()

        seconds = Config().timer_settings.get("inactive_player_cleanup", 600)

        self._inactive_cleanup_task = self.bot.loop.create_task(

            self._inactive_cleanup_timer_worker(seconds)

        )

    async def _apply_smart_volume_normalization(self, track: Track) -> None:
        """Feature 10: Gently normalize per-source loudness around the user's base volume."""
        try:
            if not self.settings.get("normalize_volume", True):
                return
            base = getattr(self, "_normalize_base_volume", None)
            if base is None:
                base = int(self.volume or 88)
                self._normalize_base_volume = base
            source = (getattr(track, "source", "") or "").lower()
            offset = 0
            if "soundcloud" in source:
                offset = -6
            elif "http" in source or "twitch" in source:
                offset = -8
            elif "youtube" in source and "music" not in source:
                offset = -2
            target = max(15, min(120, base + offset))
            if abs(int(self.volume or 0) - target) >= 2:
                await self.set_volume(target)
        except Exception:
            pass

    async def _apply_mood_auto_fx(self, track: Track) -> None:
        """Mood-Driven Auto-FX: select studio EQ (piano / bassboost / rich) based on track vibe.

        Disabled by default: the automatic "rich"/"boost" presets added noticeable
        bass to every song, and the forced re-seek they triggered caused audible
        stutters at the start of playback.
        """
        try:
            if getattr(self, "_manual_fx_lock", False):
                return
            prev_tag = getattr(self, "_auto_fx_tag", None)
            if not self.settings.get("auto_fx", False):
                # Remove an EQ left over from an earlier auto-FX session.
                if prev_tag and self._filters.has_filter(filter_tag=prev_tag):
                    self._filters.remove_filter(filter_tag=prev_tag)
                    self._auto_fx_tag = None
                    await self.send(method=RequestMethod.PATCH, data={"filters": self._filters.get_all_payloads()})
                return
            haystack = f"{getattr(track, 'title', '')} {getattr(track, 'author', '')}".lower()
            from .filters import Equalizer
            if any(k in haystack for k in ("piano", "acoustic", "lofi", "lo-fi", "unplugged", "violin")):
                preset = Equalizer.piano()
            elif any(k in haystack for k in ("phonk", "bass", "edm", "club", "trap", "dubstep")):
                preset = Equalizer.boost()
            else:
                preset = Equalizer.rich()

            if prev_tag == preset.tag and self._filters.has_filter(filter_tag=preset.tag):
                return
            if prev_tag and prev_tag != preset.tag and self._filters.has_filter(filter_tag=prev_tag):
                self._filters.remove_filter(filter_tag=prev_tag)
            self._auto_fx_tag = preset.tag
            await self.add_filter(preset, fast_apply=False)
        except Exception:
            pass

    async def _fade_in_playback(self) -> None:
        """Feature 1: Smooth DJ deck fade-in over ~0.9s on new track start."""
        try:
            if not self.settings.get("crossfade", True):
                return
            target = int(self.volume or 88)
            if target < 25:
                return
            for ratio in (0.60, 0.80, 1.0):
                if not self.is_playing or self._paused:
                    return
                await self.set_volume(max(10, int(target * ratio)))
                if ratio < 1.0:
                    await asyncio.sleep(0.3)
        except Exception:
            pass

    async def _handle_sponsorblock_segments(self, segments: list) -> None:
        """Feature 3: Skip non-music intros/sponsor segments via Lavalink SponsorBlock."""
        try:
            self._sponsorblock_segments = list(segments)
            if not self.settings.get("sponsorblock", True) or not self.current:
                return
            dur = getattr(self.current, "length", 0) or 0
            for seg in segments:
                cat = str(seg.get("category", "")).lower()
                start_ms = int(seg.get("start", 0) or 0)
                end_ms = int(seg.get("end", 0) or 0)
                if cat in ("intro", "music_offtopic", "sponsor") and start_ms <= 2500 and 3000 < end_ms < max(0, dur - 10000):
                    await self.seek(end_ms)
                    self._logger.info(f"[SponsorBlock] Skipped {cat} segment (0ms -> {end_ms}ms) in {self.guild.name}")
                    break
        except Exception:
            pass

    async def _ensure_premium_vc_bitrate(self) -> None:
        """Upgrade voice channel bitrate to the guild's maximum supported limit for premium audio quality."""
        try:
            ch = self.channel
            guild = self.guild
            if not ch or not guild or not isinstance(ch, VoiceChannel):
                return
            if getattr(self, "_bitrate_checked_ch_id", None) == ch.id:
                return
            self._bitrate_checked_ch_id = ch.id
            max_bitrate = int(getattr(guild, "bitrate_limit", 96000) or 96000)
            cur_bitrate = int(getattr(ch, "bitrate", 64000) or 64000)
            if cur_bitrate < max_bitrate and ch.permissions_for(guild.me).manage_channels:
                await ch.edit(bitrate=max_bitrate, reason="Rem Premium Audio Quality")
                self._logger.info(f"Upgraded VC #{ch.name} bitrate from {cur_bitrate // 1000}kbps to {max_bitrate // 1000}kbps")
        except Exception as e:
            self._logger.debug(f"Could not upgrade VC bitrate: {e}")

        

    async def add_track(self, raw_tracks: Union[Track, List[Track]], *, start_time: int = 0, end_time: int = 0, at_front: bool = False, duplicate: bool = False, is_unlimited: bool = False, **kwargs) -> int:

        at_front = at_front or kwargs.get('at_font', False)

        """Adds tracks while preventing duplicates (unless duplicate=True) and respecting queue limits (unlimited for VIP)."""

        tracks: List[Track] = []

        raw_tracks = raw_tracks[0] if isinstance(raw_tracks, List) and len(raw_tracks) == 1 else raw_tracks

        is_list = isinstance(raw_tracks, List)



        # Check if requester is VIP / Premium for unlimited queue capacity

        first_req = (raw_tracks[0].requester if (is_list and raw_tracks) else getattr(raw_tracks, "requester", None))

        try:

            from .utils import is_user_premium

            if not is_unlimited and first_req and is_user_premium(first_req, self.bot):

                is_unlimited = True

        except Exception:

            pass



        queue_limit = None if is_unlimited else -1



        # Determine if duplicate prevention is strictly enabled for this guild

        allow_duplicates = getattr(self.queue, "_allow_duplicate", True) or duplicate or is_unlimited

        duplicate_prevention = bool(self.settings.get("duplicate_track", False)) and not allow_duplicates and not duplicate



        # If duplicate prevention is enabled, track active/queued tracks across sources
        from .duplicate import is_duplicate_track
        existing_tracks = []
        if duplicate_prevention:
            existing_tracks = [
                t for t in ([self._current] if (self._current and self.is_playing) else []) + list(self.queue._queue)
                if t is not None
            ]

        position = 0

        if is_list:

            for track in raw_tracks:

                if duplicate_prevention and is_duplicate_track(track, existing_tracks):

                    continue

                self._validate_time(track, start_time, end_time)

                self.queue.put_at_front(track, max_size=queue_limit) if at_front else self.queue.put(track, max_size=queue_limit)

                tracks.append(track)

                if duplicate_prevention:

                    existing_tracks.append(track)

        else:

            if duplicate_prevention and is_duplicate_track(raw_tracks, existing_tracks):

                raise DuplicateTrack(self.get_msg("queue.errors.duplicateTrack"))

            self._validate_time(raw_tracks, start_time, end_time)

            position = self.queue.put_at_front(raw_tracks, max_size=queue_limit) if at_front else self.queue.put(raw_tracks, max_size=queue_limit)

            tracks.append(raw_tracks)



        if tracks:

            # If idle radio was playing in the background, smoothly transition to user's requested song

            if self._current and getattr(self._current, "_is_idle_radio", False):

                self._logger.info(f"User track enqueued while idle radio was playing in {self.guild.id}; superseding idle radio.")

                self.bot.loop.create_task(self._transition_from_idle_radio())

            elif not self.is_playing and self._current is None:

                self._logger.info(f"Player in {self.guild.name}({self.guild.id}) was idle; auto-triggering do_next() for newly added tracks.")

                self.bot.loop.create_task(self.do_next())



            if self.channel.members and any(not member.bot for member in self.channel.members):

                self._cancel_inactive_cleanup_timer()

            if self.is_ipc_connected:

                await self.send_ws(

                    {"op": "addTrack", "tracks": [track.track_id for track in tracks], "position": -1 if is_list else position},

                    tracks[0].requester,

                )

            self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) added {len(tracks)} track(s) to the queue.")



        return len(tracks) if is_list else position

    

    async def remove_track(self, index: int, index2: int = None, remove_target: Member = None, requester: Member = None) -> Dict[int, Track]:

        """Removes one or more tracks from the queue."""

        removed_tracks = self.queue.remove(index, index2, remove_target)

        if removed_tracks and self.is_ipc_connected:

            await self.send_ws({

                "op": "removeTrack",

                "indexes": list(removed_tracks.keys()),

                "firstTrackId": list(removed_tracks.values())[0].track_id

            }, requester=requester)



        return removed_tracks

    

    async def seek(self, position: float, requester: Member = None) -> float:

        """Seeks to a position in the currently playing track milliseconds"""

        if not self._current:

            raise VoicelinkException("Nothing is playing right now")

        

        if position < 0 or position > self._current.length:

            raise TrackInvalidPosition("Seek position must be between 0 and the track length")

        # Lavalink expects `position` to be an integer number of milliseconds.
        # self.position is a float (elapsed time estimate), so truncate it here
        # instead of letting Lavalink reject the payload with a 400.
        position = int(position)



        await self.send(method=RequestMethod.PATCH, data={"position": position})

        if self.is_ipc_connected:

            await self.send_ws({"op": "updatePosition", "position": position}, requester)

        

        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been seeking to {position}.")

        return self._position



    async def set_pause(self, pause: bool, requester: Member = None) -> bool:

        """Sets the pause state of the currently playing track."""



        self._paused = pause
        if pause:
            self.stop_progress_ticker()
        else:
            self.start_progress_ticker()

        self.pause_votes.clear() if pause else self.resume_votes.clear()

        await self.send(method=RequestMethod.PATCH, data={"paused": pause})



        if self.is_ipc_connected:

            await self.send_ws({"op": "updatePause", "pause": pause}, requester)

        

        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been {'paused' if pause else 'resumed'}.")

        return self._paused



    async def set_volume(self, volume: int, requester: Member = None) -> int:
        """Sets the volume of the player as an integer. Lavalink accepts values from 0 to 500."""
        vol_req = max(0, min(500, int(volume)))
        self._target_volume = vol_req
        comp = self.get_source_loudness_compensation() if getattr(self, "loudness_enabled", True) else 1.0
        if getattr(self, "ducking_active", False):
            comp *= getattr(self, "ducking_level", 0.25)
        vol_int = max(0, min(500, int(vol_req * comp)))
        
        patch_data = {"volume": vol_int}
        if hasattr(self, "_filters"):
            active_filters = self._filters.get_all_payloads()
            if active_filters:
                patch_data["filters"] = active_filters

        await self.send(method=RequestMethod.PATCH, data=patch_data)
        self._volume = vol_int



        # Realtime Gateway telemetry broadcast to connected Web Dashboard & Frontends

        try:

            from web.realtime import RealtimeGateway

            rt = RealtimeGateway.get_instance()

            if rt:

                self._bot.loop.create_task(rt.broadcast("MUSIC_UPDATED", {

                    "guild_id": str(self.guild.id),

                    "action": "VOLUME",

                    "volume": volume,

                }))

        except Exception:

            pass



        if self.is_ipc_connected:

            await self.send_ws({"op": "updateVolume", "volume": volume}, requester)



        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been update the volume to {volume}.")

        return self._volume



    async def shuffle(self, queue_type: str, requester: Member = None) -> None:

        """Shuffles the tracks in the specified queue or history."""

        replacement = self.queue.tracks() if queue_type == "queue" else self.queue.history()

        if len(replacement) < 3:

            raise VoicelinkException(self.get_msg('player.controls.shuffle.error'))

        

        shuffle(replacement)

        self.queue.replace(queue_type, replacement)

        self.shuffle_votes.clear()

        if self.is_ipc_connected:

            await self.send_ws({

                "op": "shuffleTrack",

                "tracks": [{"trackId": track.track_id, "requesterId": str(track.requester.id)} for track in replacement],

                "queue_type": queue_type

            }, requester)

        

        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been shuffled the queue.")



    async def swap_track(self, index1: int, index2: int, requester: Member = None) -> Tuple[Track, Track]:

       """Swaps two tracks in the queue at the specified indices."""

       track1, track2 = self.queue.swap(index1, index2)

       if self.is_ipc_connected:

           await self.send_ws({

                "op": "swapTrack",

                "index1": {"index": index1, "trackId": track1.track_id},

                "index2": {"index": index2, "trackId": track2.track_id}

            }, requester)

       return track1, track2



    async def move_track(self, index: int, new_index: int, requester: Member = None) -> Optional[Track]:

        """Moves a track from its current position to a new position in the queue."""

        moved_track = self.queue.move(index, new_index)



        if self.is_ipc_connected:

            await self.send_ws({"op": "moveTrack", "movedTrack": {"index": index, "trackId": moved_track.track_id}, "newIndex": new_index}, requester)



        return moved_track

    

    async def set_repeat(self, mode: LoopType = None, requester: Member = None) -> LoopType:

        """Sets the repeat mode for the queue."""

        if not mode:

            mode = self.queue._repeat.next()

        

        if not isinstance(mode, LoopType):

            raise VoicelinkException("Invalid repeat mode.")

        

        self.queue._repeat.set_mode(mode)

        

        if self.is_ipc_connected:

            await self.send_ws({"op": "repeatTrack", "repeatMode": mode.name.lower()}, requester)



        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been update the repeat mode to {mode.name.lower()}.")

        return mode

    

    async def add_filter(self, filter: Filter, requester: Member = None, fast_apply: bool = False) -> Filters:

        """Adds a filter to the player's audio stream."""

        try:

            self._filters.add_filter(filter=filter)

        except FilterTagAlreadyInUse:

            raise FilterTagAlreadyInUse(self.get_msg("effects.tagInUse"))

        

        payload = self._filters.get_all_payloads()

        await self.send(method=RequestMethod.PATCH, data={"filters": payload})

        if fast_apply:

            await self.seek(self.position)

        

        if self.is_ipc_connected:

            await self.send_ws({

                "op": "updateFilter",

                "filter": {"tag": filter.tag, "scope": filter.scope, "payload": filter.payload},

                "type": "add"

            }, requester)



        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been applied a {filter.tag} filter.")

        return self._filters



    async def clear_queue(self, queue_type: str, requester: Member = None) -> None:

        """Clears the queue or the history of tracks."""

        queue_type = queue_type.lower()

        if queue_type == 'history':

            self.queue.history_clear(self.is_playing)

        elif queue_type == "queue":

            self.queue.clear()

        

        if self.is_ipc_connected:

            await self.send_ws({

                "op": "clearQueue",

                "queueType": queue_type

            }, requester)



    async def remove_filter(self, filter_tag: str, requester: Member = None, fast_apply: bool = False) -> Filters:

        self._filters.remove_filter(filter_tag=filter_tag)

        payload = self._filters.get_all_payloads()

        await self.send(method=RequestMethod.PATCH, data={"filters": payload})

        if fast_apply:

            await self.seek(self.position)

        

        if self.is_ipc_connected:

            await self.send_ws({

                "op": "updateFilter",

                "filter": {"tag": filter_tag},

                "type": "remove"

            }, requester)



        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been removed a {filter_tag} filter.")

        return self._filters

    

    async def reset_filter(self, *, requester: Member = None, fast_apply=False) -> None:

        """Resets all filters applied to the player's audio stream."""

        if not self._filters:

            raise FilterInvalidArgument("You must have filters applied first in order to use this method.")

        

        self._filters.reset_filters()

        await self.send(method=RequestMethod.PATCH, data={"filters": {}})

        if fast_apply:

            await self.seek(self.position)



        if self.is_ipc_connected:

            await self.send_ws({

                "op": "updateFilter",

                "type": "reset"

            }, requester)



        self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) has been removed all filters.")



    async def change_node(self, identifier: str = None) -> None:

        """Changes the audio processing node for the guild.."""

        try:

            node = NodePool.get_node(identifier=identifier)

        except Exception:
            return await self.teardown()

        old_node = self._node
        if old_node is not None:
            try:
                old_node._last_error_time = time.time()
            except Exception:
                pass
            try:
                old_node._players.pop(self.guild.id, None)
            except Exception:
                pass

        self._node = node

        self._node._players[self.guild.id] = self



        await self._dispatch_voice_update(self._voice_state)



        if self.current:

            current_track = self.current
            start_position = self.position
            replay_track = await _re_resolve_track_for_node(node, current_track) or current_track

            await self.play(replay_track, start=start_position)

            self._last_update = time.time() * 1000



            if self.is_paused:

                await self.set_pause(True)

    

    async def get_recommendations(self, *, track: Optional[Track] = None) -> bool:

        """Fetches and adds recommended tracks based on the provided track or recent history.

        Enforces tiered autoplay queue limits: 25 tracks for Free users, up to 100 tracks for Rem Premium/Owner."""

        if (time.time() - getattr(self, "_last_yt_400_ts", 0.0)) < 180:

            self._logger.warning("Skipping Auto DJ recommendations while YouTube stream 400 cooldown is active.")

            return False

        if not track:

            if getattr(self, "current", None):

                track = self.current

            else:

                try:

                    track = choice(self.queue.history(incTrack=True)[-5:])

                except IndexError:

                    return False



        # Tiered Autoplay limit: 25 for Free, 100 for Premium/Owner

        max_autoplay = 25

        try:

            req_id = getattr(getattr(track, "requester", None), "id", None)

            from music_bot.config import is_bot_owner

            if req_id and is_bot_owner(req_id):

                max_autoplay = 100

            elif self._bot and hasattr(self._bot, "db"):

                import inspect

                if req_id and hasattr(self._bot.db, "get_user_entitlement"):

                    res = self._bot.db.get_user_entitlement(req_id)

                    ent = (await res) if inspect.isawaitable(res) else res

                    if ent and (ent.get("is_premium") or ent.get("tier") in ("premium", "vip", "creator", "owner")):

                        max_autoplay = 100

                if max_autoplay == 25 and hasattr(self._bot.db, "get_guild_settings"):

                    res_g = self._bot.db.get_guild_settings(self.guild.id)

                    g_ent = (await res_g) if inspect.isawaitable(res_g) else res_g

                    if g_ent and (getattr(g_ent, "is_premium", False) or getattr(g_ent, "premium", False)):

                        max_autoplay = 100

        except Exception:

            max_autoplay = 25



        current_count = getattr(self.queue, "count", len(getattr(self.queue, "_queue", [])))

        if current_count >= max_autoplay:

            self._logger.debug(f"Autoplay queue in {self.guild.name} reached limit ({current_count}/{max_autoplay} tracks).")

            return False



        tracks = await track.get_recommendations(self._node)

        # Spotify-style Autoplay: stay anchored to the previous song & artist, never repeating recent tracks
        seed_title = getattr(track, "title", "").strip()
        seed_author = getattr(track, "author", "").strip()
        if not tracks or len(tracks) < 3:
            for query_text in (
                f"ytmsearch:{seed_title} {seed_author} similar songs".strip(),
                f"ytmsearch:{seed_author} radio mix".strip(),
            ):
                if len(tracks or []) >= 6:
                    break
                try:
                    cluster_res = await self._node.get_tracks(query_text, requester=getattr(track, "requester", None))
                    if cluster_res:
                        c_tracks = cluster_res.tracks if hasattr(cluster_res, "tracks") else (cluster_res if isinstance(cluster_res, list) else [cluster_res])
                        tracks = (tracks or []) + list(c_tracks)
                except Exception as e:
                    self._logger.debug(f"Spotify-style autoplay fallback failed ({query_text}): {e}")

        if tracks:
            recent_titles = {seed_title.lower()}
            for q_item in list(self.queue.history()) + list(self.queue.tracks()):
                t_name = getattr(q_item, "title", "")
                if t_name:
                    recent_titles.add(t_name.strip().lower())

            remix_keywords = ("remix", "dj ", "dj-", "(dj", "[dj", "mashup", "slowed", "sped up", "reverb", "bass boosted", "bootleg", "club mix")
            filtered_tracks = []
            seen_candidates = set()
            for t in tracks:
                cand_title = getattr(t, "title", "").strip()
                cand_low = cand_title.lower()
                if not cand_title or cand_low in recent_titles or cand_low in seen_candidates:
                    continue
                if getattr(t, "length", 0) > 720_000:
                    continue
                if any(rk in cand_low or rk in getattr(t, "author", "").lower() for rk in remix_keywords):
                    continue
                seen_candidates.add(cand_low)
                filtered_tracks.append(t)

            if filtered_tracks:
                tracks = filtered_tracks

            available_slots = max(0, max_autoplay - current_count)

            allowed_tracks = tracks[:available_slots]

            if allowed_tracks:

                await self.add_track(allowed_tracks, duplicate=False)
                self._logger.debug(f"Player in {self.guild.name}({self.guild.id}) queued {len(allowed_tracks)} recommendations (limit: {max_autoplay}).")

                # Announce the exact recommendations added by Auto DJ cleanly without chat spam
                try:
                    announce_channel = (
                        getattr(getattr(self, "controller", None), "channel", None)
                        or getattr(getattr(self, "context", None), "channel", None)
                    )
                    if announce_channel and hasattr(announce_channel, "send"):
                        embed = discord.Embed(
                            description=f"♾️ **Auto DJ** added `{len(allowed_tracks)}` recommended songs to the queue.",
                            color=0xa855f7
                        )
                        await announce_channel.send(embed=embed)
                except Exception as announce_error:
                    self._logger.debug(
                        f"Could not announce autoplay recommendations in guild {self.guild.id}: {announce_error}"
                    )
                return True

        return False

    

    async def update_voice_status(self, remove_status: bool = False) -> None:

        """Updates the voice status of the channel based on the specified template."""

        template = self.settings.get("stage_announce_template", Config().voice_status_template)

        if not template or not self.channel:

            return

        

        try:

            rv = {key: func() if callable(func) else func for key, func in self._ph.variables.items()}

            status = None if remove_status else self._ph.replace(text=template, variables=rv)

            if status:
                from utils.emojis import get_emoji
                beat_emoji = get_emoji("musicbeat")
                butterfly_emoji = get_emoji("whitebutterfly")
                for uni in ("🎶", "🎵"):
                    if status.startswith(uni):
                        status = f"{beat_emoji}{status[len(uni):]}"
                        break
                else:
                    if "<:" not in status and "<a:" not in status:
                        status = f"{butterfly_emoji} {status}"

            # if self.channel.status != status:

            if self.channel.type == ChannelType.voice:

                await self.channel.edit(status=status)



            # Sync Discord Rich Presence Activity (Feature 24 & 21)

            if self._bot and hasattr(self._bot, "change_presence"):

                try:

                    if status and self.current:

                        act = discord.Activity(type=discord.ActivityType.listening, name=f"{self.current.title} 🎶")

                        self._bot.loop.create_task(self._bot.change_presence(activity=act))

                    else:

                        act = discord.Activity(type=discord.ActivityType.listening, name="Rai Music ✦ /play")

                        self._bot.loop.create_task(self._bot.change_presence(activity=act))

                except Exception:

                    pass



        except Exception as e:

            self._logger.error(

                f"Failed to update voice status in channel '{self.channel.name}' "

                f"({self.channel.id}) for guild '{self.channel.guild}' "

                f"({self.channel.guild.id})", 

                exc_info=e

            )



    async def send_ws(self, payload, requester: Member = None):

        """Sends a WebSocket payload to the bot's IPC (Inter-Process Communication) system."""

        payload['guildId'] = str(self.guild.id)

        if requester:

            payload['requesterId'] = str(requester.id)

        await self._ipc_client.send(payload)



    async def _inactive_cleanup_timer_worker(self, seconds: int) -> None:

        try:

            await asyncio.sleep(seconds)

            if not self._guild or not self._node:

                return

            if self._guild.id not in self._node._players:

                return



            members = self.channel.members if self.channel else []

            has_non_bot = any(not m.bot or not m.voice.self_deaf for m in members)

            # Empty channel: always pause/teardown. If people remain: only when idle (not playing + empty queue).

            if has_non_bot and (self.is_playing or not self.queue.is_empty):

                return



            self._inactive_cleanup_task = None



            if self.settings.get("24/7", False):

                if not self.is_paused:

                    await self.set_pause(True)

            else:

                await self.teardown()

        except asyncio.CancelledError:

            return

        except Exception as e:

            # Logger is best-effort; timer cleanup should never crash the loop.

            try:

                guild_id = self._guild.id if self._guild else "unknown"

            except Exception:

                guild_id = "unknown"

            if self._logger:

                self._logger.error(

                    f"Inactive cleanup timer failed for guild {guild_id}",

                    exc_info=e

                )



    @property

    def is_247(self) -> bool:

        """Returns True if 24/7 mode is enabled in player settings."""

        return bool(self.settings.get("24/7", False) or self.settings.get("is_247", False))



    async def _play_idle_radio(self) -> bool:

        """Plays continuous ambient 24/7 Lo-Fi / Anime radio stream when queue is idle."""

        if time.time() < float(getattr(self, "_stream_circuit_open_until", 0.0) or 0.0):

            return False

        preset = self.settings.get("idle_radio_preset", "lofi")

        radio_queries = {

            "lofi": "scsearch:lofi hip hop radio beats to relax",

            "citypop": "scsearch:japanese 80s city pop stream",

            "anime": "scsearch:anime lofi chill mix",

            "synthwave": "scsearch:synthwave chill radio",

            "piano": "scsearch:ghibli piano relaxing music"

        }

        target_query = radio_queries.get(str(preset).lower(), radio_queries["lofi"])

        try:

            self._logger.info(f"[24/7 Idle Radio] Queue is empty; starting '{preset}' ambient radio in guild {self.guild.id}")

            requester = getattr(self.bot, "user", None)

            tracks = await self.get_tracks(target_query, requester=requester)

            if not tracks:

                tracks = await self.get_tracks("lofi hip hop radio live", requester=requester)

            if tracks:

                radio_track = tracks[0] if isinstance(tracks, list) else tracks

                radio_track._is_idle_radio = True

                await self.play(radio_track)

                return True

        except Exception as e:

            self._logger.warning(f"[24/7 Idle Radio] Failed to start idle radio in guild {self.guild.id}: {e}")

            self._schedule_inactive_cleanup_timer()

        return False



    async def _transition_from_idle_radio(self) -> None:

        """Stops the ambient idle radio to seamlessly start user's requested song."""

        try:

            self._current = None

            await self.stop()

            await self.do_next()

        except Exception as e:

            self._logger.warning(f"Transition from idle radio error in guild {self.guild.id}: {e}")

    async def prompt_auto_dj(self) -> None:
        """Prompts channel members whether they want Rem to start Auto DJ when the queue ends."""
        try:
            import time
            now = time.time()
            if now - getattr(self, "_last_autodj_prompt_time", 0) < 180:
                return
            self._last_autodj_prompt_time = now

            target = getattr(getattr(self, "controller", None), "channel", None) or getattr(getattr(self, "context", None), "channel", None)
            if not target or not hasattr(target, "send"):
                return

            from utils.emojis import get_emoji
            embed = discord.Embed(
                title=f"{get_emoji('musicnotes')} Queue Finished — Continue with Auto DJ?",
                description=(
                    "The queue has ended! Would you like Rem to start **Auto DJ** and automatically find similar songs based on your taste?\n\n"
                    "• **Start Auto DJ ♾️**: Curates 25 fresh tracks and keeps playing\n"
                    "• **24/7 Lo-Fi Radio 📻**: Streams continuous ambient relaxation beats\n"
                    "• **Leave Voice ⏹️**: Disconnects Rem gracefully"
                ),
                color=0xA855F7
            )
            embed.set_footer(text="Rem 🎧💜 • Interactive Auto DJ Prompt", icon_url="https://rai-discord-bot.onrender.com/public/rem_avatar_static.png")
            from voicelink.views.controller import AutoDJPromptView
            await target.send(embed=embed, view=AutoDJPromptView(self))
        except Exception as e:
            self._logger.debug(f"[Auto DJ Prompt] Skipped: {e}")



    def set_sleep_timer(self, minutes: int) -> float:

        """Sets a bedtime sleep timer with smooth volume fadeout over the last 30-60 seconds."""

        self.cancel_sleep_timer()

        if minutes <= 0:

            return 0.0



        total_seconds = minutes * 60

        self._sleep_timer_end = time.time() + total_seconds



        async def _worker():

            try:

                fade_start = max(1, total_seconds - 30)

                await asyncio.sleep(fade_start)

                if not self.is_connected:

                    return



                initial_vol = getattr(self, "volume", 100) or 100

                for step in range(3):

                    if not self.is_connected:

                        return

                    new_vol = max(10, initial_vol - ((step + 1) * int(initial_vol / 3)))

                    await self.set_volume(new_vol)

                    await asyncio.sleep(10)



                if self.is_connected:

                    await self.teardown()

            except asyncio.CancelledError:

                pass

            finally:

                self._sleep_timer_task = None

                self._sleep_timer_end = 0.0



        coro = _worker()

        loop = getattr(self.bot, "loop", None)

        if loop and hasattr(loop, "create_task") and getattr(loop, "is_running", lambda: False)():

            self._sleep_timer_task = loop.create_task(coro)

        else:

            try:

                running_loop = asyncio.get_running_loop()

                self._sleep_timer_task = running_loop.create_task(coro)

            except RuntimeError:

                coro.close()

        return self._sleep_timer_end



    def cancel_sleep_timer(self) -> bool:

        """Cancels an active sleep timer."""

        task = getattr(self, "_sleep_timer_task", None)

        cancelled = False

        if task and not task.done():

            task.cancel()

            cancelled = True

        self._sleep_timer_task = None

        self._sleep_timer_end = 0.0

        return cancelled



    @property

    def sleep_timer_remaining(self) -> Optional[int]:

        """Returns remaining seconds on sleep timer, or None if inactive."""

        end = getattr(self, "_sleep_timer_end", 0.0)

        if end and end > time.time():

            return int(end - time.time())

        return None