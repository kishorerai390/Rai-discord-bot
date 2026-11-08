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

import asyncio
import discord
import sys
import os

# Render HTTP endpoints are served by RaiCommunityOSServer in setup_hook.
_IMMEDIATE_SERVER = None

import aiohttp
import update
import logging
import function as func

from discord.ext import commands
from logging.handlers import TimedRotatingFileHandler
from voicelink import Config, LangHandler, MongoDBHandler, IPCClient, VoicelinkException
from voicelink.utils import dispatch_message

class Translator(discord.app_commands.Translator):
    MISSING_TRANSLATOR: dict[str, list[str]] = {}

    async def load(self):
        func.logger.info("Loaded Translator")
        
    async def unload(self):
        func.logger.info("Unload Translator")
        
    async def translate(
        self,
        string: discord.app_commands.locale_str,
        locale: discord.Locale,
        context: discord.app_commands.TranslationContext
    ) -> str | None:
        locale_key = str(locale).upper()
        local_translations = LangHandler._local_langs.get(locale_key)
        if not local_translations:
            return None

        translated_text = local_translations.get(string.message)
        if translated_text is not None:
            return translated_text

        missing = self.MISSING_TRANSLATOR.setdefault(locale_key, [])
        if string.message not in missing:
            missing.append(string.message)

        return None

