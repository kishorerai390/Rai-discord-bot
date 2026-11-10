import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch

from voicelink.exceptions import NodeNotAvailable, NoNodesAvailable
from voicelink.pool import NodePool, Node
from voicelink.player import Player


@pytest.mark.asyncio
async def test_node_candidate_selection_prioritizes_available_nodes():
    """Verify that get_tracks prioritizes connected and available nodes over unavailable nodes."""
    NodePool._nodes.clear()

    # Create mock node 1: connected but unavailable (e.g. MILLOHOST undergoing reconnect)
    node1 = MagicMock(spec=Node)
    node1._identifier = "MILLOHOST_V4"
    node1.is_connected = True
    node1._available = False
    node1.get_tracks = AsyncMock(side_effect=NodeNotAvailable("The node 'MILLOHOST_V4' is unavailable."))

    # Create mock node 2: connected and available (e.g. SERENETIA_V4)
    node2 = MagicMock(spec=Node)
    node2._identifier = "SERENETIA_V4"
    node2.is_connected = True
    node2._available = True
    mock_track = MagicMock()
    mock_track.title = "Lofi Song"
    node2.get_tracks = AsyncMock(return_value=[mock_track])

    NodePool._nodes["MILLOHOST_V4"] = node1
    NodePool._nodes["SERENETIA_V4"] = node2

    mock_bot = MagicMock()
    mock_bot.user = MagicMock()
    mock_bot.ipc_client = MagicMock()
    mock_guild = MagicMock()
    mock_guild.id = 12345
    mock_guild.me = MagicMock()

    mock_channel = MagicMock()
    mock_channel.guild = mock_guild

    player = Player(client=mock_bot, channel=mock_channel)
    player._node = node1

    # Calling get_tracks should gracefully succeed by choosing node2 or falling over to node2
    tracks = await player.get_tracks("lofi hip hop")
    assert tracks is not None
    assert tracks[0].title == "Lofi Song"
    # Player node should now be updated to node2
    assert player._node == node2


@pytest.mark.asyncio
async def test_node_cluster_handles_all_nodes_unavailable_cleanly():
    """Verify that if all nodes are unavailable, NoNodesAvailable or NodeNotAvailable is raised cleanly."""
    NodePool._nodes.clear()

    node1 = MagicMock(spec=Node)
    node1._identifier = "MILLOHOST_V4"
    node1.is_connected = True
    node1._available = False
    node1.get_tracks = AsyncMock(side_effect=NodeNotAvailable("The node 'MILLOHOST_V4' is unavailable."))

    NodePool._nodes["MILLOHOST_V4"] = node1

    mock_bot = MagicMock()
    mock_bot.user = MagicMock()
    mock_bot.ipc_client = MagicMock()
    mock_guild = MagicMock()
    mock_guild.id = 12345

    mock_channel = MagicMock()
    mock_channel.guild = mock_guild

    player = Player(client=mock_bot, channel=mock_channel)
    player._node = node1

    with pytest.raises(NodeNotAvailable) as exc_info:
        await player.get_tracks("lofi hip hop")

    assert "The node 'MILLOHOST_V4' is unavailable." in str(exc_info.value)
