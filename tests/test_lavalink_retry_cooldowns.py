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
