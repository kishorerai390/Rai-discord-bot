import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest

from voicelink.exceptions import NodeConnectionFailure
from voicelink.pool import MAX_RECONNECT_BACKOFF_SECONDS, Node, _is_rate_limited_error


def _node() -> Node:
    node = Node.__new__(Node)
    node._identifier = "RATE_LIMITED_NODE"
    node._available = False
    node._connecting = False
    node._retry_after = 0.0
    node._websocket = None
    node._websocket_uri = "ws://localhost/v4/websocket"
    node._headers = {}
    node._heartbeat = 30
    node._logger = MagicMock()
    node._session = MagicMock()
    return node


@pytest.mark.asyncio
async def test_http_429_sets_shared_cooldown_and_blocks_other_reconnect_callers():
    node = _node()
    handshake_error = aiohttp.WSServerHandshakeError(
        None, (), status=429, message="Too Many Requests", headers={}
    )
    node._session.ws_connect = AsyncMock(side_effect=handshake_error)

    with pytest.raises(NodeConnectionFailure, match="429"):
        await node.connect()

    assert node._retry_after > time.monotonic()
    assert not node._available
    calls_after_first_failure = node._session.ws_connect.await_count

    with pytest.raises(NodeConnectionFailure, match="retry in"):
        await node.connect()

    assert node._session.ws_connect.await_count == calls_after_first_failure


@pytest.mark.asyncio
async def test_rest_429_during_setup_cleans_up_socket_and_sets_cooldown():
    class FakeWebSocket:
        def __init__(self):
            self.closed = False
            self.close = AsyncMock(side_effect=self._close)

        async def _close(self):
            self.closed = True

    node = _node()
    websocket = FakeWebSocket()
    node._session.ws_connect = AsyncMock(return_value=websocket)
    node.send = AsyncMock(
        side_effect=RuntimeError("Getting errors from Lavalink REST api: HTTP 429 - Too Many Requests")
    )

    with pytest.raises(RuntimeError, match="HTTP 429"):
        await node.connect()

    assert websocket.closed
    assert not node._available
    assert node._retry_after > time.monotonic()
    assert not hasattr(node, "_task") or node._task is None


@pytest.mark.asyncio
async def test_reconnect_sleep_is_capped_and_honors_shared_retry_after(monkeypatch):
    node = _node()

    async def rate_limited_connect():
        node._retry_after = time.monotonic() + 120.0
        raise NodeConnectionFailure("HTTP 429 Too Many Requests")

    node.connect = rate_limited_connect
    sleeps = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2:
            raise asyncio.CancelledError

    monkeypatch.setattr("voicelink.pool.asyncio.sleep", fake_sleep)
    monkeypatch.setattr(
        "voicelink.pool.ExponentialBackoff.delay", lambda _self: 10_000.0
    )

    with pytest.raises(asyncio.CancelledError):
        await node._reconnect_loop()

    assert sleeps[0] <= MAX_RECONNECT_BACKOFF_SECONDS
    assert 119.0 <= sleeps[1] <= 120.0


@pytest.mark.asyncio
async def test_websocket_error_marks_node_down_and_schedules_one_reconnect():
    node = _node()
    node._available = True
    node._websocket = SimpleNamespace(
        receive=AsyncMock(return_value=SimpleNamespace(type=aiohttp.WSMsgType.ERROR))
    )
    schedule = MagicMock()
    node._schedule_reconnect = schedule

    await node._listen()

    assert not node._available
    schedule.assert_called_once_with()


def test_schedule_reconnect_keeps_single_scheduler_per_node():
    node = _node()
    node._bot = MagicMock()
    created = []

    def create_task(coro):
        coro.close()
        task = MagicMock()
        created.append(task)
        return task

    node._bot.loop.create_task.side_effect = create_task

    node._schedule_reconnect()
    node._schedule_reconnect()

    node._bot.loop.create_task.assert_called_once()
    assert len(created) == 1


@pytest.mark.asyncio
async def test_connect_does_not_race_active_reconnect_scheduler():
    node = _node()
    node._reconnecting = True
    node._reconnect_task = None
    node._session.ws_connect = AsyncMock()

    assert await node.connect() is node
    node._session.ws_connect.assert_not_awaited()


@pytest.mark.parametrize(
    "message",
    [
        "Node 'x' is temporarily rate-limited (HTTP 429 Too Many Requests).",
        "HTTP 429 - Too Many Requests",
        "Too Many Requests",
        "rate limited",
        "rate-limited",
    ],
)
def test_rate_limited_error_detection(message):
    assert _is_rate_limited_error(RuntimeError(message))
