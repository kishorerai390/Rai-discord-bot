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
import os
import voicelink
import psutil
import function as func

from discord import app_commands
from discord.ext import commands
from function import (
    get_aliases,
    cooldown_check
)

from voicelink import MongoDBHandler, LangHandler
from voicelink.views import DebugView, HelpView, EmbedBuilderView
from voicelink.placeholders import PlayerPlaceholder
from voicelink.utils import format_ms, format_bytes, dispatch_message, send_localized_message

_RESET_LABELS: dict[str, str] = {
    "prefix": "prefix",
    "language": "lang",
    "dj role": "dj",
    "queue mode": "queue_type",
    "24/7 mode": "24/7",
    "vote bypass": "disabled_vote",
    "default volume": "volume",
    "music controller": "controller",
    "duplicate tracks": "duplicate_track",
    "controller messages": "controller_msg",
    "silent messages": "silent_msg",
    "stage announce template": "stage_announce_template",
    "song request channel": "music_request_channel",
    "custom controller embeds": "default_controller"
}
         
def status_icon(status: bool) -> str:
    return "✅" if status else "❌"

def owner_or_manage_guild(ctx: commands.Context) -> bool:
    """Allow the configured bot owner to manage Rem settings without server Manage Server permission."""
    owner_ids = {1457380609641938981}
    for env_name in ("BOT_OWNER_ID", "BOT_OWNER_IDS", "BOT_CREATOR_ID", "CREATOR_ID", "DEVELOPER_ID", "OWNER_ID", "FOUNDER_ID"):
        raw_ids = os.getenv(env_name, "")
        for raw_id in raw_ids.replace(";", ",").split(","):
            if raw_id.strip().isdigit():
                owner_ids.add(int(raw_id.strip()))

    if getattr(ctx.author, "id", None) in owner_ids:
        return True

    return bool(
        getattr(ctx, "guild", None)
        and getattr(getattr(ctx.author, "guild_permissions", None), "manage_guild", False)
    )


async def _build_settings_embed(bot: commands.Bot, guild: discord.Guild) -> discord.Embed:
    """Build the live per-server settings embed."""
    settings = await MongoDBHandler.get_settings(guild.id)
    texts = await LangHandler.get_lang(
        guild.id,
        "settings.menu", "settings.basic.title", "settings.basic.value",
        "settings.queue.title", "settings.queue.value", "settings.voice.title",
        "settings.permissions.title", "settings.permissions.value"
    )
    embed = discord.Embed(color=voicelink.Config().embed_color)
    if bot and bot.user:
        embed.set_author(name=texts[0].format(guild.name), icon_url=bot.user.display_avatar.url)
    if guild.icon:
        embed.set_thumbnail(url=guild.icon.url)

    dj_role = guild.get_role(settings.get('dj', 0))
    embed.add_field(name=texts[1], value=texts[2].format(
        settings.get('prefix', voicelink.Config().bot_prefix) or 'None',
        settings.get('lang', LangHandler._default_lang),
        settings.get('controller', True),
        dj_role.name if dj_role else 'None',
        settings.get('disabled_vote', False),
        settings.get('24/7', False),
        settings.get('volume', 100),
        format_ms(settings.get('played_time', 0) * 60 * 1000),
        inline=True)
    )
    embed.add_field(name=texts[3], value=texts[4].format(
        settings.get("queue_type", "Queue"),
        settings.get("max_queue", voicelink.Config().max_queue),
        settings.get("duplicate_track", True)
    ))
    embed.add_field(
        name="🗳️ Vote-Skip Quorum",
        value=f"`{settings.get('vote_skip_ratio', 50)}%` of active human listeners",
        inline=True,
    )

    if stage_template := settings.get("stage_announce_template"):
        embed.add_field(name=texts[5], value=f"```{stage_template}```", inline=False)

    if guild.me:
        perms = guild.me.guild_permissions
        embed.add_field(name=texts[6], value=texts[7].format(
                status_icon(perms.administrator),
                status_icon(perms.manage_guild),
                status_icon(perms.manage_channels),
                status_icon(perms.manage_messages)
            ),
            inline=False
        )
    return embed


