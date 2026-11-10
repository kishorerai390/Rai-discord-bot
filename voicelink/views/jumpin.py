"""MIT License

Copyright (c) 2023 - present MusicMaid Development

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

import logging
from typing import Optional
import discord
from discord import ui
import voicelink

logger = logging.getLogger("musicmaid.jumpin")


class JumpInSearchModal(ui.Modal, title="🔍 Search for song"):
    query_input = ui.TextInput(
        label="Song title, artist, or URL",
        placeholder="e.g. Bohemian Rhapsody, Never Gonna Give You Up, or YouTube / Spotify link",
        required=True,
        max_length=250,
        style=discord.TextStyle.short
    )

    def __init__(self, bot, member: discord.Member):
        super().__init__()
        self.bot = bot
        self.member = member

    async def on_submit(self, interaction: discord.Interaction):
        if not interaction.response.is_done():
            try:
                await interaction.response.defer(ephemeral=True)
            except Exception:
                pass

        user_voice = getattr(getattr(interaction.user, "voice", None), "channel", None)
        if not user_voice:
            return await interaction.followup.send("⚠️ Please join a voice channel first to play music!", ephemeral=True)

        guild = interaction.guild
        player: voicelink.Player = guild.voice_client
        if not player:
            try:
                player = await voicelink.connect_channel(interaction, channel=user_voice)
            except Exception as e:
                return await interaction.followup.send(f"❌ Failed to connect to {user_voice.mention}: {e}", ephemeral=True)
        else:
            player.context = interaction

        query = self.query_input.value.strip()
        try:
            tracks = await player.get_tracks(query, requester=interaction.user)
            if not tracks:
                return await interaction.followup.send(f"❌ No tracks found for: `{query}`", ephemeral=True)

            if isinstance(tracks, voicelink.Playlist):
                await player.add_track(tracks.tracks)
                msg = f"🎶 Loaded playlist **{tracks.name}** ({len(tracks.tracks)} tracks)!"
            else:
                track = tracks[0]
                pos = await player.add_track(track)
                msg = f"🎶 Queued **{track.title}** by {track.author} (Position #{pos})!"

            if not player.is_playing and getattr(player, "current", None) is None:
                await player.do_next()

            await interaction.followup.send(msg, ephemeral=True)
        except Exception as e:
            logger.exception("JumpIn search error")
            await interaction.followup.send(f"❌ Failed to play: {e}", ephemeral=True)


class JumpInView(ui.View):
    def __init__(self, bot, member: discord.Member, timeout: float = 300):
        super().__init__(timeout=timeout)
        self.bot = bot
        self.member = member

    @ui.button(label="Continue where I left off", style=discord.ButtonStyle.success, emoji="▶️", row=0)
    async def continue_btn(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != self.member.id and not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message(f"❌ This Jump In menu is for {self.member.mention}", ephemeral=True)

        if not interaction.response.is_done():
            try:
                await interaction.response.defer(ephemeral=True)
            except Exception:
                pass

        user_voice = getattr(getattr(interaction.user, "voice", None), "channel", None)
        if not user_voice:
            return await interaction.followup.send("⚠️ Please join a voice channel to continue playback!", ephemeral=True)

        guild = interaction.guild
        player: voicelink.Player = guild.voice_client

        # 1. If player is active and paused, resume
        if player and player.is_paused:
            await player.set_pause(False, interaction.user)
            title = player.current.title if player.current else "playback"
            return await interaction.followup.send(f"▶️ Resumed **{title}**!", ephemeral=True)

        # 2. If player is currently streaming
        if player and player.is_playing and player.current:
            return await interaction.followup.send(f"🎶 Already streaming **{player.current.title}** in {player.channel.mention}!", ephemeral=True)

        # 3. Connect if needed
        if not player:
            try:
                player = await voicelink.connect_channel(interaction, channel=user_voice)
            except Exception as e:
                return await interaction.followup.send(f"❌ Could not join {user_voice.mention}: {e}", ephemeral=True)
        else:
            player.context = interaction

        # 4. Check user history or server queue
        last_track = None
        try:
            user_data = await self.bot.db.get_user(interaction.user.id)
            history = user_data.get("history", []) if user_data else []
            if history:
                last_track = history[0]
        except Exception:
            pass

        if not last_track and hasattr(player, "queue") and hasattr(player.queue, "history") and player.queue.history:
            last_track = player.queue.history[-1]

        if last_track:
            track_identifier = (
                last_track.get("identifier")
                if isinstance(last_track, dict)
                else getattr(last_track, "identifier", None)
            ) or (
                last_track.get("uri")
                if isinstance(last_track, dict)
                else getattr(last_track, "uri", None)
            ) or (
                last_track.get("title")
                if isinstance(last_track, dict)
                else getattr(last_track, "title", None)
            )
            if track_identifier:
                try:
                    tracks = await player.get_tracks(track_identifier, requester=interaction.user)
                    if tracks:
                        track = tracks[0] if isinstance(tracks, list) else tracks.tracks[0]
                        await player.add_track(track)
                        if not player.is_playing:
                            await player.do_next()
                        return await interaction.followup.send(f"▶️ Resumed where you left off: **{track.title}**!", ephemeral=True)
                except Exception as e:
                    logger.warning(f"Failed to reload history track: {e}")

        # 5. Check queue
        if hasattr(player, "queue") and not player.queue.is_empty:
            await player.do_next()
            return await interaction.followup.send("▶️ Resumed server queue!", ephemeral=True)

        await interaction.followup.send("ℹ️ No previous track found in your history. Click **🔍 Search for song** to select any song!", ephemeral=True)

    @ui.button(label="Search for song", style=discord.ButtonStyle.primary, emoji="🔍", row=1)
    async def search_btn(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != self.member.id and not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message(f"❌ This Jump In menu is for {self.member.mention}", ephemeral=True)
        await interaction.response.send_modal(JumpInSearchModal(bot=self.bot, member=self.member))

    @ui.button(label="Notifications off", style=discord.ButtonStyle.secondary, emoji="🔕", row=1)
    async def notifications_off_btn(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != self.member.id and not interaction.user.guild_permissions.manage_guild:
            return await interaction.response.send_message(f"❌ This Jump In menu is for {self.member.mention}", ephemeral=True)

        try:
            await self.bot.db.update_user(interaction.user.id, {"$set": {"jumpin_notify": False}}, upsert=True)
        except Exception:
            pass

        for child in self.children:
            child.disabled = True
        try:
            await interaction.response.edit_message(
                content=f"🔕 Jump-in notifications turned off for {self.member.mention}. (You can still type `/jumpin` anytime!)",
                embed=None,
                view=None
            )
        except Exception:
            await interaction.response.send_message("🔕 Jump-in notifications turned off.", ephemeral=True)
        self.stop()