class Rem(commands.Bot):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.ipc_client: IPCClient

    async def on_message(self, message: discord.Message, /) -> None:
        # Ignore messages from bots or DMs
        if message.author.bot or not message.guild:
            return False

        # Check if the bot is directly mentioned
        if message.content.strip() == self.user.mention and not message.mention_everyone:
            prefix = await self.command_prefix(self, message)
            if not prefix:
                return await message.channel.send("I don't have a bot prefix set.")
            return await message.channel.send(f"My prefix is `{prefix}`")

        # Fetch guild settings and check if the mesage is in the music request channel
        try:
            settings = await MongoDBHandler.get_settings(message.guild.id)
            if settings and (request_channel := settings.get("music_request_channel")):
                if message.channel.id == request_channel.get("text_channel_id"):
                    ctx = await self.get_context(message)    
                    try:
                        if not ctx.prefix:
                            cmd = self.get_command("play")
                            if message.content:
                                await cmd(ctx, query=message.content)

                            elif message.attachments:
                                for attachment in message.attachments:
                                    await cmd(ctx, query=attachment.url)

                    except Exception as e:
                        await dispatch_message(ctx, str(e), ephemeral=True)

                    finally:
                        try:
                            await message.delete()
                        except Exception:
                            pass
        except Exception as e:
            func.logger.debug(f"Request channel check error in guild {message.guild.id}: {e}")

        await self.process_commands(message)

    async def setup_hook(self) -> None:
        # Connecting to MongoDB
        await MongoDBHandler.init(bot_config.mongodb_url, bot_config.mongodb_name)

        # Set translator
        await self.tree.set_translator(Translator())

        # Loading all the module in `cogs` folder
        for module in os.listdir(func.ROOT_DIR + '/cogs'):
            if module.endswith('.py'):
                try:
                    await self.load_extension(f"cogs.{module[:-3]}")
                    func.logger.info(f"Loaded {module[:-3]}")
                except Exception as e:
                    func.logger.error(f"Something went wrong while loading {module[:-3]} cog.", exc_info=e)

        self.ipc_client: IPCClient = IPCClient(self, **bot_config.ipc_client)
        if bot_config.ipc_client.get("enable", False):
            try:
                await self.ipc_client.connect()
            except Exception as e:
                func.logger.error(f"Cannot connected to dashboard! - Reason: {e}")

        # Synchronize slash commands with Discord
        try:
            await self.tree.sync()
            func.logger.info("Successfully synced application commands with Discord.")
        except Exception as e:
            func.logger.warning(f"Could not sync application commands: {e}")

        # Connect and launch Rai Community OS Web Platform (Frontend, Backend, and Bot bridge)
        global _IMMEDIATE_SERVER
        if _IMMEDIATE_SERVER:
            try:
                _IMMEDIATE_SERVER.shutdown()
                _IMMEDIATE_SERVER.server_close()
                func.logger.info("[HEALTH] Immediate startup HTTP server released for Rai Community OS handoff.")
            except Exception as e:
                func.logger.debug(f"[HEALTH] Temporary server shutdown notice: {e}")
            _IMMEDIATE_SERVER = None

        web_port = int(os.getenv("PORT", "8080"))
        try:
            from web.server import RaiCommunityOSServer
            self.web_server = RaiCommunityOSServer(bot=self, db=getattr(self, "app_db", None), port=web_port)
            await self.web_server.start()
            self.app_db = getattr(self.web_server, "db", None)
            func.logger.info(f"✦ Rai Community OS Platform & Music Web connected and online on port {web_port} ✦")
        except Exception as e:
            func.logger.error(f"Failed to start Rai Community OS Web Server on port {web_port}: {e}", exc_info=True)

    async def close(self):
        if hasattr(self, "web_server") and self.web_server:
            try:
                await self.web_server.stop()
            except Exception:
                pass
        await super().close()

    async def on_ready(self):
        func.logger.info("------------------")
        func.logger.info(f"Logging As {self.user}")
        func.logger.info(f"Bot ID: {self.user.id}")
        func.logger.info("------------------")
        func.logger.info(f"Rem Engine Version: {update.__version__}")
        func.logger.info(f"Discord Version: {discord.__version__}")
        func.logger.info(f"Python Version: {sys.version}")
        func.logger.info("------------------")

        bot_config.client_id = self.user.id
        LangHandler._local_langs.clear()
        asyncio.create_task(self._sync_profile_assets())

    async def _sync_profile_assets(self):
        try:
            avatar_path = Path("public/rem_avatar_static.png") if Path("public/rem_avatar_static.png").exists() else Path("public/rem_avatar_square.png")
            banner_path = Path("public/musicmaid_banner.jpg")
            kwargs = {}
            if avatar_path.exists():
                kwargs["avatar"] = avatar_path.read_bytes()
            if banner_path.exists():
                kwargs["banner"] = banner_path.read_bytes()
            if kwargs:
                await self.user.edit(**kwargs)
                func.logger.info("[PROFILE] Discord bot avatar & banner synchronized with latest 4K assets.")
        except Exception as e:
            func.logger.debug(f"[PROFILE] Profile auto-sync notice: {e}")

    async def on_command_error(self, ctx: commands.Context, exception, /) -> None:
        error = getattr(exception, 'original', exception)
        if ctx.interaction:
            error = getattr(error, 'original', error)

        if isinstance(error, (commands.CommandNotFound, aiohttp.client_exceptions.ClientOSError, discord.errors.NotFound)):
            return

        elif isinstance(error, (commands.CommandOnCooldown, commands.MissingPermissions, commands.RangeError, commands.BadArgument)):
            pass

        elif isinstance(error, (commands.MissingRequiredArgument, commands.MissingRequiredAttachment)):
            command = f"{ctx.prefix}" + (f"{ctx.command.parent.qualified_name} " if ctx.command.parent else "") + f"{ctx.command.name} {ctx.command.signature}"
            position = command.find(f"<{ctx.current_parameter.name}>") + 1
            description = f"**Correct Usage:**\n```{command}\n" + " " * position + "^" * len(ctx.current_parameter.name) + "```\n"
            if ctx.command.aliases:
                description += f"**Aliases:**\n`{', '.join([f'{ctx.prefix}{alias}' for alias in ctx.command.aliases])}`\n\n"
            description += f"**Description:**\n{ctx.command.help}\n\u200b"

            embed = discord.Embed(description=description, color=bot_config.embed_color)
            embed.set_footer(icon_url=ctx.me.display_avatar.url, text=f"More Help: {bot_config.invite_link}")
            return await ctx.reply(embed=embed)

        elif not issubclass(error.__class__, VoicelinkException):
            func.logger.error(f"An unexpected error occurred in the {ctx.command.name} command on the {ctx.guild.name}({ctx.guild.id}).", exc_info=exception)
            error = f"⚠️ {error}"

        err_str = str(error)
        if "no nodes available" in err_str.lower() or "no audio streaming nodes" in err_str.lower():
            error = "⚠️ **Audio node cluster is connecting.** Handshaking with audio stream nodes, please run `/play` again in 5 seconds!"
        elif "502" in err_str or "openresty" in err_str or "<html" in err_str.lower():
            error = "⚠️ The audio server is temporarily reconnecting. Please run `/play` again in a few moments."

        try:
            if ctx.interaction:
                if ctx.interaction.response.is_done():
                    return await ctx.interaction.followup.send(error, ephemeral=True)
                else:
                    return await ctx.interaction.response.send_message(error, ephemeral=True)
            return await ctx.reply(error, ephemeral=True)
        except Exception as dispatch_err:
            func.logger.debug(f"Error dispatching command error response: {dispatch_err}")

