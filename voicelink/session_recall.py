"""Reusable session recall for Rem.

Restores the active song and queued tracks from ``last-session.json`` (or the
guild's playback history as a fallback) into an existing player. Kept outside
the cogs/controller so all recall entry points share one implementation.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

logger = logging.getLogger("musicmaid")


def _load_snapshot(guild_id: int, channel_id: int) -> Optional[dict]:
    try:
        import function as func
        from voicelink.config import Config

        sessions = func.open_json(Config.LAST_SESSION_FILE_DIR) or []
        if isinstance(sessions, dict):
            sessions = [sessions]
        for entry in sessions:
            if int(entry.get("guild_id") or 0) == guild_id or int(entry.get("channel_id") or 0) == channel_id:
                return entry
    except Exception as exc:
        logger.debug(f"[SessionRecall] Could not read last-session.json: {exc}")
    return None


async def recall_session_for_player(player: Any, *, requester: Any = None) -> bool:
    """Restore the previous session's song/queue into ``player`` and play it."""
    if player is None:
        return False
    guild = getattr(player, "guild", None)
    channel = getattr(player, "channel", None)
    if guild is None or channel is None:
        return False
    if getattr(player, "current", None) or not getattr(getattr(player, "queue", None), "is_empty", True):
        return False

    snapshot = _load_snapshot(int(guild.id), int(getattr(channel, "id", 0) or 0))
    restored = 0
    if snapshot:
        track_ids = []
        if snapshot.get("current_track_id"):
            track_ids.append(snapshot["current_track_id"])
        for track_data in (snapshot.get("queue") or {}).get("tracks", []):
            tid = track_data.get("track_id")
            if tid and tid not in track_ids:
                track_ids.append(tid)
        requester_obj = requester or guild.get_member(snapshot.get("dj"))
        try:
            import voicelink
            for tid in track_ids:
                try:
                    decoded = voicelink.Track.decode(tid)
                    player.queue._queue.append(
                        voicelink.Track(track_id=tid, info=decoded, requester=requester_obj)
                    )
                    restored += 1
                except Exception:
                    continue
            player.queue._position = -1
            if "volume" in snapshot:
                await player.set_volume(max(0, min(150, int(snapshot["volume"]))))
        except Exception as exc:
            logger.debug(f"[SessionRecall] Snapshot restore failed for guild {guild.id}: {exc}")

    if getattr(player.queue, "is_empty", True):
        try:
            from music_bot.database.db import MusicDatabase, MUSIC_DATABASE_PATH
            from pathlib import Path

            history = await MusicDatabase(Path(MUSIC_DATABASE_PATH)).get_history(int(guild.id), limit=1)
            if history:
                entry = history[0]
                query = entry.get("url") or f"ytmsearch:{entry.get('title', '')} {entry.get('artist', '')}".strip()
                tracks = await player.get_tracks(query, requester=requester)
                if tracks:
                    if hasattr(tracks, "tracks"):
                        tracks = tracks.tracks
                    await player.add_track(tracks[0])
                    restored = 1
        except Exception as exc:
            logger.debug(f"[SessionRecall] History fallback failed for guild {guild.id}: {exc}")

    if restored == 0:
        return False

    await player.do_next()
    if snapshot and snapshot.get("is_paused"):
        await player.set_pause(True, requester)
    if snapshot and snapshot.get("position"):
        try:
            await player.seek(int(snapshot["position"]), requester)
        except Exception:
            pass
    logger.info(
        f"[SessionRecall] Guild {guild.id}: restored {restored} track(s) "
        f"from {'last-session.json' if snapshot else 'playback history'}."
    )
    return True
