import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest

from voicelink.pool import Node


class FakeWebSocket:
    def __init__(self):
        self.closed = False

    async def close(self):
        self.closed = True


class FakeSession:
    def __init__(self):
        self.calls = 0
        self.sockets = []

    async def ws_connect(self, uri, headers=None, heartbeat=None):
        self.calls += 1
        await asyncio.sleep(0.02)
        socket = FakeWebSocket()
        self.sockets.append(socket)
        return socket


@pytest.mark.asyncio
async def test_concurrent_connect_calls_create_one_socket_and_listener():
    loop = asyncio.get_running_loop()
    session = FakeSession()
    listener_sockets = []

    async def fake_listener(websocket):
        listener_sockets.append(websocket)
        await asyncio.Event().wait()

    node = Node.__new__(Node)
    node._connect_lock = asyncio.Lock()
    node._available = False
    node._websocket = None
    node._task = None
    node._session = session
    node._websocket_uri = "ws://lavalink.test/v4/websocket"
    node._headers = {}
    node._heartbeat = 30
    node._identifier = "TEST"
    node._logger = Mock()
    node._bot = SimpleNamespace(loop=loop)
    node._players = {}
    node._info = None
    node.send = AsyncMock(return_value={"version": {"semver": "test"}})
    node._listen = fake_listener

    with patch("voicelink.pool.NodeInfo", side_effect=lambda payload: payload):
        results = await asyncio.gather(node.connect(), node.connect(), node.connect())
        await asyncio.sleep(0)

    assert results == [node, node, node]
    assert session.calls == 1
    assert len(listener_sockets) == 1
    assert listener_sockets[0] is node._websocket

    node._task.cancel()
    await asyncio.gather(node._task, return_exceptions=True)
