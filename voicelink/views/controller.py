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

import discord
import re
import voicelink

from discord.ext import commands
from typing import Optional, Dict, Type, Union, Any

from ..config import Config
from ..utils import format_ms, send_localized_message, dispatch_message
from ..language import LangHandler
from ..mongodb import MongoDBHandler
    
def key(interaction: discord.Interaction):
    return interaction.user

class ButtonOnCooldown(commands.CommandError):
    def __init__(self, retry_after: float) -> None:
        self.retry_after = retry_after
        
class ControlButton(discord.ui.Button):
    def __init__(
        self,
        player: "voicelink.Player",
        btn_data: Dict[str, Any],
        default_states: Optional[str] = None,
        **kwargs
    ):
        super().__init__(**kwargs)

        self.player: voicelink.Player = player
        self.btn_data: Dict[str, Any] = btn_data
        self.change_states(default_states)

    def _get_button_config(self, states: Optional[str]) -> Dict[str, Any]:
        """Retrieve button configuration based on states."""
        if states and "states" in self.btn_data:
            return self.btn_data["states"].get(states, {})
        if "states" in self.btn_data:
            # Fallback to the first available state if states was None or missing
            for s in ("off", "pause", "muted", "on"):
                if s in self.btn_data["states"]:
                    return self.btn_data["states"][s]
            return next(iter(self.btn_data["states"].values()), {})
        return self.btn_data

    def _get_button_style(self, style_name: Optional[str]) -> discord.ButtonStyle:
        """Retrieve the corresponding ButtonStyle based on the provided style name."""
        if style_name:
            for name, btn_style in discord.ButtonStyle.__members__.items():
                if name.lower() == style_name.lower():
                    return btn_style
            
        return discord.ButtonStyle.gray
    
    def change_states(self, states: str) -> None:
        """Change the button's emoji and label based on the provided state."""
        states = states.lower() if states else None
        state_config = self._get_button_config(states)
        if state_config:
            emoji_key = state_config.get("emoji_key")
            if emoji_key:
                from utils.emojis import get_partial_emoji
                self.emoji = get_partial_emoji(emoji_key)
            else:
                self.emoji = state_config.get("emoji") or None
            self.style = self._get_button_style(state_config.get("style"))
            raw_label = state_config.get("label")
            label = self.player._ph.replace(raw_label, {}) if raw_label else None
            if label == "Not found!":
                label = None
            self.label = label
            # Discord API strictly requires at least one of label or emoji
            if not self.emoji and not self.label:
                from utils.emojis import get_partial_emoji
                self.emoji = get_partial_emoji("musicnotes")
    
    async def send(self, interaction: discord.Interaction, key: str, *params, view: discord.ui.View = None, ephemeral: bool = False) -> None:
        stay = self.player.settings.get("controller_msg", True)
        return await send_localized_message(
            interaction, key, *params,
            view=view,
            delete_after=None if ephemeral or stay else 10,
            ephemeral=ephemeral
        )

    async def send_embed(self, interaction: discord.Interaction, embed: discord.Embed, *params, view: discord.ui.View = None, ephemeral: bool = False) -> None:
        stay = self.player.settings.get("controller_msg", True)
        return await dispatch_message(
            interaction, embed, *params,
            view=view,
            delete_after=None if ephemeral or stay else 10,
            ephemeral=ephemeral
        )

    async def _refresh_controller_message(self, interaction: discord.Interaction) -> None:
        """Refresh the controller card in place for both Components V2 LayoutView and legacy Embed+View."""
        if isinstance(self.view, discord.ui.LayoutView):
            new_view = InteractiveLayoutController(self.player, getattr(self.player, "current", None))
            if not interaction.response.is_done():
                await interaction.response.edit_message(view=new_view)
            elif interaction.message:
                await interaction.message.edit(view=new_view)
            return
        embed = self.player.build_embed(getattr(self.player, "current", None))
        if not interaction.response.is_done():
            await interaction.response.edit_message(embed=embed, view=self.view)
        elif interaction.message:
            await interaction.message.edit(embed=embed, view=self.view)

class ControlSelect(discord.ui.Select):
    def __init__(
        self,
        player: "voicelink.Player",
        **kwargs
    ):
        super().__init__(**kwargs)

        self.player: voicelink.Player = player

    async def send(self, interaction: discord.Interaction, key: str, *params, view: discord.ui.View = None, ephemeral: bool = False) -> None:
        stay = self.player.settings.get("controller_msg", True)
        return await send_localized_message(
            interaction, key, *params,
            view=view,
            delete_after=None if ephemeral or stay else 10,
            ephemeral=ephemeral
        )

class Back(ControlButton):
    def __init__(self, **kwargs):
        has_history = bool(kwargs["player"].queue.history())
        super().__init__(
            disabled=not has_history,
            **kwargs
        )
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.queue.history():
            return await self.send(interaction, "player.errors.noHistory", ephemeral=True)

        if not self.player.is_privileged(interaction.user):
            if interaction.user in self.player.previous_votes:
                return await self.send(interaction, "voting.voted", ephemeral=True)
            else:
                self.player.previous_votes.add(interaction.user)
                if len(self.player.previous_votes) >= (required := self.player.required()):
                    pass
                else:
                    return await self.send(interaction, "player.controls.back.vote", interaction.user, len(self.player.previous_votes), required)

        if not self.player.is_playing:
            self.player.queue.backto(1)
            await self.player.do_next()
        else:
            self.player.queue.backto(2)
            await self.player.stop()

        await self.send(interaction, "player.controls.back.success", interaction.user)

        if self.player.queue._repeat.mode == voicelink.LoopType.TRACK:
            await self.player.set_repeat(voicelink.LoopType.OFF)
        
