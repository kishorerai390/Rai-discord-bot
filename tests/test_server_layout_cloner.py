import pytest
from unittest.mock import AsyncMock, MagicMock
from scripts.clone_server_layout import DiscordCloner


@pytest.mark.asyncio
async def test_translate_overwrites():
    cloner = DiscordCloner(token="fake-token", source_id=123, target_id=456)
    cloner.role_map = {"src-role-1": "tgt-role-1"}

    overwrites = [
        {"id": "src-role-1", "type": 0, "allow": "1024", "deny": "0"},
        {"id": "user-123", "type": 1, "allow": "2048", "deny": "0"},
        {"id": "unmapped-role", "type": 0, "allow": "512", "deny": "0"},
    ]

    translated = cloner.translate_overwrites(overwrites)

    assert len(translated) == 2
    assert translated[0]["id"] == "tgt-role-1"
    assert translated[0]["type"] == 0
    assert translated[1]["id"] == "user-123"
    assert translated[1]["type"] == 1


@pytest.mark.asyncio
async def test_cloner_dry_run_role_mapping():
    cloner = DiscordCloner(token="fake-token", source_id=123, target_id=456)
    cloner.request = AsyncMock()

    mock_src_roles = [
        {"id": "1", "name": "@everyone", "permissions": "100", "position": 0},
        {"id": "2", "name": "Admin", "permissions": "8", "color": 0xFF0000, "hoist": True, "mentionable": True, "position": 1, "managed": False},
    ]
    mock_tgt_roles = [
        {"id": "10", "name": "@everyone", "permissions": "100", "position": 0},
    ]

    cloner.fetch_roles = AsyncMock(side_effect=[mock_src_roles, mock_tgt_roles])
    cloner.request.return_value = {"id": "20", "name": "Admin"}

    mock_session = MagicMock()
    await cloner.clone_roles(mock_session)

    assert cloner.role_map["1"] == "10"
    assert cloner.role_map["2"] == "20"
    cloner.request.assert_awaited()
