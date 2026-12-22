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


class CreateVoiceChannelModal(ui.Modal, title="➕ Create Voice Channel"):
    vc_name_input = ui.TextInput(
        label="Voice channel name",
        placeholder="e.g. 🎵 Chill Lounge",
        required=True,
        max_length=80,
        style=discord.TextStyle.short,
    )

    def __init__(self, view: "JumpInView"):
        super().__init__()
        self.parent_view = view
        default_name = f"🎵 {view.member.display_name}'s Lounge"
        self.vc_name_input.default = default_name[:80]

    async def on_submit(self, interaction: discord.Interaction):
        if not interaction.response.is_done():
            try:
                await interaction.response.defer(ephemeral=True)
            except Exception:
                pass

        guild = interaction.guild
        if not guild:
            return await interaction.followup.send("❌ Voice channels can only be created inside a server.", ephemeral=True)

        me = guild.me
        if me and not me.guild_permissions.manage_channels:
            return await interaction.followup.send(
                "❌ I need the **Manage Channels** permission to create a voice channel. Please pick an existing VC instead.",
                ephemeral=True,
            )

        name = self.vc_name_input.value.strip() or f"🎵 {interaction.user.display_name}'s Lounge"
        try:
            category = getattr(getattr(interaction.channel, "category", None), "id", None)
            target_category = guild.get_channel(category) if category else None
            new_vc = await guild.create_voice_channel(
                name=name[:100],
                category=target_category if isinstance(target_category, discord.CategoryChannel) else None,
                reason=f"JumpIn VC created by {interaction.user} ({interaction.user.id})",
            )
            self.parent_view.selected_vc = new_vc

            # Connect player to the newly created VC if not already connected
            player: voicelink.Player = guild.voice_client
            if not player:
                try:
                    await voicelink.connect_channel(interaction, channel=new_vc)
                except Exception as conn_err:
                    return await interaction.followup.send(
                        f"✅ Created {new_vc.mention}, but could not connect automatically: {conn_err}",
                        ephemeral=True,
                    )

            # Move the member in if they are already connected to another VC and bot has permission
            member_voice = getattr(getattr(interaction.user, "voice", None), "channel", None)
            if member_voice and me and me.guild_permissions.move_members:
                try:
                    await interaction.user.move_to(new_vc)
                except Exception:
                    pass

            await interaction.followup.send(
                f"✅ Created and selected {new_vc.mention}! Join {new_vc.mention} and click **Continue where I left off** or **Search for song**.",
                ephemeral=True,
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "❌ I don't have permission to create voice channels here. Please pick an existing VC from the dropdown.",
                ephemeral=True,
            )
        except Exception as e:
            logger.exception("JumpIn create VC error")
            await interaction.followup.send(f"❌ Failed to create voice channel: {e}", ephemeral=True)