class PlayPause(ControlButton):
    def __init__(self, **kwargs):
        self.playing_status = lambda player, reverse=False: "resume" if (player.is_paused and not reverse) or (not player.is_paused and reverse) else "pause"

        super().__init__(
            default_states="resume" if kwargs["player"].is_paused else "pause",
            disabled=kwargs["player"].current is None and kwargs["player"].queue.is_empty,
            **kwargs
        )
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.current:
            if not self.player.queue.is_empty:
                await self.player.do_next()
                return await self.send(interaction, "player.controls.resume.success", interaction.user)
            return await self.send(interaction, "player.errors.noTrackPlaying", ephemeral=True)

        is_paused = not self.player.is_paused
        vote_type = "pause" if is_paused else "resume"
        votes = getattr(self.player, f"{vote_type}_votes")

        if not self.player.is_privileged(interaction.user):
            if interaction.user in votes:
                return await self.send(interaction, "voting.voted", ephemeral=True)
            else:
                votes.add(interaction.user)
                if len(votes) < (required := self.player.required()):
                    return await self.send(interaction, f"{vote_type}Vote", interaction.user, len(votes), required)

        await self.player.set_pause(is_paused, interaction.user)
        self.change_states("resume" if self.player.is_paused else "pause")
        await self._refresh_controller_message(interaction)

