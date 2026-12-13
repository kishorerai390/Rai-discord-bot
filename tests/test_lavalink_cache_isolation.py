import pytest
from unittest.mock import AsyncMock, MagicMock

from voicelink.pool import Node, NodePool


@pytest.mark.asyncio
async def test_resolver_cache_is_isolated_between_lavalink_nodes():
    """A track encoded by one Lavalink node must never be reused on another."""
    NodePool._RESOLVER_CACHE.clear()

    bot = MagicMock()
    bot.add_listener = MagicMock()

    node_a = Node(
        pool=NodePool,
        bot=bot,
        host="node-a.example",
        port=443,
        password="test",
        identifier="NODE_A",
        secure=True,
    )
    node_b = Node(
        pool=NodePool,
        bot=bot,
        host="node-b.example",
        port=443,
        password="test",
        identifier="NODE_B",
        secure=True,
    )

    def response(encoded):
        return {
            "loadType": "track",
            "data": {
                "encoded": encoded,
                "info": {
                    "identifier": "same-song",
                    "title": "Same Song",
                    "author": "Test Artist",
                    "length": 180000,
                    "isSeekable": True,
                    "isStream": False,
                    "uri": "https://www.youtube.com/watch?v=testsong",
                    "artworkUrl": None,
                    "sourceName": "youtube",
                },
            },
        }

    node_a.send = AsyncMock(return_value=response("ENCODED_BY_NODE_A"))
    node_b.send = AsyncMock(return_value=response("ENCODED_BY_NODE_B"))

    try:
        tracks_a = await node_a.get_tracks("same song", search_type="ytmsearch")
        tracks_b = await node_b.get_tracks("same song", search_type="ytmsearch")
        tracks_a_cached = await node_a.get_tracks("same song", search_type="ytmsearch")

        assert tracks_a[0].track_id == "ENCODED_BY_NODE_A"
        assert tracks_b[0].track_id == "ENCODED_BY_NODE_B"
        assert tracks_a_cached[0].track_id == "ENCODED_BY_NODE_A"
        assert node_a.send.await_count == 1
        assert node_b.send.await_count == 1
    finally:
        for node in (node_a, node_b):
            session = getattr(node, "_session", None)
            if session and not session.closed:
                await session.close()
