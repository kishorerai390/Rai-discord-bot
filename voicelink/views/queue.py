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

from __future__ import annotations

import discord

from typing import TYPE_CHECKING

from .utils import Pagination
from .pagination import PaginationView

from ..language import LangHandler
from ..config import Config
from ..utils import format_ms, truncate_string

if TYPE_CHECKING:
    from ..player import Player
    from ..objects import Track

class QueueView(PaginationView):
    """
    A Discord UI view for displaying and interacting with a paginated list of tracks.

    Attributes:
        player (Player): The player containing the track queue or history.
        author (discord.Member): The member who initiated the view.
        is_queue (bool): Indicates if the list is a queue or history.
        pagination (Pagination[Track]): Manages pagination of track lists.
        response (discord.Message): The message containing the view.
        total_duration (str): The total duration of the tracks.
    """

    def __init__(self, player: "Player", author: discord.Member, is_queue: bool = True) -> None:
        super().__init__(
            Pagination["Track"](
                items=player.queue.tracks() if is_queue else list(reversed(player.queue.history(not player.current))),
                page_size=7,
            ),
            author
        )

        self.player: Player = player
        self.is_queue: bool = is_queue
        self.total_duration = self.calculate_total_duration()
        self.response: discord.Message = None
        self._sync_remove_select()

    def _sync_remove_select(self) -> None:
        """Refresh the track-removal dropdown options from current queue items."""
        for child in list(self.children):
            if isinstance(child, RemoveTrackSelect):
                self.remove_item(child)

        if self.is_queue and not self.player.queue.is_empty:
            tracks = self.player.queue.tracks()[:25]
            if tracks:
                self.add_item(RemoveTrackSelect(self, tracks))

    def _reload_items(self) -> None:
        items = self.player.queue.tracks() if self.is_queue else list(reversed(self.player.queue.history(not self.player.current)))
        self.pagination.items = items
        self.pagination.current_page = 1
        self.total_duration = self.calculate_total_duration()
        self._sync_remove_select()

    @discord.ui.button(label="Shuffle", emoji="🔀", style=discord.ButtonStyle.secondary, row=1)
    async def shuffle_btn(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if not self.player.is_privileged(interaction.user):
            return await interaction.response.send_message("❌ Only DJs or authorized users can shuffle the queue.", ephemeral=True)
        await interaction.response.defer()
        await self.player.shuffle("queue", interaction.user)
        self._reload_items()
        await self.update_message(interaction)

    @discord.ui.button(label="Move", emoji="↕️", style=discord.ButtonStyle.secondary, row=1)
    async def move_btn(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if not self.player.is_privileged(interaction.user):
            return await interaction.response.send_message("❌ Only DJs or authorized users can reorder the queue.", ephemeral=True)
        if self.player.queue.count < 2:
            return await interaction.response.send_message("ℹ️ Need at least 2 tracks in the queue to move.", ephemeral=True)
        await interaction.response.send_modal(MoveTrackModal(self))

    @discord.ui.button(label="Clear", emoji="🧹", style=discord.ButtonStyle.danger, row=1)
    async def clear_btn(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if not self.player.is_privileged(interaction.user):
            return await interaction.response.send_message("❌ Only DJs or authorized users can clear the queue.", ephemeral=True)
        await interaction.response.defer()
        await self.player.clear_queue("queue", interaction.user)
        self._reload_items()
        await self.update_message(interaction)

    @discord.ui.button(label="History / Queue", emoji="🕒", style=discord.ButtonStyle.primary, row=1)
    async def toggle_history_btn(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await interaction.response.defer()
        self.is_queue = not self.is_queue
        self._reload_items()
        await self.update_message(interaction)

    def calculate_total_duration(self) -> str:
        """Calculate the total duration of the tracks."""
        try:
            return format_ms(sum(track.length for track in self.pagination.items))
        except Exception:
            return "∞"

    def format_description(self, tracks: list["Track"], texts: list[str]) -> str:
        """Format the description for the embed based on current tracks."""
        now_playing = (
            texts[1].format(self.player.current.uri, f"```{self.player.current.title}```")
            if self.player.current else texts[2].format("None")
        )

        track_list = "\n".join([
            f"{track.emoji} `{i:>2}.` `[{texts[3] if track.is_stream else format_ms(track.length)}]` "
            f"[{truncate_string(track.title)}]({track.uri}) {track.requester.mention}"
            for i, track in enumerate(tracks, start=self.pagination.start_index + 1)
        ])

        return f"{now_playing}\n**{texts[4] if self.is_queue else texts[5]}**\n{track_list}"

    async def on_timeout(self) -> None:
        """Disable all buttons when the view times out."""
        for child in self.children:
            child.disabled = True
        try:
            await self.response.edit(view=self)
        except discord.HTTPException:
            pass
        
    async def build_embed(self) -> discord.Embed:
        """Build the embed for the current page of tracks."""
        tracks = self.pagination.get_current_page_items()
        texts = await LangHandler.get_lang(
            self.author.guild.id,
            "queue.view.title",
            "queue.view.desc",
            "player.playback.nowplayingDesc",
            "common.status.live",
            "queue.management.title",
            "queue.view.historyTitle",
            "playlist.view.footer2",
        )

        embed = discord.Embed(title=texts[0], color=Config().embed_color)
        embed.description = self.format_description(tracks, texts)
        
        if self.player.current:
            embed.set_thumbnail(url=self.player.current.thumbnail)
            
        embed.set_footer(text=texts[6].format(self.total_duration))

        return embed

    async def update_message(self, interaction: discord.Interaction) -> None:
        """Update the view and edit the message with the new embed."""
        super().update_view()

        if interaction.response.is_done():
            embed = await self.build_embed()
            if self.response:
                await interaction.followup.edit_message(self.response.id, embed=embed, view=self)
            else:
                await interaction.edit_original_response(embed=embed, view=self)
        else:
            await interaction.response.edit_message(embed=await self.build_embed(), view=self)


class RemoveTrackSelect(discord.ui.Select):
    def __init__(self, queue_view: QueueView, tracks: list["Track"]) -> None:
        options = [
            discord.SelectOption(
                label=f"{idx}. {truncate_string(t.title, 45)}",
                description=f"{truncate_string(t.author, 30)} ({format_ms(t.length) if not t.is_stream else 'Live'})",
                value=str(idx),
            )
            for idx, t in enumerate(tracks, start=1)
        ]
        super().__init__(
            placeholder="🗑️ Remove a track from queue...",
            min_values=1,
            max_values=1,
            options=options,
            row=2,
        )
        self.queue_view = queue_view

    async def callback(self, interaction: discord.Interaction) -> None:
        if not self.queue_view.player.is_privileged(interaction.user):
            return await interaction.response.send_message("❌ Only DJs or authorized users can remove tracks.", ephemeral=True)
        await interaction.response.defer()
        pos = int(self.values[0])
        await self.queue_view.player.remove_track(pos, member=interaction.user)
        self.queue_view._reload_items()
        await self.queue_view.update_message(interaction)


class MoveTrackModal(discord.ui.Modal, title="Move Track in Queue"):
    from_pos = discord.ui.TextInput(label="Current Position #", placeholder="e.g. 3", required=True, max_length=4)
    to_pos = discord.ui.TextInput(label="New Position #", placeholder="e.g. 1", required=True, max_length=4)

    def __init__(self, queue_view: QueueView) -> None:
        super().__init__()
        self.queue_view = queue_view

    async def on_submit(self, interaction: discord.Interaction) -> None:
        try:
            src = int(self.from_pos.value.strip())
            dst = int(self.to_pos.value.strip())
        except ValueError:
            return await interaction.response.send_message("❌ Positions must be valid numbers.", ephemeral=True)

        q_len = self.queue_view.player.queue.count
        if not (1 <= src <= q_len and 1 <= dst <= q_len):
            return await interaction.response.send_message(f"❌ Positions must be between 1 and {q_len}.", ephemeral=True)

        await interaction.response.defer()
        await self.queue_view.player.move_track(src, dst, member=interaction.user)
        self.queue_view._reload_items()
        await self.queue_view.update_message(interaction)