class Skip(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_playing or not self.player.current:
            if not self.player.queue.is_empty:
                await self.player.do_next()
                return await self.send(interaction, "player.controls.skip.success", interaction.user)
            return await self.send(interaction, "player.errors.noTrackPlaying", ephemeral=True)

        if not self.player.is_privileged(interaction.user):
            if interaction.user == self.player.current.requester:
                pass 
            elif interaction.user in self.player.skip_votes:
                return await self.send(interaction, "voting.voted", ephemeral=True)
            else:
                self.player.skip_votes.add(interaction.user)
                if len(self.player.skip_votes) >= (required := self.player.required()):
                    pass
                else:
                    return await self.send(interaction, "player.controls.skip.vote", interaction.user, len(self.player.skip_votes), required)

        await self.send(interaction, "player.controls.skip.success", interaction.user)

        if self.player.queue._repeat.mode == voicelink.LoopType.TRACK:
            await self.player.set_repeat(voicelink.LoopType.OFF)
        await self.player.stop()

class Stop(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            if interaction.user in self.player.stop_votes:
                return await self.send(interaction, "voting.voted", ephemeral=True)
            else:
                self.player.stop_votes.add(interaction.user)
                if len(self.player.stop_votes) >= (required := self.player.required(leave=True)):
                    pass
                else:
                    return await self.send(interaction, "player.controls.leave.vote", interaction.user, len(self.player.stop_votes), required)
        
        await self.send(interaction, "player.controls.leave.success", interaction.user)
        await self.player.teardown()

class AddFav(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(disabled=kwargs["player"].current is None, **kwargs)
    
    async def callback(self, interaction: discord.Interaction):
        track = self.player.current
        if not track:
            return await self.send(interaction, "player.errors.noTrackPlaying")
        if track.is_stream:
            return await self.send(interaction, "playlist.errors.streamNotAllowed")
        user = await MongoDBHandler.get_user(interaction.user.id, d_type='playlist')
        _, max_t, _ = Config().get_playlist_config()
        if len(user['200']['tracks']) >= max_t:
            return await self.send(interaction, "playlist.errors.trackLimited", max_t, ephemeral=True)

        if track.track_id in user['200']['tracks']:
            return await self.send(interaction, "playlist.errors.trackRepeated", ephemeral=True)
        respond = await MongoDBHandler.update_user(interaction.user.id, {"$push": {'playlist.200.tracks': track.track_id}})
        if respond:
            await self.send(interaction, "playlist.actions.trackAdded", track.title, interaction.user.mention, user['200']['name'], ephemeral=True)
        else:
            await self.send(interaction, "playlist.errors.track", ephemeral=True)

class Loop(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(
            default_states=kwargs["player"].queue._repeat.peek_next().name,
            **kwargs
        )
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, 'permissions.missingMode', ephemeral=True)

        self.change_states(self.player.queue._repeat.peek_next().name)
        await self.player.set_repeat(requester=interaction.user)
        await self._refresh_controller_message(interaction)
        
class VolumeUp(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction")

        value = min(150, self.player.volume + 10)
        await self.player.set_volume(value, interaction.user)
        await self._refresh_controller_message(interaction)

class VolumeDown(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction")

        value = max(0, self.player.volume - 10)
        await self.player.set_volume(value, interaction.user)
        await self._refresh_controller_message(interaction)

class VolumeMute(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(
            default_states="muted" if kwargs["player"].volume else "mute",
            **kwargs
        )
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction")

        is_muted = self.player.volume != 0
        value = 0 if is_muted else self.player.settings.get("volume", 100)
        self.change_states("muted" if value else "mute")
        await self.player.set_volume(value, interaction.user)
        await self._refresh_controller_message(interaction)

class AutoPlay(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(
            default_states="on" if kwargs["player"].autoplay else "off",
            **kwargs
        )
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingAutoPlay", ephemeral=True)

        check = not self.player.settings.get("autoplay", False)
        self.player.settings['autoplay'] = check
        self.change_states("on" if check else "off")
        await self._refresh_controller_message(interaction)

        if check and not self.player.is_playing:
            await self.player.get_recommendations()
            await self.player.do_next()
        elif check and self.player.queue.is_empty:
            import asyncio
            asyncio.create_task(self.player.get_recommendations())

class Shuffle(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
    
    async def callback(self, interaction: discord.Interaction):
        if self.player.queue.is_empty:
            return await self.send(interaction, 'queue.errors.empty', ephemeral=True)

        if not self.player.is_privileged(interaction.user):
            if interaction.user in self.player.shuffle_votes:
                return await self.send(interaction, 'voting.voted', ephemeral=True)
            else:
                self.player.shuffle_votes.add(interaction.user)
                if len(self.player.shuffle_votes) >= (required := self.player.required()):
                    pass
                else:
                    return await self.send(interaction, 'player.controls.shuffle.vote', interaction.user, len(self.player.shuffle_votes), required)
        
        await self.player.shuffle("queue", interaction.user)
        await self.send(interaction, 'player.controls.shuffle.success')

class Forward(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(
            disabled=kwargs["player"].current is None,
            **kwargs
        )
        
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, 'permissions.missingPosition', ephemeral=True)

        if not self.player.current:
            return await self.send(interaction, 'player.errors.noTrackPlaying', ephemeral=True)

        position = int(self.player.position + 10000)

        await interaction.response.defer(ephemeral=True)
        await self.player.seek(position)
        await self.send(interaction, 'player.controls.forward', format_ms(position))

class Rewind(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(
            disabled=kwargs["player"].current is None,
            **kwargs
        )
        
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, 'permissions.missingPosition', ephemeral=True)

        if not self.player.current:
            return await self.send(interaction, 'player.errors.noTrackPlaying', ephemeral=True)

        position = 0 if (value := int(self.player.position - 10000)) <= 0 else value

        await interaction.response.defer(ephemeral=True)
        await self.player.seek(position)
        await self.send(interaction, 'player.controls.rewind', format_ms(position))

class Lyrics(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(
            disabled=kwargs["player"].current is None,
            **kwargs
        )
        
    async def callback(self, interaction: discord.Interaction):
        from . import LyricsView
        if not self.player or not self.player.is_playing:
            return await self.send(interaction, "player.errors.noTrackPlaying", ephemeral=True)
        
        await interaction.response.defer()

        title = self.player.current.title
        artist = self.player.current.author
        
        lyrics_platform_cls = voicelink.LYRICS_PLATFORMS.get(Config().lyrics_platform) or voicelink.LYRICS_PLATFORMS.get("lrclib")
        lyrics = None
        if lyrics_platform_cls:
            try:
                lyrics = await lyrics_platform_cls().get_lyrics(title, artist)
            except Exception:
                lyrics = None
        if not lyrics:
            lrclib_cls = voicelink.LYRICS_PLATFORMS.get("lrclib")
            if lrclib_cls:
                try:
                    lyrics = await lrclib_cls().get_lyrics(title, artist)
                except Exception:
                    lyrics = None

        if not lyrics or not lyrics.get("default"):
            return await self.send(interaction, "lyrics.notFound", ephemeral=True)

        # Karaoke live cue highlighting if synchronized lyrics exist
        cues = lyrics.get("cues", [])
        if cues and hasattr(self.player, "position"):
            pos = self.player.position
            cur_idx = -1
            for i, c in enumerate(cues):
                if c["time"] <= pos:
                    cur_idx = i
                else:
                    break
            if cur_idx >= 0:
                start_i = max(0, cur_idx - 3)
                end_i = min(len(cues), cur_idx + 4)
                karaoke_lines = []
                for i in range(start_i, end_i):
                    line_txt = cues[i]["text"]
                    if i == cur_idx:
                        karaoke_lines.append(f"▶ **【 {line_txt} 】** ◀")
                    else:
                        karaoke_lines.append(f"   *{line_txt}*")
                karaoke_embed = discord.Embed(
                    title=f"🎤 Karaoke HUD — {title[:80]}",
                    description="\n".join(karaoke_lines),
                    color=0x8B5CF6
                )
                karaoke_embed.set_footer(text=f"Live sync at {format_ms(pos)} • {artist[:40]}")
                return await interaction.followup.send(embed=karaoke_embed, ephemeral=True)

        view = LyricsView(name=title, source={_: re.findall(r'.*\n(?:.*\n){,22}', v or "") for _, v in lyrics.items() if isinstance(v, str)}, author=interaction.user)
        view.response = await self.send_embed(interaction, await view.build_embed(), view=view, ephemeral=True)

class Tracks(ControlSelect):
    def __init__(self, player: "voicelink.Player", btn_data, **kwargs):
        if player.queue.is_empty:
            raise ValueError("Player queue is empty, cannot create Tracks row instance.")
        
        options = []
        for index, track in enumerate(player.queue.tracks(), start=1):
            if index > min(max(btn_data.get("max_options", 10), 1), 25):
                break
            options.append(discord.SelectOption(label=f"{index}. {track.title[:40]}", description=f"{track.author[:30]} · " + ("Live" if track.is_stream else track.formatted_length), emoji=track.emoji))

        super().__init__(
            placeholder=player._ph.replace(btn_data.get("label"), {}),
            player=player,
            options=options,
            disabled=player.queue.is_empty,
            **kwargs
        )
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction", ephemeral=True)
        
        await interaction.response.defer()

        self.player.queue.skipto(int(self.values[0].split(". ")[0]))
        await self.player.stop()

        if self.player.settings.get("controller_msg", True):
            await self.send(interaction, "player.controls.skip.success", interaction.user)

class Effects(ControlSelect):
    def __init__(self, player: "voicelink.Player", btn_data, row):
        options = [discord.SelectOption(label="None", value="None")]
        for name in voicelink.Filters.get_available_filters():
            options.append(discord.SelectOption(label=name.capitalize(), value=name))

        super().__init__(
            placeholder=player._ph.replace(btn_data.get("label"), {}),
            player=player,
            options=options,
            row=row
        )
    
    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction", ephemeral=True)
        
        await interaction.response.defer()

        avalibable_filters = voicelink.Filters.get_available_filters()
        if self.values[0] == "None":
            await self.player.reset_filter(requester=interaction.user)
            return await self.send(interaction, "effects.cleared")
        
        selected_filter: voicelink.Filter = avalibable_filters.get(self.values[0].lower())()
        if self.player.filters.has_filter(filter_tag=selected_filter.tag):
            await self.player.remove_filter(filter_tag=selected_filter.tag, requester=interaction.user)
            await self.send(interaction, "effects.cleared")
        else:
            await self.player.add_filter(selected_filter, requester=interaction.user)
            await self.send(interaction, "effects.added", selected_filter.tag)

class BassBoostButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction", ephemeral=True)
        await interaction.response.defer()
        from voicelink.filters import Equalizer
        if self.player.filters.has_filter(filter_tag="boost"):
            await self.player.remove_filter(filter_tag="boost", requester=interaction.user)
            await self.send(interaction, "effects.cleared")
        else:
            await self.player.add_filter(Equalizer.boost(), requester=interaction.user)
            await self.send(interaction, "effects.added", "Bass Boost")

class NightcoreButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction", ephemeral=True)
        await interaction.response.defer()
        from voicelink.filters import Timescale
        if self.player.filters.has_filter(filter_tag="nightcore"):
            await self.player.remove_filter(filter_tag="nightcore", requester=interaction.user)
            await self.send(interaction, "effects.cleared")
        else:
            await self.player.add_filter(Timescale.nightcore(), requester=interaction.user)
            await self.send(interaction, "effects.added", "Nightcore")

class Spatial8DButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction", ephemeral=True)
        await interaction.response.defer()
        from voicelink.filters import Rotation
        if self.player.filters.has_filter(filter_tag="8d"):
            await self.player.remove_filter(filter_tag="8d", requester=interaction.user)
            await self.send(interaction, "effects.cleared")
        else:
            await self.player.add_filter(Rotation.nightD(), requester=interaction.user)
            await self.send(interaction, "effects.added", "8D Audio")

class IdleRadioButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction", ephemeral=True)
        await interaction.response.defer()
        new_val = not self.player.settings.get("24/7", False)
        self.player.settings["24/7"] = new_val
        if new_val and getattr(self.player.queue, "is_empty", True) and not getattr(self.player, "is_playing", False):
            await self.player._play_idle_radio()
            await dispatch_message(interaction, "📻 **24/7 Lo-Fi Radio Activated!** Playing continuous ambient beats.")
        elif new_val:
            await dispatch_message(interaction, "📻 **24/7 Voice Stay Enabled!** Rem will stay in voice and stream lo-fi when queue finishes.")
        else:
            await dispatch_message(interaction, "📻 **24/7 Idle Radio Disabled.**")

class VibeShiftButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        curr = self.player.current
        if not curr:
            return await dispatch_message(interaction, "⚠️ No song is currently playing to shift vibe from!", ephemeral=True)
        try:
            recs = await curr.get_recommendations(self.player.node)
            if recs:
                vibe_track = recs[0]
                vibe_track.requester = interaction.user
                await self.player.add_track(vibe_track, at_front=True)
                await self.player.stop()
                await dispatch_message(interaction, f"🎲 **Vibe Shift Activated!** Shifting mood to **{vibe_track.title}** ✨", ephemeral=True)
            else:
                await dispatch_message(interaction, "🎲 Rem could not discover a vibe match. Playing next in queue!", ephemeral=True)
                await self.player.stop()
        except Exception:
            await self.player.stop()

class RemVoiceDJButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction", ephemeral=True)
        order = ["maid", "tsundere", "hype", "chill"]
        curr_p = getattr(self.player, "maid_personality", "maid")
        idx = (order.index(curr_p) + 1) % len(order) if curr_p in order else 0
        new_p = order[idx]
        self.player.maid_personality = new_p

        p_names = {
            "maid": "🌸 Devoted Maid (Sweet & Polite)",
            "tsundere": "💢 Tsundere Maid (Sassy & Playful)",
            "hype": "🔥 Festival DJ Maid (High Energy)",
            "chill": "🌙 Lo-Fi Night Maid (Midnight Chill)"
        }
        await interaction.response.defer(ephemeral=True)
        if hasattr(self.player, "invoke_controller"):
            await self.player.invoke_controller(repost=False)
        await dispatch_message(interaction, f"🎙️ **Rem Voice DJ Personality Changed:** {p_names.get(new_p, new_p)} ✨", ephemeral=True)

class RoomHypeButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        self.player.hype_count = getattr(self.player, "hype_count", 0) + 1
        await interaction.response.defer(ephemeral=True)
        if hasattr(self.player, "invoke_controller"):
            await self.player.invoke_controller(repost=False)
        import random
        cheers = [
            f"💖 **{interaction.user.display_name}** hyped the track! (Total: {self.player.hype_count} Vibes 🔥)",
            f"🔥 **{interaction.user.display_name}** says the room is on fire! (Total: {self.player.hype_count} Vibes 💖)",
            f"✨ **{interaction.user.display_name}** is vibing hard! (Total: {self.player.hype_count} Vibes 🎶)",
        ]
        await dispatch_message(interaction, random.choice(cheers), ephemeral=True)

class DSPStudioButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        if not self.player.is_privileged(interaction.user):
            return await self.send(interaction, "permissions.missingFunction", ephemeral=True)
        
        class DSPOptionsView(discord.ui.View):
            def __init__(self, player):
                super().__init__(timeout=60)
                self.player = player

            @discord.ui.button(label="⚡ Bass Boost", style=discord.ButtonStyle.primary, row=0)
            async def toggle_bass(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                from voicelink.filters import Equalizer
                if self.player.filters.has_filter(filter_tag="boost"):
                    await self.player.remove_filter(filter_tag="boost", requester=btn_interaction.user)
                    await btn_interaction.response.send_message("⚡ Bass Boost disabled.", ephemeral=True)
                else:
                    await self.player.add_filter(Equalizer.boost(), requester=btn_interaction.user)
                    await btn_interaction.response.send_message("⚡ Deep Bass Boost activated!", ephemeral=True)

            @discord.ui.button(label="🌙 Nightcore", style=discord.ButtonStyle.secondary, row=0)
            async def toggle_nc(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                from voicelink.filters import Timescale
                if self.player.filters.has_filter(filter_tag="nightcore"):
                    await self.player.remove_filter(filter_tag="nightcore", requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🌙 Nightcore disabled.", ephemeral=True)
                else:
                    await self.player.add_filter(Timescale.nightcore(), requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🌙 Anime Nightcore speed activated!", ephemeral=True)

            @discord.ui.button(label="🎧 8D Spatial", style=discord.ButtonStyle.success, row=0)
            async def toggle_8d(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                from voicelink.filters import Rotation
                if self.player.filters.has_filter(filter_tag="8d"):
                    await self.player.remove_filter(filter_tag="8d", requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🎧 8D Audio disabled.", ephemeral=True)
                else:
                    await self.player.add_filter(Rotation.nightD(), requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🎧 8D 360-Degree Audio activated!", ephemeral=True)

            @discord.ui.button(label="🌊 Vaporwave", style=discord.ButtonStyle.secondary, row=1)
            async def toggle_vapor(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                from voicelink.filters import Timescale
                if self.player.filters.has_filter(filter_tag="vaporwave"):
                    await self.player.remove_filter(filter_tag="vaporwave", requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🌊 Vaporwave disabled.", ephemeral=True)
                else:
                    await self.player.add_filter(Timescale.vaporwave(), requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🌊 Slowed & Reverb Vaporwave activated!", ephemeral=True)

            @discord.ui.button(label="🕯️ Lo-Fi Warm", style=discord.ButtonStyle.secondary, row=1)
            async def toggle_lofi(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                from voicelink.filters import LowPass
                if self.player.filters.has_filter(filter_tag="lowpass"):
                    await self.player.remove_filter(filter_tag="lowpass", requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🕯️ Lo-Fi filter disabled.", ephemeral=True)
                else:
                    await self.player.add_filter(LowPass(smoothing=25.0), requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🕯️ Late Night Lo-Fi warm low-pass filter active!", ephemeral=True)

            @discord.ui.button(label="🎤 Karaoke Mode", style=discord.ButtonStyle.primary, row=1)
            async def toggle_karaoke(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                from voicelink.filters import Karaoke
                if self.player.filters.has_filter(filter_tag="karaoke"):
                    await self.player.remove_filter(filter_tag="karaoke", requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🎤 Karaoke filter disabled.", ephemeral=True)
                else:
                    await self.player.add_filter(Karaoke(level=1.0, mono_level=0.8, filter_band=220.0, filter_width=100.0), requester=btn_interaction.user)
                    await btn_interaction.response.send_message("🎤 Karaoke vocal suppressor activated! Sing along! ✨", ephemeral=True)

            @discord.ui.button(label="🧹 Reset Audio", style=discord.ButtonStyle.danger, row=2)
            async def reset_all(self, btn_interaction: discord.Interaction, button: discord.ui.Button):
                await self.player.reset_filter(requester=btn_interaction.user)
                await btn_interaction.response.send_message("🧹 All DSP filters cleared to flat master audio.", ephemeral=True)

        embed = discord.Embed(
            title="🎛️ Rem DSP Audio Studio Rack",
            description="Toggle studio-grade DSP audio filters live in your voice channel:",
            color=0x0D9488
        )
        await interaction.response.send_message(embed=embed, view=DSPOptionsView(self.player), ephemeral=True)

class AirhornDropButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await dispatch_message(interaction, f"💥 **AIRHORN DROP!** 📢 *BZZZ-BZZZ-BZZZZZZ!* (Dropped by {interaction.user.display_name})")

class CrowdCheersButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await dispatch_message(interaction, f"👏 **CROWD CHEERS!** 🎉 *WOOOOOO!* (Triggered by {interaction.user.display_name})")

class BaDumTssButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await dispatch_message(interaction, f"🥁 **BA-DUM-TSS!** 🥁 *Punchline landed!* (Triggered by {interaction.user.display_name})")

class RemCheerButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        cheers = [
            f"🌸 **Rem Cheers:** *\"Ganbare, Master {interaction.user.display_name}! Rem is cheering for you! (•ᴗ•) 💖\"*",
            f"✨ **Rem Cheers:** *\"Master {interaction.user.display_name}, you have Rem's full devotion nya~ 🎀\"*",
            f"🌟 **Rem Cheers:** *\"Subarashii! Master {interaction.user.display_name} has elite music taste! 💫\"*"
        ]
        import random
        await dispatch_message(interaction, random.choice(cheers))

class QueueButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        from .queue import QueueView
        if not self.player:
            return await self.send(interaction, "player.errors.noPlayer", ephemeral=True)

        view = QueueView(player=self.player, author=interaction.user)
        embed = await view.build_embed()
        if not interaction.response.is_done():
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
            try:
                view.response = await interaction.original_response()
            except Exception:
                pass
        else:
            view.response = await interaction.followup.send(embed=embed, view=view, ephemeral=True)

class GrabButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        track = self.player.current if self.player else None
        if not track:
            return await self.send(interaction, "player.errors.noTrackPlaying", ephemeral=True)
        embed = discord.Embed(
            title="💾 Saved Track",
            description=f"**[{track.title}]({track.uri})**\n**Artist:** {track.author}\n**Duration:** `{track.formatted_length}`",
            color=0x06B6D4,
        )
        if track.thumbnail:
            embed.set_thumbnail(url=track.thumbnail)
        try:
            await interaction.user.send(embed=embed)
            await dispatch_message(interaction, "💾 Sent the current track to your DMs!")
        except discord.Forbidden:
            await interaction.response.send_message(embed=embed, ephemeral=True)

class FiltersButton(ControlButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    async def callback(self, interaction: discord.Interaction):
        if not self.player:
            return await self.send(interaction, "player.errors.noPlayer", ephemeral=True)
        view = discord.ui.View(timeout=60)
        view.add_item(Effects(self.player, {"label": "Select an audio filter..."}, row=0))
        await interaction.response.send_message("🎛️ **Choose an audio filter:**", view=view, ephemeral=True)

BUTTON_TYPE: Dict[str, Type[Union[ControlButton, ControlSelect]]] = {
    "back": Back,
    "play-pause": PlayPause,
    "skip": Skip,
    "stop": Stop,
    "add-fav": AddFav,
    "loop": Loop,
    "volumeup": VolumeUp,
    "volumedown": VolumeDown,
    "volumemute": VolumeMute,
    "autoplay": AutoPlay,
    "shuffle": Shuffle,
    "forward": Forward,
    "rewind": Rewind,
    "lyrics": Lyrics,
    "tracks": Tracks,
    "effects": Effects,
    "bassboost": BassBoostButton,
    "nightcore": NightcoreButton,
    "spatial8d": Spatial8DButton,
    "idleradio": IdleRadioButton,
    "vibeshift": VibeShiftButton,
    "remvoicedj": RemVoiceDJButton,
    "roomhype": RoomHypeButton,
    "dspstudio": DSPStudioButton,
    "airhorn": AirhornDropButton,
    "applause": CrowdCheersButton,
    "badumtss": BaDumTssButton,
    "remcheer": RemCheerButton,
    "queue": QueueButton,
    "grab": GrabButton,
    "filters": FiltersButton,
}

DEFAULT_BUTTONS = [
    {
        "back": {"emoji": "⏮️", "emoji_key": "lastpage", "label": "Prev"},
        "loop": {
            "states": {
                "off": {"emoji": "🔁", "label": "Loop"},
                "track": {"emoji": "🔂", "label": "1x"},
                "queue": {"emoji": "🔁", "label": "All"}
            }
        },
        "play-pause": {
            "states": {
                "pause": {"emoji": "⏸️", "emoji_key": "spotifypause", "label": "Pause"},
                "resume": {"emoji": "▶️", "emoji_key": "musicbeat", "label": "Play"}
            }
        },
        "shuffle": {"emoji": "🔀", "emoji_key": "yaeheartsparkles", "label": "Mix"},
        "skip": {"emoji": "⏭️", "emoji_key": "nextpage", "label": "Skip"}
    },
    {
        "rewind": {"emoji": "⏪", "label": "-10s"},
        "queue": {"emoji": "📜", "emoji_key": "spotifyqueueadd", "label": "Queue"},
        "stop": {"emoji": "⏹️", "label": "Stop", "style": "red"},
        "filters": {"emoji": "🎛️", "label": "FX"},
        "forward": {"emoji": "⏩", "label": "+10s"}
    },
    {
        "volumedown": {"emoji": "🔉", "label": "Vol-"},
        "grab": {"emoji": "💾", "emoji_key": "spotifydownload", "label": "Grab"},
        "add-fav": {"emoji": "💜", "emoji_key": "spotifyfavourite", "label": "Like"},
        "autoplay": {
            "states": {
                "on": {"emoji": "♾️", "emoji_key": "whitesparklies", "label": "Auto: ON", "style": "green"},
                "off": {"emoji": "♾️", "emoji_key": "aec", "label": "Auto: OFF", "style": "gray"}
            }
        },
        "volumeup": {"emoji": "🔊", "label": "Vol+"}
    }
]

class InteractiveController(discord.ui.View):
    def __init__(self, player: "voicelink.Player"):
        super().__init__(timeout=None)

        self.player: voicelink.Player = player
        buttons_config = Config().controller.get("buttons") if isinstance(Config().controller, dict) else None
        if not buttons_config or len(buttons_config) < 2:
            buttons_config = DEFAULT_BUTTONS

        for row_num, btn_row in enumerate(buttons_config):
            for btn_name, btn_data in btn_row.items():
                btn_class = BUTTON_TYPE.get(btn_name.lower())
                if not btn_class:
                    continue
                
                try:
                    self.add_item(btn_class(player=player, btn_data=btn_data, row=row_num))
                except ValueError:
                    pass
                
        self.cooldown = commands.CooldownMapping.from_cooldown(5.0, 5.0, key)
            
    def _is_user_in_player_vc(self, user: discord.abc.User) -> bool:
        """Strictly verify that the user is connected to the player's active voice channel."""
        voice_ch = self.player.channel or (
            self.player.guild.me.voice.channel
            if getattr(self.player, "guild", None)
            and getattr(self.player.guild, "me", None)
            and getattr(self.player.guild.me, "voice", None)
            else None
        )
        if not voice_ch:
            return False

        user_voice_ch = getattr(getattr(user, "voice", None), "channel", None)
        if user_voice_ch is not None and (
            user_voice_ch == voice_ch or getattr(user_voice_ch, "id", None) == getattr(voice_ch, "id", None)
        ):
            return True

        members = getattr(voice_ch, "members", None)
        if isinstance(members, (list, tuple, set)):
            return user in members
        return False

    async def interaction_check(self, interaction: discord.Interaction):
        # Acknowledge immediately so slow node/DB work cannot hit Discord's
        # 3s interaction deadline ("Rem didn't respond in time"). Callbacks
        # already handle deferred interactions via followup/message edit.
        try:
            if not interaction.response.is_done():
                await interaction.response.defer(ephemeral=True)
        except Exception:
            pass

        if not getattr(self.player.node, "_available", False):
            import voicelink
            try:
                alt_node = voicelink.NodePool.get_node()
                if alt_node and getattr(alt_node, "_available", False):
                    self.player.node = alt_node
            except Exception:
                pass

        if not getattr(self.player.node, "_available", False):
            await send_localized_message(interaction, "player.errors.nodeReconnect", ephemeral=True)
            return False

        user_id = getattr(interaction.user, "id", None)
        try:
            from music_bot.config import is_bot_owner
            if (user_id and is_bot_owner(user_id)) or user_id in getattr(Config(), "bot_access_user", ()):
                return True
        except Exception:
            if user_id in getattr(Config(), "bot_access_user", ()):
                return True

        if self._is_user_in_player_vc(interaction.user):
            retry_after = self.cooldown.update_rate_limit(interaction)
            if retry_after:
                raise ButtonOnCooldown(retry_after)
            return True

        ch_mention = self.player.channel.mention if self.player.channel else "a voice channel"
        await send_localized_message(interaction, "voice.connection.notInChannel", interaction.user.mention, ch_mention, ephemeral=True)
        return False

    async def on_error(self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item) -> None:
        # A callback may already have acknowledged/deferred before raising.
        # Use a follow-up in that case to avoid a second-response failure.
        async def report(message: str) -> None:
            if interaction.response.is_done():
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)

        if isinstance(error, ButtonOnCooldown):
            sec = int(error.retry_after)
            return await report(f"You're on cooldown for {sec} second{'' if sec == 1 else 's'}!")
        
        if isinstance(error, voicelink.VoicelinkException):
            return await report(str(error))

        if isinstance(error, (discord.NotFound, discord.InteractionResponded)):
            # Interaction already expired on Discord's side; notify in-channel.
            context = getattr(self.player, "bound_channel", None) or getattr(
                getattr(getattr(self.player, "context", None), "channel", None), None
            )
            if context is not None and hasattr(context, "send"):
                try:
                    await context.send("⚠️ That control timed out. Please try again.")
                except Exception:
                    pass
            return

        await super().on_error(interaction, error, item)


class InteractiveLayoutController(discord.ui.LayoutView):
    """Discord Components V2 JukeBox-style Now Playing card with buttons inside the cyan container."""

    def __init__(self, player: "voicelink.Player", current_track=None):
        super().__init__(timeout=None)
        self.player: voicelink.Player = player
        self.cooldown = commands.CooldownMapping.from_cooldown(5.0, 5.0, key)

        from utils.emojis import get_emoji
        track = current_track or getattr(player, "current", None)
        bot_avatar = (
            player.bot.user.display_avatar.url
            if getattr(player, "bot", None) and getattr(player.bot, "user", None)
            else "https://cdn.discordapp.com/embed/avatars/0.png"
        )

        if track:
            header = f"{get_emoji('spotifypause')} Paused" if getattr(player, "is_paused", False) else f"{get_emoji('musicbeat')} Now Playing"
            dur_ms = getattr(track, "length", 0) or 0
            dur_sec = max(1, int(dur_ms / 1000))
            hrs, rem_sec = divmod(dur_sec, 3600)
            mins, secs = divmod(rem_sec, 60)
            dur_str = f"{hrs}h {mins}m" if hrs else f"{mins}:{secs:02d}"

            track_url = getattr(track, "uri", "") or ""
            track_title = getattr(track, "title", "Unknown Track")
            author = getattr(track, "author", "Unknown Artist")
            requester = getattr(track, "requester", None)
            req_mention = requester.mention if requester else "Unknown"
            thumb_url = getattr(track, "thumbnail", None) or bot_avatar
            title_line = f"**[{track_title}](<{track_url}>)**" if track_url else f"**{track_title}**"
            body_text = (
                f"### {header}\n"
                f"{title_line}\n\n"
                f"{get_emoji('musicnotes')} **Artist:** {author}\n"
                f"⏱️ **Duration:** {dur_str}\n"
                f"{get_emoji('heartweb')} **Requester:** {req_mention}"
            )
        else:
            thumb_url = bot_avatar
            body_text = (
                f"### {get_emoji('whitebutterfly')} Rem Music\n"
                f"Ready to play! Use `/play <song>` in your voice channel."
            )

        vol = getattr(player, "volume", 100)
        repeat = getattr(player.queue, "repeat", "off")
        loop_str = str(repeat).capitalize() if repeat else "Off"
        auto_str = "On" if getattr(player, "autoplay", False) else "Off"
        q = getattr(player, "queue", None)
        queue_len = q.count if hasattr(q, "count") else (len(q) if q is not None and hasattr(q, "__len__") else 0)
        queue_str = f"{queue_len}" if queue_len else "None"
        filters_obj = getattr(player, "filters", None)
        filter_names = (
            [getattr(f, "tag", str(f)) for f in filters_obj.get_filters()]
            if (filters_obj and hasattr(filters_obj, "get_filters"))
            else []
        )
        filter_str = ", ".join(filter_names) if filter_names else "None"
        status_line = f"Volume: {vol}% | Loop: {loop_str} | Autoplay: {auto_str} | Queue: {queue_str} | Filters: {filter_str}"

        children: list[discord.ui.Item] = [
            discord.ui.Section(
                discord.ui.TextDisplay(body_text),
                accessory=discord.ui.Thumbnail(media=thumb_url),
            ),
            discord.ui.Separator(spacing=discord.SeparatorSpacing.small, visible=True),
            discord.ui.TextDisplay(status_line),
        ]

        buttons_config = Config().controller.get("buttons") if isinstance(Config().controller, dict) else None
        if not buttons_config or len(buttons_config) < 2:
            buttons_config = DEFAULT_BUTTONS

        for btn_row in buttons_config[:3]:
            row_items = []
            for btn_name, btn_data in btn_row.items():
                btn_class = BUTTON_TYPE.get(btn_name.lower())
                if not btn_class or issubclass(btn_class, ControlSelect):
                    continue
                try:
                    row_items.append(btn_class(player=player, btn_data=btn_data))
                except Exception:
                    pass
            if row_items:
                children.append(discord.ui.ActionRow(*row_items[:5]))

        self.add_item(
            discord.ui.Container(
                *children,
                accent_colour=discord.Color.from_rgb(6, 182, 212),
            )
        )

    def _is_user_in_player_vc(self, user: discord.abc.User) -> bool:
        return InteractiveController._is_user_in_player_vc(self, user)

    async def interaction_check(self, interaction: discord.Interaction):
        return await InteractiveController.interaction_check(self, interaction)

    async def on_error(self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item) -> None:
        return await InteractiveController.on_error(self, interaction, error, item)

class AutoDJPromptView(discord.ui.View):
    def __init__(self, player: "voicelink.Player"):
        super().__init__(timeout=120)
        self.player = player

    @discord.ui.button(label="Start Auto DJ", style=discord.ButtonStyle.primary, emoji="♾️")
    async def start_autodj(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.player.is_privileged(interaction.user):
            return await interaction.response.send_message("❌ Missing permission to control playback.", ephemeral=True)
        self.player.settings["autoplay"] = True
        try:
            from voicelink import MongoDBHandler
            await MongoDBHandler.update_settings(interaction.guild_id, {"$set": {"autoplay": True}})
        except Exception:
            pass
        await interaction.response.edit_message(content=f"♾️ **Auto DJ Activated by {interaction.user.mention}!** Rem is finding and queuing similar songs... ✨", embed=None, view=None)
        await self.player.get_recommendations()
        if not self.player.is_playing:
            await self.player.do_next()

    @discord.ui.button(label="24/7 Lo-Fi Radio", style=discord.ButtonStyle.secondary, emoji="📻")
    async def start_lofi(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.player.is_privileged(interaction.user):
            return await interaction.response.send_message("❌ Missing permission to control playback.", ephemeral=True)
        self.player.settings["24/7"] = True
        await interaction.response.edit_message(content=f"📻 **24/7 Lo-Fi Radio Activated by {interaction.user.mention}!** Streaming soothing beats... 🌙", embed=None, view=None)
        await self.player._play_idle_radio()

    @discord.ui.button(label="Leave Voice", style=discord.ButtonStyle.danger, emoji="⏹️")
    async def stop_leave(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.player.is_privileged(interaction.user):
            return await interaction.response.send_message("❌ Missing permission to control playback.", ephemeral=True)
        await interaction.response.edit_message(content=f"⏹️ **Session ended by {interaction.user.mention}. See you next time! 🌸**", embed=None, view=None)
        await self.player.teardown()
