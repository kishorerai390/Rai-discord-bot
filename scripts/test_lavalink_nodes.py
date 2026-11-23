import json
import urllib.request
import urllib.parse
import ssl

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE

with open('settings.json') as f:
    settings = json.load(f)

nodes = settings.get('nodes', {})
print(f"Testing {len(nodes)} nodes from settings.json...\n")

query = 'ytsearch:KALYANI ARJN'
encoded_query = urllib.parse.quote(query)

for name, node in nodes.items():
    host = node['host']
    port = node['port']
    password = node['password']
    secure = node.get('secure', False)
    scheme = 'https' if secure else 'http'
    
    # 1. Info / version
    info_url = f'{scheme}://{host}:{port}/v4/info'
    req_info = urllib.request.Request(info_url, headers={'Authorization': password})
    try:
        with urllib.request.urlopen(req_info, timeout=5, context=ctx) as resp:
            info_data = json.loads(resp.read().decode())
            plugins = [p.get('name') for p in info_data.get('plugins', [])]
            source_managers = info_data.get('sourceManagers', [])
            print(f"[{name}] ONLINE (Lavalink v{info_data.get('version', {}).get('semver', 'unknown')})")
            print(f"   Source Managers: {source_managers}")
            print(f"   Plugins: {plugins}")
    except Exception as e:
        print(f"[{name}] INFO FAILED: {e}")
        continue

    # 2. Loadtracks
    track_url = f'{scheme}://{host}:{port}/v4/loadtracks?identifier={encoded_query}'
    req_track = urllib.request.Request(track_url, headers={'Authorization': password})
    try:
        with urllib.request.urlopen(req_track, timeout=10, context=ctx) as resp:
            track_data = json.loads(resp.read().decode())
            load_type = track_data.get('loadType')
            data_content = track_data.get('data')
            count = len(data_content) if isinstance(data_content, list) else 1 if isinstance(data_content, dict) else 0
            print(f"   Loadtracks: loadType={load_type}, count={count}")
            if load_type == 'error':
                print(f"   Loadtracks Error Details: {data_content}")
            elif load_type == 'empty':
                print(f"   Loadtracks returned EMPTY result")
    except Exception as e:
        print(f"   LOADTRACKS FAILED: {e}")
    print()
