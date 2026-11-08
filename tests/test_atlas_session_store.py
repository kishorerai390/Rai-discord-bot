import pytest

from voicelink.mongodb import MongoDBHandler


class FakeCollection:
    def __init__(self):
        self.document = None

    async def replace_one(self, query, document, upsert=False):
        self.document = dict(document)

    async def find_one(self, query):
        return dict(self.document) if self.document else None

    async def delete_one(self, query):
        self.document = None


class FakeDatabase:
    def __init__(self):
        self.collection = FakeCollection()

    def __getitem__(self, name):
        assert name == "PlayerSessions"
        return self.collection


@pytest.mark.asyncio
async def test_player_session_snapshot_round_trip_in_atlas_collection():
    previous_db = MongoDBHandler._db
    fake_db = FakeDatabase()
    MongoDBHandler._db = fake_db
    expected = [
        {
            "channel_id": 123,
            "dj": 456,
            "queue": {"tracks": [{"track_id": "encoded-track"}]},
            "position": 42,
        }
    ]

    try:
        await MongoDBHandler.save_last_sessions(expected)
        assert await MongoDBHandler.get_last_sessions() == expected
        await MongoDBHandler.clear_last_sessions()
        assert await MongoDBHandler.get_last_sessions() == []
    finally:
        MongoDBHandler._db = previous_db


@pytest.mark.asyncio
async def test_session_snapshot_requires_initialized_atlas():
    previous_db = MongoDBHandler._db
    MongoDBHandler._db = None
    try:
        with pytest.raises(ConnectionError):
            await MongoDBHandler.save_last_sessions([])
    finally:
        MongoDBHandler._db = previous_db
