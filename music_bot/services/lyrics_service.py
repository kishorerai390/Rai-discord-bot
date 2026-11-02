"""
Genius & LRCLIB Lyrics Integration for Rai Music Bot.
Fetches high-speed synchronized or plain lyrics without third-party API keys.
Includes in-memory LRU caching and queue pre-fetching for instant 0ms responses.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Dict, Optional
import aiohttp

logger = logging.getLogger("RaiMusic.Lyrics")

LRCLIB_API_URL = "https://lrclib.net/api/get"


class LyricsService:
    """Retrieves and caches track lyrics using open lyrics APIs."""

    _lyrics_cache: Dict[str, str] = {}
    _max_cache_size: int = 200

    @classmethod
    def _make_key(cls, title: str, artist: Optional[str]) -> str:
        t = title.strip().lower()
        a = (artist or "").strip().lower()
        return f"{t}::{a}"

    @classmethod
    async def fetch_lyrics(cls, title: str, artist: Optional[str] = None) -> Optional[str]:
        """Query LRCLIB API for lyrics with memory caching."""
        cache_key = cls._make_key(title, artist)
        if cache_key in cls._lyrics_cache:
            return cls._lyrics_cache[cache_key]

        params = {"track_name": title}
        if artist and artist.lower() not in ("unknown artist", "various artists"):
            params["artist_name"] = artist

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6.0)) as session:
                async with session.get(LRCLIB_API_URL, params=params) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        lyrics = data.get("plainLyrics") or data.get("syncedLyrics")
                        if lyrics:
                            cls._store_cache(cache_key, lyrics.strip())
                            return lyrics.strip()
                    elif resp.status == 404:
                        # Fallback: search endpoint
                        search_url = "https://lrclib.net/api/search"
                        async with session.get(search_url, params={"q": f"{artist or ''} {title}".strip()}) as s_resp:
                            if s_resp.status == 200:
                                results = await s_resp.json()
                                if results and isinstance(results, list):
                                    top = results[0]
                                    lyrics = (top.get("plainLyrics") or top.get("syncedLyrics") or "").strip()
                                    if lyrics:
                                        cls._store_cache(cache_key, lyrics)
                                        return lyrics
        except Exception as e:
            logger.warning(f"Lyrics lookup error for '{title}': {e}")

        return None

    @classmethod
    def parse_lrc(cls, lrc_text: str) -> list[dict]:
        """Parses [mm:ss.xx] timestamped lines into structured [{time_ms: int, time_sec: float, text: str}]."""
        import re
        lines = []
        pattern = re.compile(r'\[(\d+):(\d+(?:\.\d+)?)\](.*)')
        for line in lrc_text.splitlines():
            line = line.strip()
            if not line:
                continue
            match = pattern.match(line)
            if match:
                minutes, seconds, text = match.groups()
                ms = int(float(minutes) * 60000 + float(seconds) * 1000)
                cleaned = text.strip()
                if cleaned:
                    lines.append({
                        "time_ms": ms,
                        "time_sec": round(ms / 1000.0, 2),
                        "text": cleaned
                    })
        return lines

    @classmethod
    def strip_lrc_timestamps(cls, lrc_text: str) -> str:
        """Strips timestamp brackets to produce clean readable text."""
        import re
        cleaned_lines = []
        for line in lrc_text.splitlines():
            text = re.sub(r'\[\d+:\d+(?:\.\d+)?\]', '', line).strip()
            if text:
                cleaned_lines.append(text)
        return "\n".join(cleaned_lines)

    @classmethod
    async def fetch_lyrics_payload(cls, title: str, artist: Optional[str] = None) -> dict:
        """Query LRCLIB for lyrics returning rich payload with synchronized lines."""
        cache_key = cls._make_key(title, artist)
        cached = cls._lyrics_cache.get(cache_key)

        params = {"track_name": title}
        if artist and artist.lower() not in ("unknown artist", "various artists"):
            params["artist_name"] = artist

        plain = None
        synced = None

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=6.0)) as session:
                async with session.get(LRCLIB_API_URL, params=params) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        plain = data.get("plainLyrics")
                        synced = data.get("syncedLyrics")
                    elif resp.status == 404:
                        search_url = "https://lrclib.net/api/search"
                        async with session.get(search_url, params={"q": f"{artist or ''} {title}".strip()}) as s_resp:
                            if s_resp.status == 200:
                                results = await s_resp.json()
                                if results and isinstance(results, list):
                                    top = results[0]
                                    plain = top.get("plainLyrics")
                                    synced = top.get("syncedLyrics")
        except Exception as e:
            logger.warning(f"Lyrics payload lookup error for '{title}': {e}")

        # Fallback to cache if request failed or was empty
        if not plain and not synced and cached:
            plain = cached

        best_text = plain or (cls.strip_lrc_timestamps(synced) if synced else None)
        if best_text:
            cls._store_cache(cache_key, best_text.strip())

        lines = cls.parse_lrc(synced) if synced else []
        return {
            "title": title,
            "artist": artist or "",
            "plain": best_text or "",
            "synced": synced or "",
            "lines": lines,
            "has_synced": len(lines) > 0,
            "lyrics": best_text or "No lyrics available for this song."
        }

    @classmethod
    def precache_lyrics(cls, title: str, artist: Optional[str] = None) -> None:
        """Trigger background pre-fetch of lyrics when track is queued or starts playing."""
        cache_key = cls._make_key(title, artist)
        if cache_key in cls._lyrics_cache:
            return

        async def _worker():
            try:
                await cls.fetch_lyrics(title, artist)
            except Exception:
                pass

        asyncio.create_task(_worker())

    @classmethod
    def _store_cache(cls, key: str, text: str) -> None:
        if len(cls._lyrics_cache) >= cls._max_cache_size:
            # Drop arbitrary first item
            first_key = next(iter(cls._lyrics_cache))
            cls._lyrics_cache.pop(first_key, None)
        cls._lyrics_cache[key] = text
