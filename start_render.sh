#!/bin/bash
set -e

echo "=== Starting Rem (Your Anime Music Companion) on Render ==="

# 1. Update settings.json from environment variables or defaults
python -c "
import json, os, sys

settings_path = 'settings.json'
try:
    with open(settings_path, 'r', encoding='utf-8') as f:
        s = json.load(f)
except Exception:
    s = {}

s['token'] = os.getenv('MUSIC_BOT_TOKEN') or os.getenv('DISCORD_TOKEN') or os.getenv('TOKEN') or s.get('token', '')
s['client_id'] = int(os.getenv('DISCORD_CLIENT_ID') or os.getenv('CLIENT_ID') or s.get('client_id') or 1556676516274905218)
mongo_url = os.getenv('MONGODB_URL') or s.get('mongodb_url', '')
if not mongo_url:
    print("[ERROR] MONGODB_URL environment variable is required and not configured.", file=sys.stderr)
    sys.exit(1)
s['mongodb_url'] = mongo_url
s['mongodb_name'] = os.getenv('MONGODB_NAME') or s.get('mongodb_name', 'MusicMaid')

s['nodes'] = {
    'SERENETIA_V4': {
        'host': 'lavalinkv4.serenetia.com',
        'port': 443,
        'password': 'https://seretia.link/discord',
        'secure': True,
        'identifier': 'SERENETIA_V4'
    },
    'RAI_PRIVATE_LAVALINK': {
        'host': 'rem-lavalink.onrender.com',
        'port': 443,
        'password': 'youshallnotpass',
        'secure': True,
        'identifier': 'RAI_PRIVATE_LAVALINK'
    }
}

# Only include LOCAL_LAVALINK if explicitly requested
if os.getenv('ENABLE_LOCAL_LAVALINK', 'false').lower() == 'true':
    s['nodes']['LOCAL_LAVALINK'] = {
        'host': '127.0.0.1',
        'port': 2333,
        'password': 'youshallnotpass',
        'secure': False,
        'identifier': 'LOCAL_LAVALINK'
    }

# Optional separately hosted private Lavalink node. Existing nodes remain configured.
private_host = os.getenv('MUSICMAID_LAVALINK_HOST', '').strip()
private_password = os.getenv('MUSICMAID_LAVALINK_PASSWORD', '').strip()
if private_host and private_password:
    # Normalize common copy/paste formats (full URL, trailing slash, host:port).
    for prefix in ('https://', 'http://', 'wss://', 'ws://'):
        if private_host.lower().startswith(prefix):
            private_host = private_host[len(prefix):]
            break
    private_host = private_host.strip().rstrip('/')
    if '/' in private_host:
        private_host = private_host.split('/', 1)[0]
    host_port_override = None
    if ':' in private_host and private_host.rsplit(':', 1)[-1].isdigit():
        private_host, host_port_override = private_host.rsplit(':', 1)
    port_raw = os.getenv('MUSICMAID_LAVALINK_PORT')
    if port_raw is None and host_port_override is not None:
        port_raw = host_port_override
    try:
        private_port = int(port_raw or '443')
    except ValueError:
        private_port = 443
    private_secure = os.getenv('MUSICMAID_LAVALINK_SECURE', 'true').lower() == 'true'
    s['nodes']['MUSICMAID_PRIVATE_LAVALINK'] = {
        'host': private_host,
        'port': private_port,
        'password': private_password,
        'secure': private_secure,
        'identifier': 'MUSICMAID_PRIVATE_LAVALINK'
    }

s['embed_color'] = '0xa855f7'
s['default_search_platform'] = 'youtubemusic'
s['activity'] = [
    {
        'type': 'listening',
        'name': '/play | Rem 🎧💜',
        'status': 'online'
    },
    {
        'type': 'listening',
        'name': 'Lossless 320kbps Opus Audio 🌸',
        'status': 'online'
    },
    {
        'type': 'playing',
        'name': 'Rem Music Activity 🚀 | /activity',
        'status': 'online'
    },
    {
        'type': 'listening',
        'name': 'Lo-Fi & Anime Beats 24/7 🌙',
        'status': 'online'
    },
    {
        'type': 'watching',
        'name': 'rai-discord-bot.onrender.com 🌐',
        'status': 'online'
    },
    {
        'type': 'listening',
        'name': 'with Rem VIP 👑 | /vip',
        'status': 'online'
    }
]