class JumpInSearchModal(ui.Modal, title="🔍 Search for song"):
    query_input = ui.TextInput(
        label="Song title, artist, or URL",
        placeholder="e.g. Bohemian Rhapsody, Never Gonna Give You Up, or YouTube / Spotify link",
        required=True,
        max_length=250,
        style=discord.TextStyle.short
    )

    def __init__(self, bot, member: discord.Member, selected_vc: Optional[discord.abc.Connectable] = None):
        super().__init__()
        self.bot = bot
        self.member = member
        self.selected_vc = selected_vc

    async def on_submit(self, interaction: discord.Interaction):
        if not interaction.response.is_done():
            try:
                await interaction.response.defer(ephemeral=True)
            except Exception:
                pass

        user_voice = getattr(getattr(interaction.user, "voice", None), "channel", None) or self.selected_vc
        if not user_voice:
            return await interaction.followup.send(
                "⚠️ Please **Create VC** or **Pick a Voice Channel** first before playing music!",
                ephemeral=True,
            )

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
        self.selected_vc: Optional[discord.abc.Connectable] = getattr(
            getattr(member, "voice", None), "channel", None
        )

    def _is_authorized(self, interaction: discord.Interaction) -> bool:
        return (
            interaction.user.id == self.member.id
            or interaction.user.guild_permissions.manage_guild
        )

    def _resolve_target_vc(self, interaction: discord.Interaction) -> Optional[discord.abc.Connectable]:
        return (
            getattr(getattr(interaction.user, "voice", None), "channel", None)
            or self.selected_vc
        )

    @ui.button(label="Continue where I left off", style=discord.ButtonStyle.success, emoji="▶️", row=0)
    async def continue_btn(self, interaction: discord.Interaction, button: ui.Button):
        if not self._is_authorized(interaction):
            return await interaction.response.send_message(f"❌ This Jump In menu is for {self.member.mention}", ephemeral=True)

        if not interaction.response.is_done():
            try:
                await interaction.response.defer(ephemeral=True)
            except Exception:
                pass

        user_voice = self._resolve_target_vc(interaction)
        if not user_voice:
            return await interaction.followup.send(
                "⚠️ First **Create VC** or **Pick a Voice Channel** from the dropdown below before continuing!",
                ephemeral=True,
            )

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

    @ui.button(label="Search for song", style=discord.ButtonStyle.primary, emoji="🔍", row=0)
    async def search_btn(self, interaction: discord.Interaction, button: ui.Button):
        if not self._is_authorized(interaction):
            return await interaction.response.send_message(f"❌ This Jump In menu is for {self.member.mention}", ephemeral=True)
        target_vc = self._resolve_target_vc(interaction)
        if not target_vc:
            return await interaction.response.send_message(
                "⚠️ First **Create VC** or **Pick a Voice Channel** from the dropdown below!",
                ephemeral=True,
            )
        await interaction.response.send_modal(JumpInSearchModal(bot=self.bot, member=self.member, selected_vc=target_vc))

    @ui.button(label="Resume Last", style=discord.ButtonStyle.success, emoji="⏎", row=1)
    async def resume_last_btn(self, interaction: discord.Interaction, button: ui.Button):
        if not self._is_authorized(interaction):
            return await interaction.response.send_message(f"❌ This Jump In menu is for {self.member.mention}", ephemeral=True)

        guild = interaction.guild
        player: voicelink.Player = getattr(guild, "voice_client", None) if guild else None

        # 1. Try last-session.json / playback history recall
        last_track = None
        try:
            from cogs.listeners import Listeners
            lcog = self.bot.get_cog("Listeners")
            if lcog:
                last_track = lcog.recall_last_session(player)
        except Exception:
            pass

        if not last_track and hasattr(player, "queue") and hasattr(player.queue, "history") and player.queue.history:
            last_track = player.queue.history[-1]

        if not last_track:
            return await interaction.followup.send(
                "ℹ️ No previous track found in session history. Click **Search for song** to pick a track!",
                ephemeral=True,
            )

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

        if not track_identifier:
            return await interaction.followup.send("ℹ️ Could not identify the last track.", ephemeral=True)

        try:
            tracks = await player.get_tracks(track_identifier, requester=interaction.user)
            if not tracks:
                return await interaction.followup.send("❌ Could not reload the last track.", ephemeral=True)
            track = tracks[0] if isinstance(tracks, list) else tracks.tracks[0]
            await player.add_track(track)
            if not player.is_playing:
                await player.do_next()
            return await interaction.followup.send(
                f"▶️ Resumed last track: **{track.title}**!",
                ephemeral=True,
            )
        except Exception as e:
            logger.warning(f"Failed to resume last track: {e}")
            return await interaction.followup.send("❌ Failed to resume last track.", ephemeral=True)

    @ui.button(label="Mute Notification", style=discord.ButtonStyle.secondary, emoji="🔕", row=0)
    async def notifications_off_btn(self, interaction: discord.Interaction, button: ui.Button):
        if not self._is_authorized(interaction):
            return await interaction.response.send_message(f"❌ This Jump In menu is for {self.member.mention}", ephemeral=True)

        try:
            await self.bot.db.update_user(interaction.user.id, {"$set": {"jumpin_notify": False}}, upsert=True)
        except Exception:
            pass

        for child in self.children:
            child.disabled = True
        try:
            await interaction.response.edit_message(
                content=f"🔕 Jump-in notifications muted for {self.member.mention}. (You can still run `/jumpin` anytime!)",
                embed=None,
                view=None
            )
        except Exception:
            await interaction.response.send_message("🔕 Jump-in notifications muted.", ephemeral=True)
        self.stop()

    @ui.button(label="Create VC", style=discord.ButtonStyle.secondary, emoji="➕", row=1)
    async def create_vc_btn(self, interaction: discord.Interaction, button: ui.Button):
        if not self._is_authorized(interaction):
            return await interaction.response.send_message(f"❌ This Jump In menu is for {self.member.mention}", ephemeral=True)
        await interaction.response.send_modal(CreateVoiceChannelModal(self))

    @ui.select(
        cls=ui.ChannelSelect,
        channel_types=[discord.ChannelType.voice, discord.ChannelType.stage_voice],
        placeholder="🎧 Pick an existing Voice Channel...",
        min_values=1,
        max_values=1,
        row=2,
    )
    async def pick_vc_select(self, interaction: discord.Interaction, select: ui.ChannelSelect):
        if not self._is_authorized(interaction):
            return await interaction.response.send_message(f"❌ This Jump In menu is for {self.member.mention}", ephemeral=True)

        if not interaction.response.is_done():
            try:
                await interaction.response.defer(ephemeral=True)
            except Exception:
                pass

        chosen = select.values[0]
        resolved = interaction.guild.get_channel(chosen.id) if interaction.guild else None
        target_vc = resolved or chosen
        self.selected_vc = target_vc

        guild = interaction.guild
        player: Optional[voicelink.Player] = getattr(guild, "voice_client", None) if guild else None
        if guild and not player:
            try:
                await voicelink.connect_channel(interaction, channel=target_vc)
            except Exception as e:
                return await interaction.followup.send(
                    f"✅ Selected {target_vc.mention}, but could not connect automatically: {e}",
                    ephemeral=True,
                )

        await interaction.followup.send(
            f"🎧 Selected {target_vc.mention}! Click **Continue where I left off** or **Search for song** to start playing.",
            ephemeral=True,
        )
