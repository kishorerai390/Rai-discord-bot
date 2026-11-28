"""
Phase 0.1 Session Revocation Hardening Regression Tests.
Verifies SQLite authoritative session validation, stale cache eviction,
expiry, logout invalidation, and multi-worker revocation.
"""

import datetime
import pytest
from unittest.mock import MagicMock
from aiohttp import web

from database.database import Database
from web.auth import AuthManager


def _make_request(session_id: str) -> MagicMock:
    req = MagicMock(spec=web.Request)
    req.cookies = {"rai_session": session_id}
    req.headers = {}
    req.query = {}
    return req


@pytest.mark.asyncio
async def test_valid_active_session(tmp_path):
    """1. Valid active session persisted in SQLite authenticates properly."""
    db = Database(str(tmp_path / "test_auth.db"))
    await db.connect()
    try:
        auth = AuthManager(bot=None, db=db)
        sid = await auth.create_session_for_user(
            discord_user={"id": "111222333444", "username": "ActiveUser", "guilds": []},
            is_admin_override=False,
        )
        sess = await auth.get_session_from_request(_make_request(sid))
        assert sess is not None
        assert int(sess["user_id"]) == 111222333444
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_revoked_session_rejected(tmp_path):
    """2. Session revoked via invalidate_session() is rejected immediately."""
    db = Database(str(tmp_path / "test_auth.db"))
    await db.connect()
    try:
        auth = AuthManager(bot=None, db=db)
        sid = await auth.create_session_for_user(
            discord_user={"id": "111222333444", "username": "RevokeUser", "guilds": []},
        )
        assert await auth.invalidate_session(sid) is True
        assert await auth.get_session_from_request(_make_request(sid)) is None
        assert sid not in auth._memory_sessions
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_deleted_sqlite_session_evicts_stale_memory_cache(tmp_path):
    """3. Deleted SQLite session evicts stale _memory_sessions entry and fails closed."""
    db = Database(str(tmp_path / "test_auth.db"))
    await db.connect()
    try:
        auth = AuthManager(bot=None, db=db)
        sid = await auth.create_session_for_user(
            discord_user={"id": "555666777888", "username": "StaleUser", "guilds": []},
        )
        assert sid in auth._memory_sessions

        # Delete directly from SQLite while leaving stale entry in _memory_sessions
        await db.delete_web_session(sid)
        assert await db.get_web_session(sid) is None
        assert sid in auth._memory_sessions

        # Lookup must consult DB, evict stale cache, and return None
        assert await auth.get_session_from_request(_make_request(sid)) is None
        assert sid not in auth._memory_sessions
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_expired_session_rejected_and_cleaned_up(tmp_path):
    """4. Expired session is rejected and invalidated."""
    db = Database(str(tmp_path / "test_auth.db"))
    await db.connect()
    try:
        auth = AuthManager(bot=None, db=db)
        sid = await auth.create_session_for_user(
            discord_user={"id": "999888777666", "username": "ExpiredUser", "guilds": []},
            expires_in=-10,  # Already expired
        )
        assert await auth.get_session_from_request(_make_request(sid)) is None
        assert sid not in auth._memory_sessions
        assert await db.get_web_session(sid) is None
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_logout_invalidation(tmp_path):
    """5. Logout handler invalidates session in memory and SQLite and clears cookie."""
    from web.api import ApiRouter

    db = Database(str(tmp_path / "test_auth.db"))
    await db.connect()
    try:
        router = ApiRouter(db=db, bot=None)
        auth = router.auth
        sid = await auth.create_session_for_user(
            discord_user={"id": "777888999000", "username": "LogoutUser", "guilds": []},
        )
        resp = await router.auth_logout(_make_request(sid))
        assert resp.status == 200
        assert sid not in auth._memory_sessions
        assert await db.get_web_session(sid) is None
        assert await auth.get_session_from_request(_make_request(sid)) is None
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_multi_worker_session_revocation(tmp_path):
    """6. Two independent AuthManager instances sharing SQLite enforce cross-worker revocation."""
    db_path = str(tmp_path / "shared_workers.db")
    db_worker1 = Database(db_path)
    db_worker2 = Database(db_path)
    await db_worker1.connect()
    await db_worker2.connect()
    try:
        worker1 = AuthManager(bot=None, db=db_worker1)
        worker2 = AuthManager(bot=None, db=db_worker2)

        sid = await worker1.create_session_for_user(
            discord_user={"id": "222333444555", "username": "MultiWorkerUser", "guilds": []},
        )
        # Worker 2 authenticates and caches the session in its own _memory_sessions
        sess2 = await worker2.get_session_from_request(_make_request(sid))
        assert sess2 is not None
        assert sid in worker2._memory_sessions

        # Worker 1 logs out / revokes the session in shared SQLite
        await worker1.invalidate_session(sid)

        # Worker 2 must reject the request and evict its stale cache
        assert await worker2.get_session_from_request(_make_request(sid)) is None
        assert sid not in worker2._memory_sessions
    finally:
        await db_worker1.close()
        await db_worker2.close()