# Backward compatibility alias
MusicMaid = Rem

class CommandCheck(discord.app_commands.CommandTree):
    async def interaction_check(self, interaction: discord.Interaction, /) -> bool:
        if interaction.type == discord.InteractionType.application_command:
            if not interaction.guild:
                await interaction.response.send_message("This command can only be used in guilds!")
                return False

            channel_perm = interaction.channel.permissions_for(interaction.guild.me)
            if not channel_perm.read_messages or not channel_perm.send_messages:
                await interaction.response.send_message("I don't have permission to read or send messages in this channel.", ephemeral=True)
                return False

            # Channel Shield / Bound Channel enforcement
            try:
                settings = await MongoDBHandler.get_settings(interaction.guild.id)
                bound_id = settings.get("bound_channel_id")
                if bound_id and interaction.channel_id != bound_id:
                    # Always allow /settings commands so admins can unbind or manage
                    cmd_name = interaction.command.qualified_name if interaction.command else ""
                    if "settings" not in cmd_name:
                        await interaction.response.send_message(
                            f"🔒 Rem commands are locked to <#{bound_id}>! Please run your command there.",
                            ephemeral=True
                        )
                        return False
            except Exception:
                pass
            
        return True

async def get_prefix(bot: commands.Bot, message: discord.Message) -> str:
    if not getattr(message, "guild", None):
        return getattr(bot_config, "bot_prefix", "!")
    try:
        settings = await MongoDBHandler.get_settings(message.guild.id)
        prefix = settings.get("prefix", bot_config.bot_prefix)
        return prefix if prefix is not None else getattr(bot_config, "bot_prefix", "!")
    except Exception:
        return getattr(bot_config, "bot_prefix", "!")

# Loading settings and logger
bot_config = Config(func.open_json("settings.json"))
Lang_handler = LangHandler.init()

LOG_SETTINGS = bot_config.logging
if (LOG_FILE := LOG_SETTINGS.get("file", {})).get("enable", True):
    log_path = os.path.abspath(LOG_FILE.get("path", "./logs"))
    if not os.path.exists(log_path):
        os.makedirs(log_path)

    file_handler = TimedRotatingFileHandler(filename=f'{log_path}/rem.log', encoding="utf-8", backupCount=LOG_SETTINGS.get("max_history", 30), when="d")
    file_handler.namer = lambda name: name.replace(".log", "") + ".log"
    file_handler.setFormatter(logging.Formatter('{asctime} [{levelname:<8}] {name}: {message}', '%Y-%m-%d %H:%M:%S', style='{'))
    logging.getLogger().addHandler(file_handler)

for log_name, log_level in LOG_SETTINGS.get("level", {}).items():
    _logger = logging.getLogger(log_name)
    _logger.setLevel(log_level)

# Setup the bot object
intents = discord.Intents.default()
intents.message_content = False if bot_config.bot_prefix is None else True
intents.members = bot_config.ipc_client.get("enable", False)
intents.voice_states = True
intents.presences = False

