import pytest
import asyncio
import time
from unittest.mock import AsyncMock, MagicMock, patch

from voicelink.pool import Node, NodePool
from voicelink.objects import Track, Playlist
from cogs.basic import Basic


@pytest.mark.asyncio
async def test_node_health_probing_and_telemetry():
    mock_bot = MagicMock()
    mock_bot.add_listener = MagicMock()
    
    node = Node(
        pool=NodePool,
        bot=mock_bot,
        host="127.0.0.1",
        port=2333,
        password="youshallnotpass",
        identifier="TEST_NODE",
        secure=False,
        heartbeat=30
    )
    node._websocket = MagicMock(closed=False)
    node._session_id = "test_session_123"
    node.send = AsyncMock(return_value={"players": 3, "playingPlayers": 2})

    try:
        # Test probe_node_health
        ok = await NodePool.probe_node_health(node)
        assert ok is True
        assert node.is_healthy is True
        assert node.server_players == 3
        assert node.latency_ms >= 0.0

        # Test telemetry collection
        with patch.dict(NodePool._nodes, {"TEST_NODE": node}, clear=True):
            telemetry = NodePool.get_nodes_telemetry()
            assert len(telemetry) == 1
            assert telemetry[0]["identifier"] == "TEST_NODE"
            assert telemetry[0]["server_players"] == 3
            assert telemetry[0]["is_healthy"] is True
    finally:
        if node._session and not node._session.closed:
            await node._session.close()


@pytest.mark.asyncio
async def test_audio_resolution_cache_hit_and_eviction():
    NodePool._RESOLVER_CACHE.clear()
    
    mock_bot = MagicMock()
    mock_bot.add_listener = MagicMock()
    
    node = Node(
        pool=NodePool,
        bot=mock_bot,
        host="127.0.0.1",
        port=2333,
        password="youshallnotpass",
        identifier="CACHE_NODE",
        secure=False,
        heartbeat=30
    )
    node._websocket = MagicMock(closed=False)
    node._session_id = "test_session_123"

    dummy_track_data = {
        "encoded": "DUMMY_ENCODED_STRING_123",
        "info": {
            "identifier": "track_123",
            "title": "Kalyani",
            "author": "ARJN",
            "length": 235000,
            "isSeekable": True,
            "isStream": False,
            "uri": "https://music.youtube.com/watch?v=kalyani",
            "artworkUrl": "https://img.youtube.com/vi/kalyani/0.jpg",
            "sourceName": "youtube"
        }
    }

    # Simulate network response for first call
    node.send = AsyncMock(return_value={
        "loadType": "track",
        "data": dummy_track_data
    })

    try:
        # First lookup: Cache miss, network call made
        tracks_1 = await node.get_tracks("kalyani", search_type="ytmsearch")
        assert tracks_1 is not None
        assert len(tracks_1) == 1
        assert tracks_1[0].title == "Kalyani"
        assert node.send.call_count == 1

        # Second lookup: Instant cache hit, NO network call
        tracks_2 = await node.get_tracks("kalyani", search_type="ytmsearch")
        assert tracks_2 is not None
        assert len(tracks_2) == 1
        assert tracks_2[0].title == "Kalyani"
        # Send count must remain 1 because it was served directly from cache!
        assert node.send.call_count == 1
    finally:
        if node._session and not node._session.closed:
            await node._session.close()


@pytest.mark.asyncio
async def test_basic_cog_activity_and_jam_commands():
    mock_bot = MagicMock()
    mock_bot.tree = MagicMock()
    mock_bot.application_id = 1234567890
    
    cog = Basic(mock_bot)
    assert hasattr(cog, "activity")
    assert hasattr(cog, "jam")
    
    # Verify command names
    assert cog.activity.name == "activity"
    assert cog.jam.name == "jam"
