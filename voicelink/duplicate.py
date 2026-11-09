"""Cross-source duplicate detection helpers for queued music tracks."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Optional, Tuple


def _normalise_text(value: object) -> str:
    """Normalise spelling/punctuation without removing version descriptors."""
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = "".join(
        char if char.isalnum() else " "
        for char in text
    )
    return " ".join(text.split())


def track_identity(track: object) -> Optional[Tuple[str, str]]:
    """Return a conservative title/artist identity, or None if metadata is weak.

    Version words such as remix, live, acoustic, instrumental and edit are
    intentionally retained so legitimate alternate versions remain distinct.
    """
    title = _normalise_text(getattr(track, "title", ""))
    artist = _normalise_text(getattr(track, "author", ""))
    if not title or title in {"unknown", "untitled"}:
        return None
    if not artist or artist in {"unknown", "various artists", "n a", "none"}:
        return None
    return title, artist


def is_duplicate_track(track: object, existing: Iterable[object]) -> bool:
    """Match identical source URIs or exact normalised title/artist pairs."""
    uri = getattr(track, "uri", None)
    identity = track_identity(track)
    for candidate in existing:
        candidate_uri = getattr(candidate, "uri", None)
        if uri and candidate_uri and uri == candidate_uri:
            return True
        if identity is not None and identity == track_identity(candidate):
            return True
    return False
