"""
Phase 0 Security Remediation Regression Tests.
Verifies credential isolation, removal of authentication bypasses,
strict owner authorization enforcement, and music health endpoint stability.
"""

import json
import os
import time
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from aiohttp import web


def test_no_hardcoded_mongodb_credentials_in_config_and_deploy_files():
    """Verify render.yaml, start_render.sh, and function.py contain no hardcoded MongoDB passwords."""
    root = Path(__file__).resolve().parent.parent
    for rel_path in ("render.yaml", "start_render.sh", "function.py"):
        content = (root / rel_path).read_text(encoding="utf-8")
        assert "kishorerai390_db_user" not in content, f"Hardcoded MongoDB username found in {rel_path}"
        assert "MusicMaid1" not in content, f"Hardcoded MongoDB password found in {rel_path}"
        assert "musicmaid.8gj5cff.mongodb.net" not in content, f"Hardcoded MongoDB cluster host found in {rel_path}"


def test_function_ensure_settings_no_hardcoded_mongo_fallback(tmp_path, monkeypatch):
    """Verify ensure_settings() reads MONGODB_URL from env and does not invent a hardcoded fallback."""
    import function as func

    monkeypatch.setattr(func, "ROOT_DIR", str(tmp_path))
    monkeypatch.delenv("MONGODB_URL", raising=False)
    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    monkeypatch.delenv("MUSIC_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TOKEN", raising=False)
    monkeypatch.delenv("BOT_TOKEN", raising=False)
    monkeypatch.delenv("NEKO_SONGS_BOT_TOKEN", raising=False)
    monkeypatch.delenv("DISCORD_BOT_TOKEN", raising=False)
    monkeypatch.delenv("MAIN_RAI_BOT_TOKEN", raising=False)

    with patch("dotenv.load_dotenv"):
        settings = func.ensure_settings()
        assert not settings.get("mongodb_url"), "ensure_settings() must not populate a hardcoded MongoDB URL"
        assert func.resolve_token() == ""

        monkeypatch.setenv("MONGODB_URL", "mongodb+srv://testuser:testpass@example.mongodb.net/test")
        monkeypatch.setenv("DISCORD_TOKEN", "test_token_value_longer_than_20_chars")
        settings_with_env = func.ensure_settings()
        assert settings_with_env.get("mongodb_url") == "mongodb+srv://testuser:testpass@example.mongodb.net/test"
        assert func.resolve_token() == "test_token_value_longer_than_20_chars"


@pytest.mark.asyncio
async def test_web_auth_require_owner_rejects_bypasses_and_spoofing():
    """Verify AuthManager.require_owner() blocks header spoofing, body spoofing, and non-owners."""
    from web.auth import AuthManager

    mock_db = MagicMock()
    mock_db.get_web_session = AsyncMock(return_value=None)
    auth = AuthManager(bot=None, db=mock_db)

    # 1. Unauthenticated request with spoofed owner headers must raise HTTPUnauthorized (401)
    spoof_req = MagicMock(spec=web.Request)
    spoof_req.headers = {
        "X-Owner-Id": "1457380609641938981",
        "X-Discord-User-Id": "1457380609641938981",
        "X-Rai-Discord-User": "1457380609641938981",
        "Origin": "https://rai-discord-bot.onrender.com",
        "Authorization": "Bearer fake_token",
    }
    spoof_req.cookies = {"rai_session_token": "fake_cookie"}
    spoof_req.query = {}
    spoof_req.method = "POST"

    with pytest.raises(web.HTTPUnauthorized):
        await auth.require_owner(spoof_req)

    # 2. Authenticated non-owner user must raise HTTPForbidden (403)
    normal_session = {
        "session_id": "sess_normal_user",
        "user_id": 999999999999999999,
        "discord_user_id": 999999999999999999,
        "username": "regular_listener",
        "user_data": {"id": 999999999999999999, "is_owner": False},
    }
    auth.get_session_from_request = AsyncMock(return_value=normal_session)
    with pytest.raises(web.HTTPForbidden):
        await auth.require_owner(spoof_req)

    # 3. Authenticated real bot owner must succeed
    owner_session = {
        "session_id": "sess_real_owner",
        "user_id": 1457380609641938981,
        "discord_user_id": 1457380609641938981,
        "username": "kishorerai390",
        "user_data": {"id": 1457380609641938981, "is_owner": True},
    }
    auth.get_session_from_request = AsyncMock(return_value=owner_session)
    verified = await auth.require_owner(spoof_req)
    assert verified["user_id"] == 1457380609641938981


def test_main_immediate_server_blocks_bypasses_and_enforces_owner_auth():
    """Verify main.py has no _master_token, token=owner, passcode=owner, or unauthenticated /api/owner/ access."""
    root = Path(__file__).resolve().parent.parent
    main_src = (root / "main.py").read_text(encoding="utf-8")

    assert "_master_token" not in main_src, "_master_token backdoor must be removed from main.py"
    assert '"rem-owner-direct"' not in main_src, "rem-owner-direct alias must be removed from main.py"
    assert '("owner" in self.path or "creator" in self.path)' not in main_src, "Path-based owner bypass must be removed"
    assert 'passcode in ("owner", "creator"' not in main_src, "Static passcode bypass must be removed"
    assert "def _require_owner_session" in main_src, "Centralized _require_owner_session helper must exist"
