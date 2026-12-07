"""
Centralized Discord Application Emoji registry for KROVEX / Rem.
Supports static (<:name:id>) and animated (<a:name:id>) application emojis,
with automatic runtime animated-flag detection via bot.fetch_application_emojis().
"""

from __future__ import annotations

from typing import Dict, Tuple
import discord

# (emoji_name, emoji_id, fallback_unicode)
APP_EMOJIS: Dict[str, Tuple[str, int, str]] = {
    "musicbeat": ("7670musicbeat", 1579559019796766792, "🎶"),
    "spotifydownload": ("6163spotifydownload", 1579559016080871634, "⬇️"),
    "spotifyfavourite": ("2841spotifyfavourite", 1579559012649664643, "💜"),
    "spotifyqueueadd": ("8005spotifyqueueadd", 1579559009487163693, "➕"),
    "musicnotes": ("76145musicnotes", 1579559006438162524, "🎵"),
    "blackcrown": ("blackcrown", 1579559003812405359, "👑"),
    "heartweb": ("heartweb", 1579559001123983501, "🌐"),
    "aec": ("aec", 1579558998213009579, "✨"),
    "grayangelheart": ("grayangelheart", 1579558995805347910, "🤍"),
    "redcheck": ("redcheck", 1579558991095140503, "✅"),
    "yaeheartsparkles": ("7348yaeheartsparkles", 1571128769341825065, "✨"),
    "spotifypause": ("9744spotifypause", 1579565830490955928, "⏸️"),
    "whitesparklies": ("whitesparklies", 1579565827873702052, "✨"),
    "pinkheartscluster": ("pinkheartscluster", 1579565823771672638, "💖"),
    "pinkexclaimbounce": ("pinkexclaimbounce", 1579565820886122786, "❗"),
    "hearts": ("hearts", 1579565818067558491, "❤️"),
    "angelwblobbored": ("angelwblobbored", 1579565814728753315, "😴"),
    "whitebutterfly": ("whitebutterfly", 1579565809510912081, "🦋"),
    "nextpage": ("nextpage", 1579565806659051763, "⏭️"),
    "lastpage": ("lastpage", 1579565804163432649, "⏮️"),
}

# Populated at runtime from bot.fetch_application_emojis()
_ANIMATED_MAP: Dict[int, bool] = {}


def get_emoji(key: str) -> str:
    """Return formatted Discord custom emoji string (<:name:id> or <a:name:id>)."""
    entry = APP_EMOJIS.get(key)
    if not entry:
        return key
    name, emoji_id, _ = entry
    prefix = "a" if _ANIMATED_MAP.get(emoji_id, False) else ""
    return f"<{prefix}:{name}:{emoji_id}>"


def get_partial_emoji(key: str) -> discord.PartialEmoji | str:
    """Return a discord.PartialEmoji suitable for UI buttons and select options."""
    entry = APP_EMOJIS.get(key)
    if not entry:
        return key
    name, emoji_id, _ = entry
    return discord.PartialEmoji(
        name=name,
        id=emoji_id,
        animated=_ANIMATED_MAP.get(emoji_id, False),
    )


async def sync_application_emojis(bot: discord.Client) -> int:
    """Fetch application emojis once so animated flags are exact for UI components."""
    if not hasattr(bot, "fetch_application_emojis"):
        return 0
    try:
        emojis = await bot.fetch_application_emojis()
        for em in emojis or ():
            _ANIMATED_MAP[int(em.id)] = bool(getattr(em, "animated", False))
        return len(_ANIMATED_MAP)
    except Exception:
        return 0