bot = Rem(
    command_prefix=get_prefix,
    help_command=None,
    tree_cls=CommandCheck,
    chunk_guilds_at_startup=False,
    activity=discord.Activity(type=discord.ActivityType.listening, name="Starting..."),
    case_insensitive=True,
    intents=intents
)

def check_lavalink_running(timeout=2) -> bool:
    import urllib.request, urllib.error
    req = urllib.request.Request("http://127.0.0.1:2333/v4/info", headers={"Authorization": "youshallnotpass"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status in (200, 401)
    except urllib.error.HTTPError as e:
        return e.code in (200, 401)
    except Exception:
        return False

def ensure_lavalink():
    if check_lavalink_running(timeout=2):
        func.logger.info("Lavalink is already running and responding on 127.0.0.1:2333.")
        return

    func.logger.info("Lavalink not detected on 127.0.0.1:2333. Preparing Lavalink...")
    import subprocess, shutil, tarfile, time, urllib.request

    lavalink_dir = os.path.join(func.ROOT_DIR, "lavalink")
    os.makedirs(lavalink_dir, exist_ok=True)
    jar_path = os.path.join(lavalink_dir, "Lavalink.jar")

    if not os.path.exists(jar_path):
        func.logger.info("Downloading Lavalink.jar v4.2.2...")
        try:
            urllib.request.urlretrieve(
                "https://github.com/lavalink-devs/Lavalink/releases/download/4.2.2/Lavalink.jar",
                jar_path
            )
            func.logger.info("Downloaded Lavalink.jar successfully.")
        except Exception as e:
            func.logger.error(f"Failed to download Lavalink.jar: {e}")

    java_cmd = shutil.which("java")
    jre_bin_java = os.path.join(func.ROOT_DIR, "jre", "bin", "java")
    if os.path.exists(jre_bin_java):
        try:
            os.chmod(jre_bin_java, 0o755)
        except Exception:
            pass
        java_cmd = jre_bin_java
    elif not java_cmd and sys.platform != "win32":
        func.logger.info("Downloading portable Temurin JRE 21...")
        jre_tar = os.path.join(func.ROOT_DIR, "jre.tar.gz")
        try:
            urllib.request.urlretrieve(
                "https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.6%2B7/OpenJDK21U-jre_x64_linux_hotspot_21.0.6_7.tar.gz",
                jre_tar
            )
            jre_dir = os.path.join(func.ROOT_DIR, "jre")
            os.makedirs(jre_dir, exist_ok=True)
            with tarfile.open(jre_tar, "r:gz") as tar:
                for member in tar.getmembers():
                    parts = member.name.split("/", 1)
                    if len(parts) > 1 and parts[1]:
                        member.name = parts[1]
                        tar.extract(member, path=jre_dir)
            if os.path.exists(jre_tar):
                os.remove(jre_tar)
            if os.path.exists(jre_bin_java):
                os.chmod(jre_bin_java, 0o755)
                java_cmd = jre_bin_java
                func.logger.info("Installed portable JRE 21.")
        except Exception as e:
            func.logger.error(f"Failed to install portable JRE: {e}")

    if java_cmd and os.path.exists(jar_path):
        func.logger.info(f"Starting Lavalink process using {java_cmd}...")
        try:
            subprocess.Popen([java_cmd, "-Xmx128m", "-Xms64m", "-jar", "Lavalink.jar"], cwd=lavalink_dir)
            for _ in range(45):
                if check_lavalink_running(timeout=1):
                    func.logger.info("Lavalink started and ready!")
                    break
                time.sleep(1)
        except Exception as e:
            func.logger.error(f"Failed to spawn Lavalink: {e}")

if __name__ == "__main__":
    ensure_lavalink()
    update.check_version(with_msg=True)
    token = bot_config.token or func.resolve_token()
    if not token:
        print(f"[ERROR] No Discord bot token found! Checked MUSIC_BOT_TOKEN, DISCORD_TOKEN, TOKEN. Env keys: {[k for k in os.environ.keys() if 'TOKEN' in k]}")
    bot.run(token, root_logger=True)
