"""
Comprehensive test suite for KROVEX Automatic Server Role Setup System:
- New guild setup & lowest-to-highest creation
- Existing role detection & duplicate prevention
- Permission configuration (no default Administrator)
- Role hierarchy & bot hierarchy restrictions
- Bot missing Manage Roles permission
- Existing custom roles & confirmation-gated updates
- Partial setup failure & rollback (never deleting pre-existing roles)
- Repeated setup execution (idempotency)
- Unauthorized command execution
- Multiple guild database isolation
- AUTO_ROLE_SETUP feature flag & owner opt-in on_guild_join
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
import discord
import pytest
import pytest_asyncio

from database.database import Database
from services.role_setup_service import (
    KROVEX_ROLE_SPECS,
    RoleSetupService,
    build_permissions_for_profile,
    is_auto_role_setup_enabled,
)
from cogs.role_setup import RoleSetupCog, _is_authorized_for_role_setup


class FakeRole:
    def __init__(
        self,
        role_id: int,
        name: str,
        *,
        colour: discord.Color = discord.Color.default(),
        permissions: discord.Permissions = discord.Permissions.none(),
        hoist: bool = False,
        mentionable: bool = False,
        position: int = 1,
    ):
        self.id = role_id
        self.name = name
        self.color = colour
        self.colour = colour
        self.permissions = permissions
        self.hoist = hoist
        self.mentionable = mentionable
        self.position = position
        self.deleted = False
        self.edit_calls = []

    async def edit(self, **kwargs):
        self.edit_calls.append(kwargs)
        if "colour" in kwargs:
            self.color = kwargs["colour"]
            self.colour = kwargs["colour"]
        if "permissions" in kwargs:
            self.permissions = kwargs["permissions"]
        if "hoist" in kwargs:
            self.hoist = kwargs["hoist"]
        if "mentionable" in kwargs:
            self.mentionable = kwargs["mentionable"]

    async def delete(self, reason=None):
        self.deleted = True


class FakeGuild:
    def __init__(
        self,
        guild_id: int = 1001,
        name: str = "KROVEX Test Guild",
        *,
        owner_id: int = 500,
        bot_manage_roles: bool = True,
        bot_top_position: int = 50,
        existing_roles: list[FakeRole] | None = None,
    ):
        self.id = guild_id
        self.name = name
        self.owner_id = owner_id
        self.owner = MagicMock(id=owner_id, send=AsyncMock())
        self.system_channel = MagicMock(send=AsyncMock())
        self._next_role_id = 9000

        everyone = FakeRole(guild_id, "@everyone", position=0)
        bot_role = FakeRole(8999, "KROVEX", position=bot_top_position)
        self.roles: list[FakeRole] = [everyone, bot_role] + list(existing_roles or [])

        bot_perms = discord.Permissions(manage_roles=bot_manage_roles)
        self.me = SimpleNamespace(
            id=999999,
            guild_permissions=bot_perms,
            top_role=bot_role,
        )
        self.created_names_in_order: list[str] = []
        self.fail_on_role_name: str | None = None
        self.position_updates: list[dict] = []

    def get_channel(self, channel_id: int):
        return None

    async def create_role(self, *, name, colour, permissions, hoist, mentionable, reason=None):
        if self.fail_on_role_name == name:
            raise discord.HTTPException(MagicMock(status=500, reason="Injected failure"), "boom")
        self._next_role_id += 1
        role = FakeRole(
            self._next_role_id,
            name,
            colour=colour,
            permissions=permissions,
            hoist=hoist,
            mentionable=mentionable,
            position=1,
        )
        self.roles.append(role)
        self.created_names_in_order.append(name)
        return role

    async def edit_role_positions(self, *, positions):
        self.position_updates.append(positions)
        for role, pos in positions.items():
            role.position = pos


@pytest_asyncio.fixture
async def temp_db(tmp_path):
    db = Database(db_path=tmp_path / "krovex_test.db")
    await db.connect()
    try:
        yield db
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_new_guild_setup_creates_all_roles_lowest_to_highest_and_persists_db(temp_db):
    guild = FakeGuild(guild_id=101)
    res = await RoleSetupService.apply_setup(guild, db=temp_db, sync_hierarchy=True, actor_id=500)

    assert res.success is True
    assert len(res.created) == len(KROVEX_ROLE_SPECS) == 20
    # Created from lowest to highest
    assert guild.created_names_in_order == [spec.name for spec in reversed(KROVEX_ROLE_SPECS)]

    records = await temp_db.get_auto_role_records(101)
    assert len(records) == 20
    assert all(r["creation_status"] == "created" for r in records)
    assert all(r["guild_id"] == 101 for r in records)


@pytest.mark.asyncio
async def test_existing_role_detection_and_duplicate_prevention(temp_db):
    existing_mod = FakeRole(
        2001,
        "⚔️ Moderator",
        colour=discord.Color(0x2980B9),
        permissions=build_permissions_for_profile("moderator"),
        hoist=True,
        mentionable=False,
        position=10,
    )
    guild = FakeGuild(guild_id=102, existing_roles=[existing_mod])

    preview = RoleSetupService.generate_preview(guild)
    by_name = {p.spec.name: p for p in preview}
    assert by_name["⚔️ Moderator"].action == "preserve"
    assert by_name["👑 Owner"].action == "create"

    res = await RoleSetupService.apply_setup(guild, db=temp_db)
    assert res.success is True
    assert "⚔️ Moderator" in res.preserved
    assert "⚔️ Moderator" not in res.created
    assert sum(1 for r in guild.roles if r.name == "⚔️ Moderator") == 1


def test_permission_configuration_never_grants_administrator():
    for spec in KROVEX_ROLE_SPECS:
        perms = build_permissions_for_profile(spec.permission_profile)
        assert perms.administrator is False, f"{spec.name} must never grant Administrator"

    # Special, Community, Utility have no admin/mod permissions
    for spec in KROVEX_ROLE_SPECS:
        if spec.category in ("Special Members", "Community", "Utility"):
            assert build_permissions_for_profile(spec.permission_profile).value == 0
            assert spec.hoist is False
            assert spec.mentionable is False
        else:
            assert spec.hoist is True

    # Spot-check Co-Owner / Head Admin / Moderator / Junior Moderator / Helper
    co = build_permissions_for_profile("co_owner")
    assert co.manage_channels and co.manage_messages and co.ban_members and co.moderate_members and co.view_audit_log
    jmod = build_permissions_for_profile("junior_moderator")
    assert jmod.manage_messages and jmod.moderate_members and not jmod.ban_members and not jmod.kick_members
    helper = build_permissions_for_profile("helper")
    assert helper.view_channel and helper.send_messages and helper.read_message_history and not helper.manage_messages


@pytest.mark.asyncio
async def test_role_hierarchy_orders_strictly_below_bot_top_role(temp_db):
    guild = FakeGuild(guild_id=103, bot_top_position=40)
    res = await RoleSetupService.apply_setup(guild, db=temp_db, sync_hierarchy=True)
    assert res.success is True
    assert len(guild.position_updates) == 1

    role_by_name = {r.name: r for r in guild.roles}
    for i in range(len(KROVEX_ROLE_SPECS) - 1):
        higher = role_by_name[KROVEX_ROLE_SPECS[i].name]
        lower = role_by_name[KROVEX_ROLE_SPECS[i + 1].name]
        assert higher.position > lower.position
        assert higher.position < guild.me.top_role.position
        assert lower.position >= 1


@pytest.mark.asyncio
async def test_bot_missing_manage_roles_reports_error_and_creates_nothing(temp_db):
    guild = FakeGuild(guild_id=104, bot_manage_roles=False)
    res = await RoleSetupService.apply_setup(guild, db=temp_db)
    assert res.success is False
    assert "Manage Roles" in (res.error or "")
    assert res.created == []
    assert guild.created_names_in_order == []


@pytest.mark.asyncio
async def test_bot_hierarchy_restrictions_prevent_moving_higher_roles(temp_db):
    high_existing = FakeRole(
        3001,
        "👑 Owner",
        colour=discord.Color(0x111111),  # differs from #E74C3C
        permissions=discord.Permissions.none(),
        hoist=False,
        position=60,  # Above bot_top_position=40
    )
    guild = FakeGuild(guild_id=105, bot_top_position=40, existing_roles=[high_existing])
    preview = RoleSetupService.generate_preview(guild)
    owner_preview = next(p for p in preview if p.spec.name == "👑 Owner")
    assert owner_preview.action == "blocked_hierarchy"

    res = await RoleSetupService.apply_setup(guild, db=temp_db, sync_hierarchy=True, confirm_overwrite=True)
    assert "👑 Owner" in res.preserved
    assert any("👑 Owner" in w for w in res.hierarchy_warnings)
    assert high_existing.edit_calls == []
    assert high_existing.position == 60


@pytest.mark.asyncio
async def test_existing_custom_roles_preserved_without_confirmation_and_updated_with_confirmation(temp_db):
    custom_unrelated = FakeRole(4001, "Custom Server Role", colour=discord.Color(0x123456), position=5)
    differing_vip = FakeRole(4002, "🌟 VIP", colour=discord.Color(0x000001), hoist=True, position=6)
    guild = FakeGuild(guild_id=106, bot_top_position=50, existing_roles=[custom_unrelated, differing_vip])

    # Without confirmation: preserve differing_vip and never touch custom_unrelated
    res1 = await RoleSetupService.apply_setup(guild, db=temp_db, confirm_overwrite=False)
    assert "🌟 VIP" in res1.needs_confirmation
    assert differing_vip.edit_calls == []
    assert custom_unrelated.edit_calls == []
    assert not custom_unrelated.deleted

    # With explicit confirmation: update differing_vip, still leave custom_unrelated untouched
    res2 = await RoleSetupService.apply_setup(guild, db=temp_db, confirm_overwrite=True)
    assert "🌟 VIP" in res2.updated
    assert len(differing_vip.edit_calls) == 1
    assert differing_vip.color.value == 0xF39C12
    assert differing_vip.hoist is False
    assert custom_unrelated.edit_calls == []


@pytest.mark.asyncio
async def test_partial_failure_triggers_rollback_of_only_newly_created_roles(temp_db):
    preexisting_member = FakeRole(
        5001,
        "✨ Member",
        colour=discord.Color(0xD8B4FE),
        permissions=build_permissions_for_profile("community"),
        hoist=False,
        position=3,
    )
    guild = FakeGuild(guild_id=107, existing_roles=[preexisting_member])
    # Fail mid-way when creating "🔨 Head Moderator"
    guild.fail_on_role_name = "🔨 Head Moderator"

    res = await RoleSetupService.apply_setup(guild, db=temp_db, rollback_on_failure=True)
    assert res.success is False
    assert res.error is not None
    # Newly created roles before the failure were rolled back, but pre-existing role was NEVER deleted
    assert len(res.rolled_back) > 0
    assert preexisting_member.deleted is False
    assert "✨ Member" not in res.rolled_back

    records = await temp_db.get_auto_role_records(107)
    by_name = {r["role_name"]: r for r in records}
    assert by_name["✨ Member"]["creation_status"] == "existing"
    assert by_name["🔨 Head Moderator"]["creation_status"] == "failed"
    assert any(r["creation_status"] == "rolled_back" for r in records)


@pytest.mark.asyncio
async def test_repeated_setup_execution_is_idempotent(temp_db):
    guild = FakeGuild(guild_id=108)
    res1 = await RoleSetupService.apply_setup(guild, db=temp_db, sync_hierarchy=True)
    assert res1.success is True
    assert len(res1.created) == 20

    res2 = await RoleSetupService.apply_setup(guild, db=temp_db, sync_hierarchy=True)
    assert res2.success is True
    assert res2.created == []
    assert len(res2.preserved) == 20
    assert len(guild.roles) == 22  # @everyone + bot role + 20 KROVEX roles


@pytest.mark.asyncio
async def test_unauthorized_command_execution_and_owner_only_opt_in(temp_db):
    guild = FakeGuild(guild_id=109, owner_id=500)

    # Regular member (not owner, not admin)
    regular_user = SimpleNamespace(id=777, guild_permissions=discord.Permissions(manage_roles=True))
    ok, err = _is_authorized_for_role_setup(SimpleNamespace(guild=guild, user=regular_user))
    assert ok is False
    assert "Owner" in err or "Administrator" in err

    # Admin missing manage_roles
    admin_no_manage = SimpleNamespace(id=778, guild_permissions=discord.Permissions(administrator=True, manage_roles=False))
    ok2, err2 = _is_authorized_for_role_setup(SimpleNamespace(guild=guild, user=admin_no_manage))
    assert ok2 is False
    assert "Manage Roles" in err2

    # Server owner is authorized
    owner_user = SimpleNamespace(id=500, guild_permissions=discord.Permissions.none())
    ok3, _ = _is_authorized_for_role_setup(SimpleNamespace(guild=guild, user=owner_user))
    assert ok3 is True

    # Non-owner cannot run opt_in
    bot = MagicMock()
    bot.app_db = temp_db
    cog = RoleSetupCog(bot)
    non_owner_interaction = SimpleNamespace(
        guild=guild,
        user=regular_user,
        response=SimpleNamespace(send_message=AsyncMock()),
    )
    await cog.setup_roles_opt_in.callback(cog, non_owner_interaction, True, None)
    non_owner_interaction.response.send_message.assert_awaited_once()
    assert "Server Owner" in non_owner_interaction.response.send_message.call_args.args[0]


@pytest.mark.asyncio
async def test_multiple_guild_isolation(temp_db):
    guild_a = FakeGuild(guild_id=201, name="Guild A")
    guild_b = FakeGuild(guild_id=202, name="Guild B")

    await RoleSetupService.apply_setup(guild_a, db=temp_db)
    await temp_db.upsert_auto_role_guild_settings(202, auto_setup_opt_in=True)

    records_a = await temp_db.get_auto_role_records(201)
    records_b = await temp_db.get_auto_role_records(202)
    settings_a = await temp_db.get_auto_role_guild_settings(201)
    settings_b = await temp_db.get_auto_role_guild_settings(202)

    assert len(records_a) == 20
    assert len(records_b) == 0
    assert settings_a["auto_setup_opt_in"] is False
    assert settings_b["auto_setup_opt_in"] is True


@pytest.mark.asyncio
async def test_guild_join_respects_feature_flag_and_owner_opt_in(temp_db, monkeypatch):
    # Default AUTO_ROLE_SETUP=false -> does not create roles even if opted in
    monkeypatch.delenv("AUTO_ROLE_SETUP", raising=False)
    assert is_auto_role_setup_enabled() is False

    guild = FakeGuild(guild_id=301)
    await temp_db.upsert_auto_role_guild_settings(301, auto_setup_opt_in=True)
    summary_disabled = await RoleSetupService.handle_guild_join(guild, db=temp_db)
    assert summary_disabled["executed"] is False
    assert guild.created_names_in_order == []
    guild.owner.send.assert_awaited_once()

    # Enable flag, but guild without opt-in -> still does not create roles
    monkeypatch.setenv("AUTO_ROLE_SETUP", "true")
    assert is_auto_role_setup_enabled() is True
    guild_no_opt = FakeGuild(guild_id=302)
    summary_no_opt = await RoleSetupService.handle_guild_join(guild_no_opt, db=temp_db)
    assert summary_no_opt["executed"] is False
    assert guild_no_opt.created_names_in_order == []

    # Both flag enabled AND owner opt-in -> creates missing roles and sends summary
    summary_enabled = await RoleSetupService.handle_guild_join(guild, db=temp_db)
    assert summary_enabled["executed"] is True
    assert summary_enabled["result"].success is True
    assert len(summary_enabled["result"].created) == 20
    assert guild.owner.send.await_count == 2
