import pytest
import aiosqlite
import tempfile
import os
from unittest.mock import AsyncMock, MagicMock, patch
from database.database import Database
from database.migrations import run_migrations
from voicelink.mongodb import MongoDBHandler


@pytest.mark.asyncio
async def test_migration_53_and_database_login_history():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = os.path.join(tmp_dir, "test.db")
        db = Database(db_path=db_path)
        await db.connect()

        # Run migrations
        await run_migrations(db._db)

        # Verify table exists and records can be written
        recorded = await db.record_login_history(
            user_id="1457380609641938981",
            username="kishorerai390",
            display_name="Kishore (Rem Creator)",
            avatar_url="https://cdn.discordapp.com/avatars/1457380609641938981/test.png",
            login_method="discord_oauth",
            ip_address="127.0.0.1",
            user_agent="Mozilla/5.0 Test",
            status="success",
            session_id="sess_12345",
        )
        assert recorded is True

        # Record second login for another user
        await db.record_login_history(
            user_id="999888777",
            username="alice",
            display_name="Alice",
            login_method="passkey",
            ip_address="192.168.1.10",
            status="success",
            session_id="sess_67890",
        )

        # Retrieve user-specific history
        user_history = await db.get_login_history(user_id="1457380609641938981")
        assert len(user_history) == 1
        assert user_history[0]["username"] == "kishorerai390"
        assert user_history[0]["login_method"] == "discord_oauth"
        assert user_history[0]["ip_address"] == "127.0.0.1"

        # Retrieve all history (owner view)
        all_history = await db.get_login_history()
        assert len(all_history) == 2

        await db.close()


@pytest.mark.asyncio
async def test_mongodb_login_history():
    mock_db = MagicMock()
    mock_col = MagicMock()
    mock_col.insert_one = AsyncMock(return_value=MagicMock(inserted_id="mock_id"))
    mock_cursor = MagicMock()
    mock_cursor.sort.return_value = mock_cursor
    mock_cursor.skip.return_value = mock_cursor
    mock_cursor.limit.return_value = mock_cursor
    mock_cursor.to_list = AsyncMock(return_value=[
        {
            "user_id": "1457380609641938981",
            "username": "kishorerai390",
            "login_method": "discord_oauth",
            "status": "success",
            "created_at": "2026-11-12T00:00:00+00:00"
        }
    ])
    mock_db.__getitem__.return_value = mock_col
    mock_col.find.return_value = mock_cursor

    MongoDBHandler._client = MagicMock()
    MongoDBHandler._db = mock_db

    success = await MongoDBHandler.record_login_history(
        user_id="1457380609641938981",
        username="kishorerai390",
        login_method="discord_oauth"
    )
    assert success is True
    mock_col.insert_one.assert_called_once()

    history = await MongoDBHandler.get_login_history(user_id="1457380609641938981")
    assert len(history) == 1
    assert history[0]["username"] == "kishorerai390"


@pytest.mark.asyncio
async def test_player_play_volume_filter_safety():
    from voicelink.player import Player

    player = Player.__new__(Player)
    player._node = MagicMock()
    player._voice_state = {"sessionId": "s123", "event": {"token": "t123", "endpoint": "e123"}}
    player.channel = MagicMock(id=111)
    player._guild = MagicMock(id=222)
    player._volume = 80
    player._target_volume = 80
    player.loudness_enabled = True
    player.ducking_active = False
    player._filters = MagicMock()
    player._filters.get_all_payloads.return_value = {}

    sent_data = []

    async def mock_send(method=None, query=None, data=None):
        sent_data.append(data)
        return {"status": "ok"}

    player.send = mock_send

    mock_track = MagicMock()
    mock_track.track_id = "test_track_id"
    mock_track.title = "Test Song"
    mock_track.author = "Test Artist"
    mock_track.uri = "https://www.youtube.com/watch?v=123"
    mock_track.source = "youtube"
    mock_track.end_time = None

    await player.play(mock_track)

    assert len(sent_data) >= 1
    play_payload = sent_data[0]
    # Check that volume is at root level
    assert "volume" in play_payload
    assert play_payload["volume"] > 0
    # Check that volume is NOT inside filters
    if "filters" in play_payload:
        assert "volume" not in play_payload["filters"]
