from types import SimpleNamespace
from discord.ext import commands
from function import cooldown_check
import voicelink


def test_cooldown_check_bypasses_bot_access_user(monkeypatch):
    fake_cfg = SimpleNamespace(bot_access_user=[12345], cooldowns_settings={"play": [2, 10]})
    monkeypatch.setattr(voicelink, "Config", lambda: fake_cfg)

    ctx = SimpleNamespace(
        author=SimpleNamespace(id=12345),
        command=SimpleNamespace(parent=None, name="play"),
    )
    assert cooldown_check(ctx) is None


def test_cooldown_check_returns_configured_cooldown(monkeypatch):
    fake_cfg = SimpleNamespace(bot_access_user=[], cooldowns_settings={"play": [3, 15]})
    monkeypatch.setattr(voicelink, "Config", lambda: fake_cfg)

    ctx = SimpleNamespace(
        author=SimpleNamespace(id=99999),
        command=SimpleNamespace(parent=None, name="play"),
    )
    cd = cooldown_check(ctx)
    assert isinstance(cd, commands.Cooldown)
    assert cd.rate == 3
    assert cd.per == 15


def test_cooldown_check_handles_subcommand(monkeypatch):
    fake_cfg = SimpleNamespace(bot_access_user=[], cooldowns_settings={"playlist savequeue": [1, 30]})
    monkeypatch.setattr(voicelink, "Config", lambda: fake_cfg)

    ctx = SimpleNamespace(
        author=SimpleNamespace(id=99999),
        command=SimpleNamespace(parent=SimpleNamespace(qualified_name="playlist"), name="savequeue"),
    )
    cd = cooldown_check(ctx)
    assert isinstance(cd, commands.Cooldown)
    assert cd.rate == 1
    assert cd.per == 30
