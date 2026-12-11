import pytest

from voicelink.pool import (
    RATE_LIMIT_RETRY_SECONDS,
    _node_retry_cooldown_seconds,
    _websocket_retry_cooldown_seconds,
)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        ("Node handshake failed: HTTP 404", 300.0),
        ("HTTP 429 Too Many Requests", RATE_LIMIT_RETRY_SECONDS),
        ("HTTP 500 - Proxy error: upstream connection refused", 60.0),
        ("HTTP 502 Bad Gateway", 60.0),
        ("HTTP 503 Service Unavailable", 60.0),
        ("HTTP 504 Gateway Timeout", 60.0),
        ("connect: connection refused", 30.0),
        ("invalid password (HTTP 401)", 0.0),
        ("unexpected parser error", 0.0),
    ],
)
def test_node_retry_cooldown_classifies_upstream_failures(error, expected):
    assert _node_retry_cooldown_seconds(error) == expected


@pytest.mark.parametrize(
    ("failures", "expected"),
    [
        (1, 30.0),
        (2, 60.0),
        (3, 120.0),
        (4, 240.0),
        (5, 300.0),
        (12, 300.0),
    ],
)
def test_websocket_retry_cooldown_grows_and_caps(failures, expected):
    assert _websocket_retry_cooldown_seconds(failures) == expected


def test_websocket_retry_cooldown_handles_zero_or_negative_count():
    assert _websocket_retry_cooldown_seconds(0) == 30.0
    assert _websocket_retry_cooldown_seconds(-4) == 30.0


from types import SimpleNamespace
from unittest.mock import AsyncMock

from voicelink.exceptions import NoNodesAvailable
from voicelink.pool import NodePool


class _NodeStub(SimpleNamespace):
    # NodePool stores candidate nodes in sets, like the production Node class.
    __hash__ = object.__hash__


def _mock_node(identifier, *, host="vps.example.net", healthy=True, latency=40.0):
    return _NodeStub(
        _identifier=identifier,
        _host=host,
        _available=True,
        is_connected=True,
        is_healthy=healthy,
        _last_error_time=0.0,
        _retry_after=0.0,
        latency_ms=latency,
        players={},
    )


def test_node_selection_never_falls_back_to_unhealthy_nodes(monkeypatch):
    broken = _mock_node("JIRAYU_V4", healthy=False)
    monkeypatch.setattr(NodePool, "_nodes", {"JIRAYU_V4": broken})

    with pytest.raises(NoNodesAvailable, match="healthy, connected"):
        NodePool.get_node()

    assert NodePool.has_available_node() is False


def test_node_selection_uses_healthy_vps_and_excludes_unhealthy_nodes(monkeypatch):
    private_render = _mock_node(
        "RAI_PRIVATE_LAVALINK",
        host="rai-lavalink.onrender.com",
        latency=2.0,
    )
    unstable_public = _mock_node("SERENETIA_V4", healthy=False, latency=1.0)
    healthy_vps = _mock_node("HEALTHY_VPS", host="music-vps.example.net", latency=80.0)
    monkeypatch.setattr(
        NodePool,
        "_nodes",
        {
            private_render._identifier: private_render,
            unstable_public._identifier: unstable_public,
            healthy_vps._identifier: healthy_vps,
        },
    )

    # Render-hosted nodes remain a fallback because of the existing Discord
    # voice UDP constraint; unhealthy public nodes are never selected.
    assert NodePool.get_node() is healthy_vps


def test_explicit_node_request_does_not_bypass_health_gate(monkeypatch):
    broken = _mock_node("SERENETIA_V4", healthy=False)
    healthy = _mock_node("HEALTHY_VPS")
    monkeypatch.setattr(
        NodePool,
        "_nodes",
        {broken._identifier: broken, healthy._identifier: healthy},
    )

    with pytest.raises(NoNodesAvailable, match="healthy, connected"):
        NodePool.get_node(identifier="SERENETIA_V4")


@pytest.mark.asyncio
async def test_successful_stats_probe_restores_node_health():
    node = _mock_node("RECOVERING_NODE", healthy=False)
    node._last_error_time = 123.0
    node.send = AsyncMock(return_value={"players": 2})

    assert await NodePool.probe_node_health(node) is True
    assert node.is_healthy is True
    assert node.consecutive_probe_failures == 0
    assert node.server_players == 2
    assert node._last_error_time == 0.0
    assert node._retry_after == 0.0


@pytest.mark.asyncio
async def test_failed_stats_probe_keeps_node_out_of_rotation():
    node = _mock_node("BROKEN_NODE", healthy=True)
    node.send = AsyncMock(side_effect=RuntimeError("upstream unavailable"))

    assert await NodePool.probe_node_health(node) is False
    assert node.is_healthy is False
    assert node.consecutive_probe_failures == 1
    assert node.latency_ms == 9999.0
    assert node._last_error_time > 0.0
