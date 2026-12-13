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

from typing import Optional, List, Union, TYPE_CHECKING
import asyncio
import re
from tldextract import extract
from discord import Member, User

from .enums import SearchType, TrackRecType
from .config import Config
from .utils import format_ms
from .transformer import encode, decode

if TYPE_CHECKING:
    from .pool import Node

    
class Track:
    """The base track object. Returns critical track information needed for parsing by Lavalink.
       You can also pass in commands.Context to get a discord.py Context object in your track.
    """

    __slots__ = (
        "_track_id",
        "info",
        "identifier",
        "title",
        "author",
        "uri",
        "source",
        "_search_type",
        "thumbnail",
        "emoji",
        "length",
        "requester",
        "is_stream",
        "is_seekable",
        "position",
        "end_time",
        "_is_idle_radio",
        "_recovered",
        "_node_failover_tried",
        "_sc_fallback_tried",
        "_playback_recovery_attempted"
    )

    def __init__(
        self,
        *,
        track_id: str = None,
        info: dict,
        requester: Optional[Union[Member, User]] = None,
        search_type: SearchType = None,
    ):
        if not search_type:
            search_type = Config().search_platform
            
        self._track_id: Optional[str] = track_id
        self.info: dict = info

        self.identifier: str = info.get("identifier")
        self.title: str = info.get("title", "Unknown")
        self.author: str = info.get("author", "Unknown")
        self.uri: str = info.get("uri", "https://discord.com/application-directory/605618911471468554")
        self.source: str = info.get("sourceName", extract(self.uri).domain)
        self._search_type: SearchType = search_type

        self.thumbnail: str = info.get("artworkUrl")
        self.emoji: str = Config().get_source_config(self.source, "emoji")
        self.length: float = info.get("length")
        
        self.requester: Optional[Union[Member, User]] = requester
        self.is_stream: bool = info.get("isStream", False)
        self.is_seekable: bool = info.get("isSeekable", True)
        self.position: int = info.get("position", 0)

        self.end_time: Optional[int] = None
        self._is_idle_radio: bool = False
        self._recovered: bool = False
        self._node_failover_tried: bool = False
        self._sc_fallback_tried: bool = False
        self._playback_recovery_attempted: bool = False

    def __eq__(self, other) -> bool:
        """Checks equality between two tracks."""
        if isinstance(other, Track):
            return other.track_id == self.track_id
        
        return False

    def __str__(self) -> str:
        """String representation of the track."""
        return self.title

    def __repr__(self) -> str:
        return f"<Voicelink.track title={self.title!r} uri=<{self.uri!r}> length={self.length}>"

    async def get_recommendations(self, node: Node) -> List[Track]:
        """Fetches recommended tracks based on the current track."""
        if not node or not node._available:
            return []

        tracks: List[Track] = []
        source_low = (getattr(self, "source", "") or "").lower().replace("_", "").replace(" ", "")

        # 1. If not YouTube/YT Music (which blocks Mix RD playlists), try standard platform rec key with timeout
        if source_low not in ("youtube", "youtubemusic", "yt", "ytm"):
            rec_type = TrackRecType.from_platform(self.source)
            if rec_type:
                query = rec_type.format(track_id=self.identifier)
                try:
                    res = await asyncio.wait_for(node.get_tracks(query=query, requester=getattr(node.bot, "user", None)), timeout=4.0)
                    if res:
                        tracks = res.tracks if hasattr(res, "tracks") else (res if isinstance(res, list) else [res])
                except Exception:
                    tracks = []

        # 2. Resilient Auto DJ: Search artist top tracks and related songs on YouTube Music or YouTube
        if not tracks:
            author = (getattr(self, "author", "") or "").strip()
            title = (getattr(self, "title", "") or "").strip()
            # Clean noise like (Official Video), [Music Video], feat., etc.
            clean_title = re.sub(r'\(.*?\)|\[.*?\]', '', title).strip()
            clean_author = re.sub(r'\(.*?\)|\[.*?\]', '', author).strip()

            queries = []
            if clean_author:
                queries.append(f"ytmsearch:{clean_author} songs")
                queries.append(f"ytsearch:{clean_author} top tracks")
            if clean_title and clean_author:
                queries.append(f"ytmsearch:{clean_title} {clean_author}")

            for q in queries:
                try:
                    res = await asyncio.wait_for(node.get_tracks(query=q, requester=getattr(node.bot, "user", None)), timeout=4.5)
                    if res:
                        found = res.tracks if hasattr(res, "tracks") else (res if isinstance(res, list) else [res])
                        # Filter out exact duplicate of the current track
                        filtered = [t for t in found if getattr(t, "title", "").strip().lower() != title.lower()]
                        if filtered:
                            tracks = filtered
                            break
                except Exception:
                    continue

        return tracks or []

    @property
    def track_id(self) -> str:
        if not self._track_id:
            self._track_id = encode(self.info)
        
        return self._track_id

    @track_id.setter
    def track_id(self, val: str):
        self._track_id = val
    
    @property
    def formatted_length(self) -> str:
        return format_ms(self.length)

    @property
    def data(self) -> dict:
        return {
            "track_id": self.track_id,
            "requester_id": self.requester.id
        }
    
    @classmethod
    def decode(cls, track_id: str) -> dict:
        return decode(track_id)
        
    @classmethod
    def encode(cls, track_info: dict) -> 'Track':
        return encode(track_info)
    
class Playlist:
    """The base playlist object.
       Returns critical playlist information needed for parsing by Lavalink.
       You can also pass in commands.Context to get a discord.py Context object in your tracks.
    """

    __slots__ = (
        "playlist_info",
        "name",
        "thumbnail",
        "uri",
        "tracks"
    )

    def __init__(
        self,
        *,
        playlist_info: dict,
        tracks: list,
        requester: Optional[Union[Member, User]] = None,
    ):
        self.playlist_info: dict = playlist_info
        self.name: str = playlist_info.get("name")
        self.thumbnail: str = None
        self.uri: str = None
        
        self.tracks = [
            track if isinstance(track, Track) else Track(track_id=track["encoded"], info=track["info"], requester=requester)
            for track in tracks
        ]

    @classmethod
    def from_tracks(
        cls,
        name: str,
        tracks: List[Track],
        *,
        uri: Optional[str] = None,
        thumbnail: Optional[str] = None,
        playlist_info: Optional[dict] = None
    ) -> Playlist:
        pl = cls.__new__(cls)
        pl.playlist_info = playlist_info or {"name": name}
        pl.name = name
        pl.thumbnail = thumbnail
        pl.uri = uri
        pl.tracks = tracks
        return pl

    def __str__(self) -> str:
        return self.name

    def __repr__(self) -> str:
        return f"<Voicelink.playlist name={self.name!r} track_count={len(self.tracks)}>"

    @property
    def track_count(self) -> int:
        return len(self.tracks)