class SettingsValueModal(discord.ui.Modal):
    """Modal for entering numeric server settings (volume or max queue)."""
    value_input = discord.ui.TextInput(label="Value", placeholder="Enter a number", required=True, max_length=5)

    def __init__(self, hub_view: "DiscordSettingsHubView", field: str, title: str, min_val: int, max_val: int) -> None:
        super().__init__(title=title)
        self.hub_view = hub_view
        self.field = field
        self.min_val = min_val
        self.max_val = max_val
        self.value_input.label = f"Enter value ({min_val} - {max_val})"

    async def on_submit(self, interaction: discord.Interaction) -> None:
        try:
            val = int(self.value_input.value.strip())
        except ValueError:
            return await interaction.response.send_message("❌ Please enter a valid whole number.", ephemeral=True)

        if not (self.min_val <= val <= self.max_val):
            return await interaction.response.send_message(
                f"❌ Value must be between `{self.min_val}` and `{self.max_val}`.", ephemeral=True
            )

        await MongoDBHandler.update_settings(interaction.guild_id, {"$set": {self.field: val}})
        player: voicelink.Player = interaction.guild.voice_client if interaction.guild else None
        if player:
            player.settings[self.field] = val
            if self.field == "volume":
                await player.set_volume(val, interaction.user)

        embed = await _build_settings_embed(self.hub_view.bot, interaction.guild)
        await interaction.response.edit_message(embed=embed, view=self.hub_view)


class DiscordSettingsHubView(discord.ui.View):
    """Interactive Discord-native server music settings hub."""

    def __init__(self, bot: commands.Bot, author_id: int) -> None:
        super().__init__(timeout=180)
        self.bot = bot
        self.author_id = author_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        owner_ids = {1457380609641938981}
        for env_name in ("BOT_OWNER_ID", "BOT_OWNER_IDS"):
            for raw_id in os.getenv(env_name, "").replace(";", ",").split(","):
                if raw_id.strip().isdigit():
                    owner_ids.add(int(raw_id.strip()))
        if interaction.user.id in owner_ids:
            return True
        if interaction.guild and getattr(getattr(interaction.user, "guild_permissions", None), "manage_guild", False):
            return True
        await interaction.response.send_message("❌ Manage Server permission is required to change music settings.", ephemeral=True)
        return False

    @discord.ui.select(
        placeholder="⚙️ Configure Server Music Settings...",
        options=[
            discord.SelectOption(label="Set Default Volume (1-150%)", value="volume", emoji="🔊"),
            discord.SelectOption(label="Set Vote-Skip Percentage (10-100%)", value="vote_skip_ratio", emoji="🗳️"),
            discord.SelectOption(label="Set Maximum Queue Size", value="max_queue", emoji="📦"),
            discord.SelectOption(label="Toggle Duplicate Track Shield", value="duplicate_track", emoji="🛡️"),
            discord.SelectOption(label="Toggle 24/7 Voice Mode", value="24/7", emoji="📻"),
            discord.SelectOption(label="Toggle Music Controller", value="controller", emoji="🎛️"),
            discord.SelectOption(label="Toggle Vote-Skip Bypass", value="disabled_vote", emoji="🗳️"),
            discord.SelectOption(label="Toggle Autoplay Default", value="autoplay", emoji="♾️"),
        ],
    )
    async def setting_select(self, interaction: discord.Interaction, select: discord.ui.Select) -> None:
        choice = select.values[0]
        if choice == "volume":
            return await interaction.response.send_modal(
                SettingsValueModal(self, "volume", "Set Default Volume", 1, 150)
            )
        if choice == "vote_skip_ratio":
            return await interaction.response.send_modal(
                SettingsValueModal(self, "vote_skip_ratio", "Set Vote-Skip Threshold (%)", 10, 100)
            )
        if choice == "max_queue":
            return await interaction.response.send_modal(
                SettingsValueModal(self, "max_queue", "Set Max Queue Size", 10, 1000)
            )

        settings = await MongoDBHandler.get_settings(interaction.guild_id)
        current = bool(settings.get(choice, choice in ("controller", "duplicate_track")))
        new_val = not current
        await MongoDBHandler.update_settings(interaction.guild_id, {"$set": {choice: new_val}})
        player: voicelink.Player = interaction.guild.voice_client if interaction.guild else None
        if player:
            player.settings[choice] = new_val
            if choice == "autoplay":
                player.autoplay = new_val

        embed = await _build_settings_embed(self.bot, interaction.guild)
        await interaction.response.edit_message(embed=embed, view=self)


