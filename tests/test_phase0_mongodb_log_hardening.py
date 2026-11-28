"""
Phase 0 Pre-Deployment Patch: MongoDB URI Log Hardening Regression Test.
Verifies sensitive URI components (username, password, host, query params)
never appear in captured logs during MongoDBHandler.init() even at DEBUG level.
"""

import logging
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from voicelink.mongodb import MongoDBHandler


@pytest.mark.asyncio
async def test_mongodb_init_does_not_log_uri_or_credentials(caplog):
    """Ensure MongoDBHandler.init() never logs the connection URI or credentials at DEBUG level."""
    secret_user = "secret_db_user_99"
    secret_pass = "SuperSecretPass!42"
    secret_host = "private-cluster.example.mongodb.net"
    secret_query = "retryWrites=true&w=majority&authSource=admin"
    test_uri = f"mongodb+srv://{secret_user}:{secret_pass}@{secret_host}/?{secret_query}"
    test_db = "TestMusicDB"

    mock_client = MagicMock()
    mock_client.server_info = AsyncMock(return_value={"ok": 1})
    mock_db_obj = MagicMock()
    mock_client.__getitem__.return_value = mock_db_obj

    # Reset class state cleanly for isolated test
    orig_client = MongoDBHandler._client
    orig_db = MongoDBHandler._db
    orig_settings = MongoDBHandler._settings_db
    orig_users = MongoDBHandler._users_db
    MongoDBHandler._client = None

    try:
        with caplog.at_level(logging.DEBUG, logger="musicmaid.db"):
            with patch("voicelink.mongodb.AsyncIOMotorClient", return_value=mock_client):
                await MongoDBHandler.init(test_uri, test_db)

        full_log = "\n".join(rec.getMessage() for rec in caplog.records)
        assert "TestMusicDB" in full_log, "Useful database name diagnostic should still be logged"
        assert secret_user not in full_log, "MongoDB username must never appear in logs"
        assert secret_pass not in full_log, "MongoDB password must never appear in logs"
        assert secret_host not in full_log, "MongoDB host must never appear in logs"
        assert secret_query not in full_log, "MongoDB query params must never appear in logs"
        assert "mongodb+srv://" not in full_log, "MongoDB URI scheme must never appear in logs"
    finally:
        MongoDBHandler._client = orig_client
        MongoDBHandler._db = orig_db
        MongoDBHandler._settings_db = orig_settings
        MongoDBHandler._users_db = orig_users
