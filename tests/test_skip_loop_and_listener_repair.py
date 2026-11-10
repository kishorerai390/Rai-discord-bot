import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch

from cogs.listeners import Listeners
from voicelink.player import Player
from voicelink.objects import Track
from voicelink.pool import NodePool, Node
from voicelink.events import TrackEndEvent


def test_on_voicelink_track_end_is_registered_as_cog_listener():
    """Verify that on_voicelink_track_end is properly decorated with @commands.Cog.listener()."""
    mock_bot = MagicMock()
    cog = Listeners(mock_bot)
    listeners = cog.get_listeners()
    listener_names = [name for name, func in listeners]

    assert "on_voicelink_track_end" in listener_names, "on_voicelink_track_end must be registered as a cog listener"
    assert "on_voicelink_track_start" in listener_names, "on_voicelink_track_start must be registered as a cog listener"
    assert "on_voicelink_track_exception" in listener_names, "on_voicelink_track_exception must be registered as a cog listener"


@pytest.mark.asyncio
async def test_on_voicelink_track_end_ignores_recovered_track_without_skipping():
    """Verify that on_voicelink_track_end does not call do_next() when a track was recovered."""
    mock_bot = MagicMock()
    cog = Listeners(mock_bot)

    mock_player = MagicMock(spec=Player)
    mock_player.do_next = AsyncMock()
    mock_player.queue = MagicMock()
    mock_player.queue.is_empty = False

    track = MagicMock(spec=Track)
    track._recovered = True

    await cog.on_voicelink_track_end(mock_player, track, reason="loadFailed")

    mock_player.do_next.assert_not_called()


@pytest.mark.asyncio
async def test_on_voicelink_track_end_advances_queue_when_recovered_track_finishes():
    """Verify that when a recovered track finishes playing normally, do_next() IS called so queue progresses."""
    mock_bot = MagicMock()
    cog = Listeners(mock_bot)

    mock_player = MagicMock(spec=Player)
    mock_player.do_next = AsyncMock()
    mock_player.queue = MagicMock()
    mock_player.queue.is_empty = False
    mock_player.queue.history = MagicMock()
    mock_player.queue.history.put = MagicMock()
    mock_player.queue.repeat = "off"

    track = MagicMock(spec=Track)
    track._recovered = True

    await cog.on_voicelink_track_end(mock_player, track, reason="finished")

    mock_player.do_next.assert_called_once()


@pytest.mark.asyncio
async def test_do_next_circuit_breaker_stops_rapid_skip_loop():
    """Verify that do_next circuit breaker stops consecutive failures from purging the whole queue."""
    mock_node = MagicMock(spec=Node)
    mock_node._identifier = "MOCK_NODE"
    mock_node.is_connected = True
    mock_node._available = True
    mock_node.players = {}
    mock_node._players = {}
    NodePool._nodes["MOCK_NODE"] = mock_node

    mock_bot = MagicMock()
    mock_bot.loop = MagicMock()
    mock_guild = MagicMock()
    mock_guild.id = 12345
    mock_guild.me = MagicMock()
    mock_guild.me.voice = MagicMock()
    mock_guild.me.voice.channel = MagicMock()
    mock_channel = MagicMock()
    mock_channel.guild = mock_guild

    player = Player(client=mock_bot, channel=mock_channel)
    player.context = MagicMock()
    player.context.send = AsyncMock()

    # Create 10 tracks in queue
    tracks = [MagicMock(spec=Track) for _ in range(10)]
    for i, t in enumerate(tracks):
        t.title = f"Track {i}"
        t.position = 0
        t.requester = MagicMock()
        t.requester.bot = True

    # Fill queue
    for t in tracks:
        player.queue.put(t)

    assert player.queue.count == 10

    # Simulate play() always failing (e.g. YouTube blocked on all nodes)
    player.play = AsyncMock(side_effect=Exception("Stream block: Sign in to confirm you're not a bot"))

    # Calling do_next should trip circuit breaker after 3 failures and STOP, leaving remaining tracks in queue
    await player.do_next()

    # The circuit breaker should have halted execution, leaving 7 tracks in the queue instead of dumping all 10
    assert player.queue.count == 7
