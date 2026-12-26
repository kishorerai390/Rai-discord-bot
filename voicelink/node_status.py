"""Shared Lavalink node status helpers.

This module intentionally contains no I/O and no credentials. It centralises
user-facing node messages, safe error classification/redaction, and the small
in-memory registry used to hold a ``/play`` request while a node recovers.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

# User-facing status messages. Keep these free of hostnames, passwords and
# other deployment details so they are safe to show in any Discord channel.
NODE_RECONNECTING = "⚠️ Audio server is reconnecting. Please wait."
NODE_AUTH_FAILED = "⚠️ Audio server authentication failed. Contact the bot owner."
NODE_UNAVAILABLE = "⚠️ Music service is temporarily unavailable."
NODE_RECOVERED = "✅ Audio server reconnected. Music is ready!"

AUTH_ERROR_MARKERS = (
    "authentication failed",
    "invalid password",
    "missing credentials",
    "placeholder credentials",
    "password for node",
    "password is invalid",
    "unauthorized",
    "http 401",
    "status code 401",
    "http 403",
    "status code 403",
)

RECONNECTING_MARKERS = (
    "reconnecting",
    "reconnect cooldown",
    "retry in",
    "trying to reconnect",
    "connection refused",
    "cannot connect",
    "clientconnectorerror",
    "server disconnected",
    "handshake failed",
)

UNAVAILABLE_MARKERS = (
    "no nodes available",
    "no healthy, connected nodes",
    "is unavailable",
    "nodenotavailable",
    "http 404",
    "http 500",
    "http 502",
    "http 503",
    "http 504",
    "bad gateway",
    "service unavailable",
    "gateway timeout",
    "proxy error",
    "upstream",
    "<html",
    "openresty",
)

# Error text is logged in structured events. Strip anything that could carry a
# credential before it reaches a log sink (Render logs are user-visible).
_SECRET_PATTERN = re.compile(
    r"(?i)\b(authorization|password|passwd|pass|token|secret|api[_-]?key)\s*[:=]\s*[^\s,;\]}]+"
)
_URL_CREDENTIAL_PATTERN = re.compile(r"(?i)\b(https?|wss?)://[^\s/@]+:[^\s/@]+@")


def classify_node_error(error: object) -> str:
    """Classify a node error as ``auth``, ``reconnecting``, ``unavailable`` or ``unknown``."""
    text = str(error or "").lower()
    if any(marker in text for marker in AUTH_ERROR_MARKERS):
        return "auth"
    if any(marker in text for marker in RECONNECTING_MARKERS):
        return "reconnecting"
    if any(marker in text for marker in UNAVAILABLE_MARKERS):
        return "unavailable"
    return "unknown"


def message_for_node_error(error: object) -> str:
    """Return the user-facing message matching a node error."""
    kind = classify_node_error(error)
    if kind == "auth":
        return NODE_AUTH_FAILED
    if kind == "reconnecting":
        return NODE_RECONNECTING
    return NODE_UNAVAILABLE


def is_temporary_node_error(error: object) -> bool:
    """Whether a playback failure is caused by a node outage, not a bad track."""
    text = str(error or "").lower()
    if classify_node_error(error) in ("auth", "reconnecting"):
        return True
    return any(marker in text for marker in (
        "no nodes available",
        "no healthy, connected nodes",
        "is unavailable",
        "nodenotavailable",
    ))


def safe_error_detail(error: object, limit: int = 200) -> str:
    """Redact credentials from an error before logging it."""
    text = str(error or "").strip()
    text = _SECRET_PATTERN.sub(lambda m: f"{m.group(1)}=[REDACTED]", text)
    text = _URL_CREDENTIAL_PATTERN.sub(lambda m: f"{m.group(1)}://[REDACTED]@", text)
    text = text.replace("\n", " ").replace("\r", " ")
    return text[:limit] or "empty error"


@dataclass(frozen=True)
class PendingPlayback:
    """A ``/play`` request kept until an audio node becomes healthy again."""

    guild_id: int
    requester_id: int
    query: str
    start: str
    end: str


class PendingPlaybackRegistry:
    """Bounded, deduplicated registry of requests waiting for node recovery."""

    def __init__(self, max_entries: int = 500, max_age_seconds: float = 600.0) -> None:
        self._max_entries = max(1, int(max_entries))
        self._max_age_seconds = max(30.0, float(max_age_seconds))
        self._entries: Dict[Tuple[int, int, str, str, str], PendingPlayback] = {}
        self._added_at: Dict[Tuple[int, int, str, str, str], float] = {}

    def _prune_expired(self) -> None:
        """Drop requests older than the TTL so old songs never play hours later."""
        cutoff = time.monotonic() - self._max_age_seconds
        expired = [key for key, ts in self._added_at.items() if ts < cutoff]
        for key in expired:
            self._entries.pop(key, None)
            self._added_at.pop(key, None)

    @staticmethod
    def _key(
        guild_id: int,
        requester_id: int,
        query: str,
        start: str,
        end: str,
    ) -> Tuple[int, int, str, str, str]:
        normalised_query = " ".join(str(query or "").lower().split())
        return (int(guild_id), int(requester_id), normalised_query, str(start or "0"), str(end or "0"))

    def add(
        self,
        *,
        guild_id: int,
        requester_id: int,
        query: str,
        start: str = "0",
        end: str = "0",
    ) -> bool:
        """Store a request. Returns False when it is already pending (no duplicates)."""
        self._prune_expired()
        key = self._key(guild_id, requester_id, query, start, end)
        if key in self._entries:
            return False
        if len(self._entries) >= self._max_entries:
            # Drop the oldest waiting request; recovery cannot wait forever.
            oldest = next(iter(self._entries))
            self._entries.pop(oldest)
            self._added_at.pop(oldest, None)
        self._added_at[key] = time.monotonic()
        self._entries[key] = PendingPlayback(
            guild_id=int(guild_id),
            requester_id=int(requester_id),
            query=str(query or ""),
            start=str(start or "0"),
            end=str(end or "0"),
        )
        return True

    def guild_ids(self) -> List[int]:
        self._prune_expired()
        return sorted({entry.guild_id for entry in self._entries.values()})

    def drain(self, guild_id: int) -> List[PendingPlayback]:
        """Remove and return every pending request for a guild (exactly once)."""
        self._prune_expired()
        keys = [key for key, entry in self._entries.items() if entry.guild_id == int(guild_id)]
        entries = [self._entries.pop(key) for key in keys]
        for key in keys:
            self._added_at.pop(key, None)
        return entries

    def clear_guild(self, guild_id: int) -> None:
        self.drain(guild_id)

    def size(self) -> int:
        self._prune_expired()
        return len(self._entries)


pending_playback = PendingPlaybackRegistry()