if not s.get('default_controller'):
    s['default_controller'] = {
        'embeds': {
            'active': {
                'title': {
                    'name': '🎵 Now Playing in @@channel_name@@',
                    'url': '@@track_url@@'
                },
                'description': '### [@@track_name@@](@@track_url@@)\n> 👤 **Artist:** `@@track_author@@`\n> 🎧 **Requester:** @@track_requester_mention@@\n> 🎚️ **Volume:** `@@volume@@%` • 🔁 **Loop:** `@@loop_mode@@`',
                'thumbnail': '@@track_thumbnail@@',
                'footer': {
                    'text': 'Queue: @@queue_length@@ tracks • Rem 🎧💜',
                    'icon_url': 'https://rai-discord-bot.onrender.com/public/rem_avatar_static.png'
                }
            },
            'inactive': {
                'title': {
                    'name': '💜 Rem — Your Anime Music Companion',
                    'url': 'https://rai-discord-bot.onrender.com'
                },
                'description': '### Ready for music! (•ᴗ•) 🌸\nJoin a voice channel and type `/play <song name or link>` to stream with Rem!',
                'thumbnail': 'https://rai-discord-bot.onrender.com/public/rem_avatar_static.png',
                'image': 'https://rai-discord-bot.onrender.com/public/rem_avatar_static.png',
                'footer': {
                    'text': 'Rem 🎧💜 • Your Anime Music Companion',
                    'icon_url': 'https://rai-discord-bot.onrender.com/public/rem_avatar_static.png'
                }
            }
        }
    }

if 'default_controller' in s and 'buttons' in s['default_controller']:
    del s['default_controller']['buttons']

if 'logging' not in s:
    s['logging'] = {}
if 'level' not in s['logging']:
    s['logging']['level'] = {}
s['logging']['level']['musicmaid'] = 'INFO'

with open(settings_path, 'w', encoding='utf-8') as f:
    json.dump(s, f, indent=4)
print('Configured settings.json successfully!')
"

# 2. Optionally start local Lavalink if explicitly enabled
if [ "$ENABLE_LOCAL_LAVALINK" = "true" ]; then
    mkdir -p lavalink
    if [ ! -f "lavalink/Lavalink.jar" ]; then
        echo "Downloading Lavalink v4.2.2..."
        curl -L -o lavalink/Lavalink.jar https://github.com/lavalink-devs/Lavalink/releases/download/4.2.2/Lavalink.jar
    fi

    # Determine Java executable
    JAVA_CMD="java"
    if [ -d "jre/bin" ]; then
        chmod +x jre/bin/* 2>/dev/null || true
        JAVA_CMD="$(pwd)/jre/bin/java"
    fi
    echo "Using Java: $($JAVA_CMD -version 2>&1 | head -n 1)"

    # Start Lavalink in background with capped heap
    echo "Starting Lavalink server..."
    cd lavalink
    $JAVA_CMD -Xmx192m -Xms64m -jar Lavalink.jar &
    LAVALINK_PID=$!
    cd ..

    echo "Waiting for Lavalink on port 2333..."
    for i in {1..45}; do
        if curl -s -H "Authorization: youshallnotpass" http://127.0.0.1:2333/v4/info >/dev/null 2>&1; then
            echo "Lavalink is ready! (PID: $LAVALINK_PID)"
            break
        fi
        sleep 1
    done
else
    echo "Local Lavalink disabled (running on high-performance remote cluster: NODELINK, MILLOHOST, SERENETIA)."
fi

# 5. Start MusicMaid Bot
echo "Starting MusicMaid Bot..."
exec python -u main.py
