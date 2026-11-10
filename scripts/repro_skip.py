# f:/Bot-Staging/scripts/repro_skip.py
import asyncio, os
import discord
from discord.ext import commands
import sys, os
sys.path.append('f:/Bot-Staging')
import voicelink
import function as func  # logging helper used elsewhere in the project

# ----------------------------------------------------------------------
# CONFIG – uses the exact voice channel you provided.
BOT_TOKEN = os.getenv("MUSIC_BOT_TOKEN")
# Try to get a guild ID – use the first guild the bot is in if none provided
    if os.getenv("TEST_GUILD_ID") and os.getenv("TEST_GUILD_ID").isdigit():
        TEST_GUILD_ID = int(os.getenv("TEST_GUILD_ID"))
    else:
        # Will be set after the bot logs in (bot.guilds will be populated)
        TEST_GUILD_ID = None
TARGET_VOICE_CHANNEL_ID = 1561669869102047233
# ----------------------------------------------------------------------

bot = commands.Bot(command_prefix="!", intents=discord.Intents.all())

@bot.event
async def on_ready():
    print("✅ Bot ready – starting reproduction")
    channel = await bot.fetch_channel(TARGET_VOICE_CHANNEL_ID)
    if not isinstance(channel, discord.VoiceChannel):
        print(f"⚠️ Channel {TARGET_VOICE_CHANNEL_ID} not a voice channel – aborting")
        await bot.close()
        return
    guild = channel.guild
    if not guild:
        print("⚠️ No test guild configured – aborting")
        await bot.close()
        return
    voice_channel = guild.get_channel(TARGET_VOICE_CHANNEL_ID)
    if not isinstance(voice_channel, discord.VoiceChannel):
        print(f"⚠️ Channel {TARGET_VOICE_CHANNEL_ID} not a voice channel – aborting")
        await bot.close()
        return
    # Connect and create a Voicelink player.
    player = await voicelink.connect_channel(bot, voice_channel)
    # Queue two short YouTube searches that resolve quickly.
    tracks = await player.get_tracks("ytsearch:lofi hip hop", requester=bot.user)
    await player.queue.put(tracks[0])
    await player.queue.put(tracks[1])
    # Start the first track.
    await player.do_next()
    print("[repro] Started first track – waiting 3 s")
    await asyncio.sleep(3)
    # Issue a manual skip – same code path as the /skip command.
    print("[repro] Performing manual skip")
    await player.skip()
    # Give the bot time to attempt to play the second track.
    await asyncio.sleep(5)
    # Shut down.
    await bot.close()

bot.run(BOT_TOKEN)
