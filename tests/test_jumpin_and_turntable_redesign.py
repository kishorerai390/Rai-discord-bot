import unittest
from unittest.mock import AsyncMock, MagicMock, patch
import discord
from discord.ext import commands

from voicelink.views.jumpin import JumpInView, JumpInSearchModal
from web.ui import UI_HTML


class TestJumpInAndTurntableRedesign(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.bot = MagicMock(spec=commands.Bot)
        self.bot.db = MagicMock()
        self.bot.db.get_user = AsyncMock(return_value={"_id": 12345, "history": [{"title": "Lofi Sunset", "uri": "https://youtu.be/test"}]})
        self.bot.db.update_user = AsyncMock(return_value=True)

        self.guild = MagicMock(spec=discord.Guild)
        self.guild.id = 9999
        self.member = MagicMock(spec=discord.Member)
        self.member.id = 12345
        self.member.mention = "<@12345>"
        self.member.guild = self.guild
        self.member.guild_permissions = discord.Permissions(send_messages=True)

        self.voice_channel = MagicMock(spec=discord.VoiceChannel)
        self.voice_channel.mention = "<#7777>"
        self.member.voice = MagicMock()
        self.member.voice.channel = self.voice_channel

    async def test_01_jumpin_view_has_three_exact_buttons_and_styles(self):
        """Verify JumpInView matches the screenshot layout with 3 interactive buttons."""
        view = JumpInView(bot=self.bot, member=self.member)
        children = view.children
        self.assertEqual(len(children), 3)

        # Button 1: Continue where I left off (Success / Green, row 0)
        btn_continue = children[0]
        self.assertIn("Continue where I left off", btn_continue.label)
        self.assertEqual(btn_continue.style, discord.ButtonStyle.success)
        self.assertEqual(str(btn_continue.emoji), "▶️")
        self.assertEqual(btn_continue.row, 0)

        # Button 2: Search for song (Primary / Blurple, row 1)
        btn_search = children[1]
        self.assertIn("Search for song", btn_search.label)
        self.assertEqual(btn_search.style, discord.ButtonStyle.primary)
        self.assertEqual(str(btn_search.emoji), "🔍")
        self.assertEqual(btn_search.row, 1)

        # Button 3: Notifications off (Secondary / Grey, row 1)
        btn_notify = children[2]
        self.assertIn("Notifications off", btn_notify.label)
        self.assertEqual(btn_notify.style, discord.ButtonStyle.secondary)
        self.assertEqual(str(btn_notify.emoji), "🔕")
        self.assertEqual(btn_notify.row, 1)

    async def test_02_jumpin_continue_resumes_paused_player(self):
        """Verify Continue button resumes playback if player is paused."""
        view = JumpInView(bot=self.bot, member=self.member)
        interaction = MagicMock(spec=discord.Interaction)
        interaction.user = self.member
        interaction.guild = self.guild
        interaction.response = MagicMock()
        interaction.response.is_done = MagicMock(return_value=False)
        interaction.response.defer = AsyncMock()
        interaction.followup = MagicMock()
        interaction.followup.send = AsyncMock()

        player = MagicMock()
        player.is_paused = True
        player.set_pause = AsyncMock()
        player.current = MagicMock(title="Chilled Cow Lofi")
        self.guild.voice_client = player

        await view.continue_btn.callback(interaction)

        player.set_pause.assert_awaited_once_with(False, self.member)
        interaction.followup.send.assert_awaited_once()
        args = interaction.followup.send.call_args[0][0]
        self.assertIn("Resumed", args)

    async def test_03_jumpin_search_modal_structure(self):
        """Verify JumpInSearchModal contains search input for track query."""
        modal = JumpInSearchModal(bot=self.bot, member=self.member)
        self.assertEqual(modal.title, "🔍 Search for song")
        self.assertEqual(modal.query_input.label, "Song title, artist, or URL")
        self.assertTrue(modal.query_input.required)

    async def test_04_jumpin_notifications_off_saves_preference_and_disables_view(self):
        """Verify Notifications off button saves preference and disables view."""
        view = JumpInView(bot=self.bot, member=self.member)
        interaction = MagicMock(spec=discord.Interaction)
        interaction.user = self.member
        interaction.guild = self.guild
        interaction.response = MagicMock()
        interaction.response.edit_message = AsyncMock()

        await view.notifications_off_btn.callback(interaction)

        self.bot.db.update_user.assert_awaited_once_with(self.member.id, {"$set": {"jumpin_notify": False}}, upsert=True)
        interaction.response.edit_message.assert_awaited_once()
        for child in view.children:
            self.assertTrue(child.disabled)

    async def test_05_web_ui_turntable_console_and_main_play_redesign(self):
        """Verify bundled web UI includes the redesigned turntable console unit and glowing main-play button."""
        # 1. Turntable console unit & layout
        self.assertIn("turntable-console-unit", UI_HTML)
        self.assertIn("player-track-display", UI_HTML)
        self.assertIn("dual-vu-container", UI_HTML)

        # 2. Main play button has gradient and box-shadow styling in CSS
        self.assertIn(".player-controls .main-play", UI_HTML)
        self.assertTrue(
            "linear-gradient(135deg,#a855f7,#ec4899)" in UI_HTML or
            "linear-gradient(135deg, #a855f7, #ec4899)" in UI_HTML
        )
        self.assertTrue(
            "168,85,247" in UI_HTML or "168, 85, 247" in UI_HTML or "#a855f7" in UI_HTML
        )

        # 3. Compact voice room listeners in header
        self.assertIn("hide-if-empty", UI_HTML)


if __name__ == "__main__":
    unittest.main()