class Settings(commands.Cog, name="settings"):
    def __init__(self, bot) -> None:
        self.bot: commands.Bot = bot
        self.description = "This category is only available to admin permissions on the server."
    
    @commands.hybrid_group(
        name="settings",
        aliases=get_aliases("settings"),
        invoke_without_command=True
    )
    async def settings(self, ctx: commands.Context):
        view = HelpView(self.bot, ctx.author)
        embed = view.build_embed(self.qualified_name)
        view.response = await dispatch_message(ctx, embed, view=view)
    
    @settings.command(name="prefix", aliases=get_aliases("prefix"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def prefix(self, ctx: commands.Context, prefix: str):
        "Change the default prefix for message commands."
        if not self.bot.intents.message_content:
            return await send_localized_message(ctx, "common.error.missingIntents", "MESSAGE_CONTENT", ephemeral=True)
        
        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {"prefix": prefix}})
        await send_localized_message(ctx, "settings.actions.prefixSet", prefix, prefix)

    @settings.command(name="language", aliases=get_aliases("language"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def language(self, ctx: commands.Context, language: str):
        "You can choose your preferred language, the bot message will change to the language you set."
        language = language.upper()
        if language not in voicelink.LangHandler.get_all_languages():
            return await send_localized_message(ctx, "settings.actions.languageNotFound")

        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'lang': language}})
        await send_localized_message(ctx, 'settings.actions.languageChanged', language)

    @language.autocomplete('language')
    async def autocomplete_callback(self, interaction: discord.Interaction, current: str) -> list:
        LANG_CHOICES = [
            ("English 🇺🇸 (EN)", "EN"),
            ("Deutsch 🇩🇪 (DE)", "DE"),
            ("Español 🇪🇸 (ES)", "ES"),
            ("Français 🇫🇷 (FR)", "FR"),
            ("日本語 🇯🇵 (JA)", "JA"),
            ("한국어 🇰🇷 (KO)", "KO"),
            ("Русский 🇷🇺 (RU)", "RU"),
            ("Tiếng Việt 🇻🇳 (VN)", "VN"),
            ("简体中文 🇨🇳 (ZHCN)", "ZHCN"),
            ("繁體中文 🇹🇼 (ZHTW)", "ZHTW"),
            ("Polski 🇵🇱 (PL)", "PL"),
            ("Українська 🇺🇦 (UA)", "UA"),
        ]
        try:
            curr = (current or "").strip().lower()
            if curr:
                choices = [
                    app_commands.Choice(name=label, value=code)
                    for label, code in LANG_CHOICES
                    if curr in label.lower() or curr in code.lower()
                ]
            else:
                choices = [app_commands.Choice(name=label, value=code) for label, code in LANG_CHOICES]
            return choices[:25]
        except Exception as e:
            func.logger.debug(f"Language autocomplete fallback: {e}")
            return [app_commands.Choice(name="English 🇺🇸 (EN)", value="EN")]

    @settings.command(name="dj", aliases=get_aliases("dj"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def dj(self, ctx: commands.Context, role: discord.Role = None):
        "Set a DJ role or remove DJ role."
        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'dj': role.id}} if role else {"$unset": {'dj': None}})
        await send_localized_message(ctx, 'settings.actions.djSet', f"<@&{role.id}>" if role else "None")

    @settings.command(name="queue", aliases=get_aliases("queue"))
    @app_commands.choices(mode=[
        app_commands.Choice(name=queue_type.capitalize(), value=queue_type)
        for queue_type in voicelink.queue.QUEUE_TYPES.keys()
    ])
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def queue(self, ctx: commands.Context, mode: str):
        "Change to another type of queue mode."
        mode = mode if mode.lower() in voicelink.queue.QUEUE_TYPES else next(iter(voicelink.queue.QUEUE_TYPES))
        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {"queue_type": mode}})
        await send_localized_message(ctx, "settings.actions.queueModeSet", mode.capitalize())

    @settings.command(name="247", aliases=get_aliases("247"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def playforever(self, ctx: commands.Context):
        "Toggles 24/7 mode, which disables automatic inactivity-based disconnects."
        settings = await MongoDBHandler.get_settings(ctx.guild.id)
        toggle = settings.get('24/7', False)
        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'24/7': not toggle}})
        await send_localized_message(ctx, 'settings.actions.mode247', await LangHandler.get_lang(ctx.guild.id, "common.status.enabled" if not toggle else "common.status.disabled"))

    @settings.command(name="bypassvote", aliases=get_aliases("bypassvote"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def bypassvote(self, ctx: commands.Context):
        "Toggles voting system."
        settings = await MongoDBHandler.get_settings(ctx.guild.id)
        toggle = settings.get('disabled_vote', True)
        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'disabled_vote': not toggle}})
        await send_localized_message(ctx, 'settings.actions.bypassVote', await LangHandler.get_lang(ctx.guild.id, "common.status.enabled" if not toggle else "common.status.disabled"))

    @settings.command(name="view", aliases=get_aliases("view"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def view(self, ctx: commands.Context):
        "Show all the bot settings in your server."
        embed = await _build_settings_embed(self.bot, ctx.guild)
        view = DiscordSettingsHubView(self.bot, ctx.author.id)
        await dispatch_message(ctx, embed, view=view)

    @settings.command(name="volume", aliases=get_aliases("volume"))
    @app_commands.describe(value="Input a integer.")
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def volume(self, ctx: commands.Context, value: commands.Range[int, 1, 150]):
        "Set the player's volume."
        player: voicelink.Player = ctx.guild.voice_client
        if player:
            await player.set_volume(value, ctx.author)

        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'volume': value}})
        await send_localized_message(ctx, 'settings.actions.volumeSet', value)

    @settings.command(name="togglecontroller", aliases=get_aliases("togglecontroller"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def togglecontroller(self, ctx: commands.Context):
        "Toggles the music controller."
        settings = await MongoDBHandler.get_settings(ctx.guild.id)
        toggle = not settings.get('controller', True)

        player: voicelink.Player = ctx.guild.voice_client
        if player and toggle is False and player.controller:
            try:
                await player.controller.delete()
            except:
                discord.ui.View.from_message(player.controller).stop()

        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'controller': toggle}})
        await send_localized_message(ctx, 'settings.actions.controllerToggled', await LangHandler.get_lang(ctx.guild.id, "common.status.enabled" if toggle else "common.status.disabled"))

    @settings.command(name="duplicatetrack", aliases=get_aliases("duplicatetrack"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def duplicatetrack(self, ctx: commands.Context):
        "Toggle Rem to prevent duplicate songs from queuing."
        settings = await MongoDBHandler.get_settings(ctx.guild.id)
        toggle = not settings.get('duplicate_track', False)
        player: voicelink.Player = ctx.guild.voice_client
        if player:
            player.queue._allow_duplicate = toggle

        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'duplicate_track': toggle}})
        return await send_localized_message(ctx, "settings.actions.duplicateTrackToggled", await LangHandler.get_lang(ctx.guild.id, "common.status.disabled" if toggle else "common.status.enabled"))
    
    @settings.command(name="customcontroller", aliases=get_aliases("customcontroller"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def customcontroller(self, ctx: commands.Context):
        "Customizes music controller embeds."
        settings = await MongoDBHandler.get_settings(ctx.guild.id)
        controller_settings = settings.get("default_controller") or voicelink.Config().controller or {}
        default_controller = voicelink.Config().controller or {}
        controller_embeds = controller_settings.get("embeds") if isinstance(controller_settings, dict) else None
        controller_embeds = controller_embeds or default_controller.get("embeds") or {}

        placeholder = PlayerPlaceholder(ctx.bot)
        view = EmbedBuilderView(ctx, placeholder, controller_embeds.copy())
        view.response = await dispatch_message(ctx, view.build_embed(), view=view)

    @settings.command(name="controllermsg", aliases=get_aliases("controllermsg"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def controllermsg(self, ctx: commands.Context):
        "Toggles to send a message when clicking the button in the music controller."
        settings = await MongoDBHandler.get_settings(ctx.guild.id)
        toggle = not settings.get('controller_msg', True)

        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'controller_msg': toggle}})
        await send_localized_message(ctx, 'settings.actions.controllerMsgToggled', await LangHandler.get_lang(ctx.guild.id, "common.status.enabled" if toggle else "common.status.disabled"))
    
    @settings.command(name="silentmsg", aliases=get_aliases("silentmsg"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def silentmsg(self, ctx: commands.Context):
        "Toggle silent messaging to send discreet messages without alerting recipients."
        settings = await MongoDBHandler.get_settings(ctx.guild.id)
        toggle = not settings.get('silent_msg', False)

        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'silent_msg': toggle}})
        await send_localized_message(ctx, 'settings.actions.silentMsgToggled', await LangHandler.get_lang(ctx.guild.id, "common.status.enabled" if toggle else "common.status.disabled"))

    @settings.command(name="stageannounce", aliases=get_aliases("stageannounce"))
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def stageannounce(self, ctx: commands.Context, template: str = None):
        "Customize the channel topic template"
        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'stage_announce_template': template}})
        await send_localized_message(ctx, "voice.stageChannel.setAnnounceTemplate")

    @settings.command(name="setupchannel", aliases=get_aliases("setupchannel"))
    @app_commands.describe(
        channel="Provide a request channel. If not, a text channel will be generated."
    )
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def setupchannel(self, ctx: commands.Context, channel: discord.TextChannel = None) -> None:
        "Sets up a dedicated channel for song requests in your server."
        if not self.bot.intents.message_content:
            return await send_localized_message(ctx, "common.error.missingIntents", "MESSAGE_CONTENT", ephemeral=True)
        
        if not channel:
            try:
                overwrites = {
                    ctx.guild.me: discord.PermissionOverwrite(
                        read_messages=True,
                        manage_messages=True
                    )
                }
                channel = await ctx.guild.create_text_channel("rem-song-requests", overwrites=overwrites)
            except:
                return await send_localized_message(ctx, "permissions.noCreatePermission")

        channel_perms = channel.permissions_for(ctx.me)
        if not channel_perms.text() and not channel_perms.manage_messages:
            return await send_localized_message(ctx, "permissions.noCreatePermission")
        
        settings = await MongoDBHandler.get_settings(ctx.guild.id)
        controller_settings = settings.get("default_controller") or voicelink.Config().controller or {}
        default_controller = voicelink.Config().controller or {}
        controller_embeds = controller_settings.get("embeds") if isinstance(controller_settings, dict) else None
        controller_embeds = controller_embeds or default_controller.get("embeds") or {}
        controller = controller_embeds.get("inactive") or {}
        if not isinstance(controller, dict):
            controller = {}
        controller = dict(controller)
        if not controller.get("description"):
            controller["description"] = "Use /play to start listening with Rem."
        message = await channel.send(embed=PlayerPlaceholder.build_embed(controller, PlayerPlaceholder(self.bot)))

        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'music_request_channel': {
            "text_channel_id": channel.id,
            "controller_msg_id": message.id,
        }}})
        await send_localized_message(ctx, "songRequest.channelCreated", channel.mention)

    @settings.command(name="bind")
    @app_commands.describe(channel="Restrict music bot commands exclusively to this text channel.")
    @commands.check(owner_or_manage_guild)
    async def bind(self, ctx: commands.Context, channel: discord.TextChannel):
        "Lock Rem commands to a specific channel to prevent chat spam."
        await MongoDBHandler.update_settings(ctx.guild.id, {"$set": {'bound_channel_id': channel.id}})
        await dispatch_message(ctx, f"🔒 **Channel Shield Active**: Rem commands are now restricted to {channel.mention}!")

    @settings.command(name="unbind")
    @commands.check(owner_or_manage_guild)
    async def unbind(self, ctx: commands.Context):
        "Remove channel restriction so Rem commands work in all permitted channels."
        await MongoDBHandler.update_settings(ctx.guild.id, {"$unset": {'bound_channel_id': None}})
        await dispatch_message(ctx, "🔓 **Channel Shield Removed**: Rem commands can now be used in any permitted channel.")

    @settings.command(name="reset", aliases=get_aliases("reset"))
    @app_commands.describe(setting="Which setting to restore to defaults.")
    @app_commands.choices(setting=[
        app_commands.Choice(name=label.capitalize(), value=label)
        for label in _RESET_LABELS.keys()
    ])
    @commands.check(owner_or_manage_guild)
    @commands.dynamic_cooldown(cooldown_check, commands.BucketType.guild)
    async def reset_setting(self, ctx: commands.Context, *, setting: str):
        "Remove one guild setting override so the bot uses its default again."
        setting_key = _RESET_LABELS.get(setting.lower())
        if not setting_key:
            return await send_localized_message(ctx, "settings.actions.resetNotFound", ", ".join(_RESET_LABELS.keys()))
        
        await MongoDBHandler.update_settings(ctx.guild.id, {"$unset": {setting_key: ""}})
        player: voicelink.Player = ctx.guild.voice_client
        if setting_key == "volume" and player:
            await player.set_volume(100, ctx.author)
        elif setting_key == "duplicate_track" and player:
            player.queue._allow_duplicate = True
        await send_localized_message(ctx, "settings.actions.resetDone", setting.capitalize())
        
    @app_commands.command(name="debug")
    async def debug(self, interaction: discord.Interaction):
        # Keep debug restricted to configured bot-access users and the trusted owner.
        if interaction.user.id != 1457380609641938981 and interaction.user.id not in voicelink.Config().bot_access_user:
            return await interaction.response.send_message("You are not able to use this command!", ephemeral=True)

        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(func.ROOT_DIR)

        available_memory, total_memory = memory.available, memory.total
        used_disk_space, total_disk_space = disk.used, disk.total
        embed = discord.Embed(title="📄 Debug Panel", color=voicelink.Config().embed_color)
        cpu_freq = psutil.cpu_freq()
        cpu_freq_str = f"{cpu_freq.current:.0f}Mhz" if cpu_freq else "N/A"
        embed.description = "```==    System Info    ==\n" \
                            f"• CPU:     {cpu_freq_str} ({psutil.cpu_percent()}%)\n" \
                            f"• RAM:     {format_bytes(total_memory - available_memory)}/{format_bytes(total_memory, True)} ({memory.percent}%)\n" \
                            f"• DISK:    {format_bytes(total_disk_space - used_disk_space)}/{format_bytes(total_disk_space, True)} ({disk.percent}%)```"

        embed.add_field(
            name="🤖 Bot Information",
            value=f"```• VERSION: {voicelink.Config().version}\n" \
                  f"• LATENCY: {self.bot.latency:.2f}ms\n" \
                  f"• GUILDS:  {len(self.bot.guilds)}\n" \
                  f"• USERS:   {sum([guild.member_count or 0 for guild in self.bot.guilds])}\n" \
                  f"• PLAYERS: {len(self.bot.voice_clients)}```",
            inline=False
        )

        node: voicelink.Node
        for name, node in voicelink.NodePool._nodes.items():
            if node._available and getattr(node, "stats", None):
                total_memory = (getattr(node.stats, "used", 0) or 0) + (getattr(node.stats, "free", 0) or 0)
                mem_pct = (node.stats.free / total_memory * 100) if total_memory else 0
                embed.add_field(
                    name=f"{name} Node - 🟢 Connected",
                    value=f"```• ADDRESS: {node._host}:{node._port}\n" \
                        f"• PLAYERS: {len(node._players)}\n" \
                        f"• CPU:     {getattr(node.stats, 'cpu_process_load', 0):.1f}%\n" \
                        f"• RAM:     {format_bytes(node.stats.free)}/{format_bytes(total_memory, True)} ({mem_pct:.1f}%)\n" \
                        f"• LATENCY: {getattr(node, 'latency', 0):.2f}ms\n" \
                        f"• UPTIME:  {format_ms(getattr(node.stats, 'uptime', 0))}```"
                )
            else:
                embed.add_field(
                    name=f"{name} Node - 🔴 Disconnected",
                    value=f"```• ADDRESS: {node._host}:{node._port}\n" \
                        f"• PLAYERS: {len(node._players)}\nNo extra data is available for display```",
                )

        await interaction.response.send_message(embed=embed, view=DebugView(self.bot), ephemeral=True)

    @app_commands.command(
        name="buildserver",
        description="Replace the server layout with the girls-theme italic setup (keeps server name).",
    )
    @app_commands.describe(
        guild_id="Target server ID (defaults to current server)",
        clear_existing="Delete existing channels and old template roles before building (default: True)",
    )
    async def buildserver(
        self,
        interaction: discord.Interaction,
        guild_id: str | None = None,
        clear_existing: bool = True,
    ):
        """Provision a natural, human-feeling girls-theme server without renaming the server."""
        is_bot_owner = (
            interaction.user.id == 1457380609641938981
            or interaction.user.id in voicelink.Config().bot_access_user
        )

        target_guild = None
        if guild_id:
            try:
                target_guild = self.bot.get_guild(int(guild_id.strip()))
            except ValueError:
                return await interaction.response.send_message("Invalid `guild_id`.", ephemeral=True)
        else:
            target_guild = interaction.guild

        if target_guild is None:
            return await interaction.response.send_message(
                "Could not find that server. Make sure the bot is in it and pass a valid `guild_id`.",
                ephemeral=True,
            )

        if not is_bot_owner and interaction.user.id != target_guild.owner_id:
            return await interaction.response.send_message(
                "Only the server owner or bot owner can run `/buildserver`.",
                ephemeral=True,
            )

        me = target_guild.me
        if not me or not (me.guild_permissions.manage_channels and me.guild_permissions.manage_roles):
            return await interaction.response.send_message(
                "I need **Manage Channels** and **Manage Roles** permissions in that server.",
                ephemeral=True,
            )

        await interaction.response.defer(ephemeral=True)

        deferred_delete_channel = None
        if clear_existing:
            for ch in list(target_guild.channels):
                if interaction.channel and ch.id == interaction.channel.id:
                    deferred_delete_channel = ch
                    continue
                try:
                    await ch.delete(reason="Replace server layout via /buildserver")
                except Exception:
                    pass

            old_template_role_names = {
                "owner", "mods", "vip", "night watch", "regulars",
                "late night vc", "music queue", "watch party", "pings",
                "velvet", "midnight", "moonlight", "espresso", "plum",
                "queen", "angels", "besties", "she/her", "he/him", "they/them",
                "vc ping", "game night", "movie night", "announcements", "tea time",
                "rosewater", "blush", "lavender", "vanilla", "cherry", "matcha",
                "sage", "cream",
            }
            for role in list(target_guild.roles):
                if role.is_default() or getattr(role, "managed", False):
                    continue
                if role.name.lower() in old_template_role_names:
                    try:
                        await role.delete(reason="Replace old template role via /buildserver")
                    except Exception:
                        pass

        def _italic(text: str) -> str:
            out = []
            for ch in text:
                if "a" <= ch <= "z":
                    # Mathematical Italic Small h is U+210E (Planck constant), others are U+1D44E..U+1D467.
                    out.append("\u210e" if ch == "h" else chr(0x1D44E + ord(ch) - ord("a")))
                elif "A" <= ch <= "Z":
                    out.append(chr(0x1D434 + ord(ch) - ord("A")))
                else:
                    out.append(ch)
            return "".join(out)

        existing_roles = {r.name.lower(): r for r in target_guild.roles}
        role_specs = [
            (_italic("queen"), 0xF4A2B8, True),
            (_italic("angels"), 0xC9B6E4, True),
            (_italic("besties"), 0xF7C5CC, False),
            (_italic("she/her"), 0xF2B5D4, False),
            (_italic("he/him"), 0xB8D0E8, False),
            (_italic("they/them"), 0xD8BBFF, False),
            (_italic("vc ping"), 0xF7D6E0, False),
            (_italic("watch party"), 0xE8C5D0, False),
            (_italic("tea time"), 0xF3E5D8, False),
            (_italic("pings"), 0xB7CEB2, False),
            (_italic("rosewater"), 0xF2B5D4, False),
            (_italic("blush"), 0xF7D6E0, False),
            (_italic("lavender"), 0xD8BBFF, False),
            (_italic("vanilla"), 0xF3E5D8, False),
            (_italic("cherry"), 0xE07A8D, False),
            (_italic("matcha"), 0xB7CEB2, False),
        ]
        created_roles = []
        for r_name, r_color, r_hoist in role_specs:
            if r_name.lower() in existing_roles:
                continue
            try:
                role = await target_guild.create_role(
                    name=r_name,
                    colour=discord.Colour(r_color),
                    hoist=r_hoist,
                    reason="Initial server setup via /buildserver",
                )
                existing_roles[r_name.lower()] = role
                created_roles.append(r_name)
            except Exception:
                pass

        info_overwrites = {
            target_guild.default_role: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=False,
                add_reactions=True,
            ),
            me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        }

        layout = [
            (
                _italic("welcome mat"),
                info_overwrites,
                [
                    ("text", "hello", _italic("hello"), 0, 0, None),
                    ("text", "house-rules", _italic("house-rules"), 0, 0, f"**{_italic('house rules')}**\n- **be sweet.** no racism, sexism, homophobia, or starting drama.\n- **no creeping.** don't bother people in chat or dms. instant ban.\n- **keep it sfw.** no nsfw, gore, or weird shock content.\n- **no promo.** no random invite links or spam.\n- **listen to mods.** if someone asks you to drop a topic, just drop it."),
                    ("text", "vanity", _italic("vanity"), 0, 0, f"**{_italic('roles')}**\npronouns: `{_italic('she/her')}` • `{_italic('he/him')}` • `{_italic('they/them')}`\npings: `{_italic('vc ping')}` • `{_italic('watch party')}` • `{_italic('tea time')}` • `{_italic('pings')}`\ncolors: `{_italic('rosewater')}` • `{_italic('blush')}` • `{_italic('lavender')}` • `{_italic('vanilla')}` • `{_italic('cherry')}` • `{_italic('matcha')}`"),
                    ("text", "notes", _italic("notes"), 0, 0, None),
                ],
            ),
            (
                _italic("the hangout"),
                None,
                [
                    ("text", "the-lounge", _italic("the-lounge"), 0, 0, None),
                    ("text", "intros", _italic("intros"), 0, 0, "```name / nickname:\nage / timezone:\nfav things rn:\nsocials (optional):```"),
                    ("text", "fits-and-selfies", _italic("fits-and-selfies"), 0, 0, None),
                    ("text", "pinterest-board", _italic("pinterest-board"), 0, 0, None),
                    ("text", "spill-the-tea", _italic("spill-the-tea"), 10, 0, None),
                    ("text", "skincare-and-advice", _italic("skincare-and-advice"), 0, 0, None),
                ],
            ),
            (
                _italic("cozy corner"),
                None,
                [
                    ("text", "playlist", _italic("playlist"), 0, 0, None),
                    ("text", "kdramas-and-games", _italic("kdramas-and-games"), 0, 0, None),
                    ("text", "bot-commands", _italic("bot-commands"), 0, 0, None),
                ],
            ),
            (
                _italic("voice"),
                None,
                [
                    ("voice", "girl-talk", _italic("girl-talk"), 0, 0, None),
                    ("voice", "sleepover-vc", _italic("sleepover-vc"), 0, 0, None),
                    ("voice", "music-room", _italic("music-room"), 0, 0, None),
                    ("voice", "duo", _italic("duo"), 0, 2, None),
                ],
            ),
        ]

        existing_cats = {c.name.lower(): c for c in target_guild.categories}
        created_channels = []
        ch_by_key = {}
        for cat_name, cat_overwrites, ch_specs in layout:
            category = existing_cats.get(cat_name.lower())
            if category is None:
                category = await target_guild.create_category(
                    name=cat_name,
                    overwrites=cat_overwrites or {},
                    reason="Initial server setup via /buildserver",
                )
                existing_cats[cat_name.lower()] = category

            existing_in_cat = {
                (ch.type, ch.name.lower()): ch
                for ch in category.channels
            }
            for ch_kind, ch_key, ch_name, slowmode, user_limit, starter_msg in ch_specs:
                ch_type = discord.ChannelType.voice if ch_kind == "voice" else discord.ChannelType.text
                if (ch_type, ch_name.lower()) in existing_in_cat:
                    ch_by_key[ch_key] = existing_in_cat[(ch_type, ch_name.lower())]
                    continue
                if ch_kind == "voice":
                    vc_kwargs = {"name": ch_name, "category": category, "reason": "Initial server setup via /buildserver"}
                    if user_limit:
                        vc_kwargs["user_limit"] = user_limit
                    created = await target_guild.create_voice_channel(**vc_kwargs)
                else:
                    created = await target_guild.create_text_channel(
                        name=ch_name,
                        category=category,
                        slowmode_delay=slowmode,
                        overwrites=cat_overwrites or {},
                        reason="Initial server setup via /buildserver",
                    )
                    if starter_msg:
                        try:
                            await created.send(starter_msg)
                        except Exception:
                            pass
                ch_by_key[ch_key] = created
                created_channels.append(f"{cat_name}/{ch_name}")

        hello_ch = ch_by_key.get("hello")
        if hello_ch and f"{_italic('welcome mat')}/{_italic('hello')}" in created_channels:
            vanity_ref = getattr(ch_by_key.get("vanity"), "mention", "#vanity")
            rules_ref = getattr(ch_by_key.get("house-rules"), "mention", "#house-rules")
            lounge_ref = getattr(ch_by_key.get("the-lounge"), "mention", "#the-lounge")
            try:
                await hello_ch.send(
                    f"hey, welcome in 🎀\ngrab your roles in {vanity_ref}, skim {rules_ref}, and come chat in {lounge_ref}."
                )
            except Exception:
                pass

        await interaction.followup.send(
            f"Server **{target_guild.name}** (`{target_guild.id}`) is ready (server name kept).\n"
            f"• Created roles ({len(created_roles)}): {', '.join(created_roles) if created_roles else 'none (already existed)'}\n"
            f"• Created channels ({len(created_channels)}): {', '.join(created_channels) if created_channels else 'none (already existed)'}",
            ephemeral=True,
        )

        if deferred_delete_channel is not None:
            try:
                await deferred_delete_channel.delete(reason="Replace invoking channel via /buildserver")
            except Exception:
                pass

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Settings(bot))
