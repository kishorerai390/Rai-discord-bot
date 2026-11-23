"""
Discord Server Layout Cloner:
Copies the complete server architecture (categories, channels, roles, and permissions)
from Source Guild (1525030316845301781) to Target Guild (1421455350330298472).

Usage:
    python scripts/clone_server_layout.py --source 1525030316845301781 --target 1421455350330298472 [--token YOUR_BOT_TOKEN] [--delete-existing]
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from typing import Any, Dict, List, Optional

import aiohttp
from dotenv import dotenv_values, load_dotenv

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

DISCORD_API_BASE = "https://discord.com/api/v10"


class DiscordCloner:
    def __init__(self, token: str, source_id: int, target_id: int, delete_existing: bool = False):
        self.token = token.strip()
        self.source_id = source_id
        self.target_id = target_id
        self.delete_existing = delete_existing
        self.headers = {
            "Authorization": f"Bot {self.token}",
            "Content-Type": "application/json",
            "User-Agent": "DiscordLayoutCloner/1.0"
        }
        self.role_map: Dict[str, str] = {}  # source_role_id -> target_role_id
        self.category_map: Dict[str, str] = {}  # source_cat_id -> target_cat_id

    async def request(self, session: aiohttp.ClientSession, method: str, endpoint: str, json_data: Any = None) -> Any:
        url = f"{DISCORD_API_BASE}{endpoint}"
        for attempt in range(6):
            async with session.request(method, url, headers=self.headers, json=json_data) as resp:
                if resp.status == 429:
                    retry_after = 1.0
                    try:
                        err_json = await resp.json()
                        retry_after = float(err_json.get("retry_after", 1.0))
                    except Exception:
                        pass
                    print(f"  [Rate Limit] Sleeping for {retry_after:.2f}s...")
                    await asyncio.sleep(retry_after + 0.1)
                    continue

                if resp.status in (200, 201, 204):
                    if resp.status == 204:
                        return None
                    return await resp.json()

                text = await resp.text()
                print(f"  [!] {method} {endpoint} -> HTTP {resp.status}: {text[:160]}")
                return None
        return None

    async def fetch_guild(self, session: aiohttp.ClientSession, guild_id: int) -> Optional[dict]:
        return await self.request(session, "GET", f"/guilds/{guild_id}")

    async def fetch_roles(self, session: aiohttp.ClientSession, guild_id: int) -> List[dict]:
        res = await self.request(session, "GET", f"/guilds/{guild_id}/roles")
        return res if isinstance(res, list) else []

    async def fetch_channels(self, session: aiohttp.ClientSession, guild_id: int) -> List[dict]:
        res = await self.request(session, "GET", f"/guilds/{guild_id}/channels")
        return res if isinstance(res, list) else []

    async def clone_roles(self, session: aiohttp.ClientSession):
        print("\n=== STEP 1: CLONING ROLES ===")
        src_roles = await self.fetch_roles(session, self.source_id)
        tgt_roles = await self.fetch_roles(session, self.target_id)

        # Map @everyone role
        src_everyone = next((r for r in src_roles if r["name"] == "@everyone"), None)
        tgt_everyone = next((r for r in tgt_roles if r["name"] == "@everyone"), None)
        if src_everyone and tgt_everyone:
            self.role_map[src_everyone["id"]] = tgt_everyone["id"]
            # Sync @everyone permissions
            await self.request(
                session, "PATCH",
                f"/guilds/{self.target_id}/roles/{tgt_everyone['id']}",
                {"permissions": src_everyone.get("permissions")}
            )

        # Existing target roles indexed by name
        tgt_roles_by_name = {r["name"].lower(): r for r in tgt_roles if r["name"] != "@everyone"}

        # Sort source roles from bottom to top (excluding @everyone and bot managed roles)
        cloneable_roles = [
            r for r in src_roles
            if r["name"] != "@everyone" and not r.get("managed", False)
        ]
        cloneable_roles.sort(key=lambda x: x.get("position", 0))

        print(f"Found {len(cloneable_roles)} cloneable roles from Source Guild.")

        for r in cloneable_roles:
            name = r["name"]
            r_id = r["id"]
            payload = {
                "name": name,
                "permissions": r.get("permissions", "0"),
                "color": r.get("color", 0),
                "hoist": r.get("hoist", False),
                "mentionable": r.get("mentionable", False)
            }

            # Check if role already exists in target
            existing = tgt_roles_by_name.get(name.lower())
            if existing:
                self.role_map[r_id] = existing["id"]
                print(f"  [Role Exists] Mapped '{name}' -> ID {existing['id']}")
            else:
                new_role = await self.request(session, "POST", f"/guilds/{self.target_id}/roles", payload)
                if new_role and "id" in new_role:
                    self.role_map[r_id] = new_role["id"]
                    print(f"  [Role Created] '{name}' (ID: {new_role['id']})")
                else:
                    print(f"  [Role Failed] Could not create '{name}'")
                await asyncio.sleep(0.35)

    def translate_overwrites(self, overwrites: List[dict]) -> List[dict]:
        """Translates role and member overwrites from source IDs to target IDs."""
        translated = []
        for ow in (overwrites or []):
            ow_type = ow.get("type")
            ow_id = str(ow.get("id"))
            allow = ow.get("allow", "0")
            deny = ow.get("deny", "0")

            if ow_type == 0:  # Role overwrite
                target_role_id = self.role_map.get(ow_id)
                if target_role_id:
                    translated.append({
                        "id": target_role_id,
                        "type": 0,
                        "allow": allow,
                        "deny": deny
                    })
            elif ow_type == 1:  # Member overwrite
                # Member IDs remain identical across guilds
                translated.append({
                    "id": ow_id,
                    "type": 1,
                    "allow": allow,
                    "deny": deny
                })
        return translated

    async def clone_categories_and_channels(self, session: aiohttp.ClientSession):
        print("\n=== STEP 2: CLONING CATEGORIES & CHANNELS ===")
        src_channels = await self.fetch_channels(session, self.source_id)
        if not src_channels:
            print("[!] Could not fetch source channels. Exiting.")
            return

        tgt_channels = await self.fetch_channels(session, self.target_id)
        print(f"Found {len(src_channels)} channels in Source Guild.")

        if self.delete_existing:
            print("\n--- Deleting existing channels in Target Guild (--delete-existing was set) ---")
            for c in tgt_channels:
                try:
                    await self.request(session, "DELETE", f"/channels/{c['id']}")
                    print(f"  Deleted existing channel: {c['name']} ({c['id']})")
                    await asyncio.sleep(0.4)
                except Exception as e:
                    print(f"  Failed to delete {c['id']}: {e}")

        # Separate categories (type 4) and child channels
        categories = [c for c in src_channels if c.get("type") == 4]
        categories.sort(key=lambda x: x.get("position", 0))

        orphan_channels = [c for c in src_channels if c.get("type") != 4 and not c.get("parent_id")]
        orphan_channels.sort(key=lambda x: x.get("position", 0))

        # 1. Clone Categories
        print(f"\nCloning {len(categories)} Categories...")
        for cat in categories:
            name = cat["name"]
            cat_id = cat["id"]
            pos = cat.get("position", 0)
            overwrites = self.translate_overwrites(cat.get("permission_overwrites", []))

            payload = {
                "name": name,
                "type": 4,
                "position": pos,
                "permission_overwrites": overwrites
            }

            created_cat = await self.request(session, "POST", f"/guilds/{self.target_id}/channels", payload)
            if created_cat and "id" in created_cat:
                self.category_map[cat_id] = created_cat["id"]
                print(f"  [+] Created Category: [{created_cat['id']}] {name}")
            else:
                print(f"  [-] Failed to create Category: {name}")
            await asyncio.sleep(0.4)

        # 2. Clone Orphan Channels (Channels not under any category)
        if orphan_channels:
            print(f"\nCloning {len(orphan_channels)} Channels without Category...")
            for ch in orphan_channels:
                await self.create_single_channel(session, ch, parent_id=None)

        # 3. Clone Child Channels for each category
        print(f"\nCloning Category Child Channels...")
        for cat in categories:
            cat_id = cat["id"]
            target_cat_id = self.category_map.get(cat_id)
            children = [c for c in src_channels if c.get("parent_id") == cat_id]
            children.sort(key=lambda x: x.get("position", 0))

            print(f"\n  Category: {cat['name']} ({len(children)} channels)")
            for ch in children:
                await self.create_single_channel(session, ch, parent_id=target_cat_id)

    async def create_single_channel(self, session: aiohttp.ClientSession, ch: dict, parent_id: Optional[str] = None):
        name = ch["name"]
        ch_type = ch.get("type", 0)
        pos = ch.get("position", 0)
        overwrites = self.translate_overwrites(ch.get("permission_overwrites", []))

        payload: Dict[str, Any] = {
            "name": name,
            "type": ch_type,
            "position": pos,
            "permission_overwrites": overwrites
        }

        if parent_id:
            payload["parent_id"] = parent_id

        # Text/Announcement channel specific properties
        if ch_type in (0, 5):
            if ch.get("topic"):
                payload["topic"] = ch["topic"]
            if ch.get("rate_limit_per_user"):
                payload["rate_limit_per_user"] = ch["rate_limit_per_user"]
            payload["nsfw"] = ch.get("nsfw", False)

        # Voice/Stage channel specific properties
        elif ch_type in (2, 13):
            if ch.get("bitrate"):
                # Max 96000 bps unless server is boosted
                payload["bitrate"] = min(96000, int(ch["bitrate"]))
            if ch.get("user_limit") is not None:
                payload["user_limit"] = int(ch["user_limit"])
            if ch.get("rtc_region"):
                payload["rtc_region"] = ch["rtc_region"]

        res = await self.request(session, "POST", f"/guilds/{self.target_id}/channels", payload)
        type_str = "Text" if ch_type == 0 else ("Voice" if ch_type == 2 else ("Announcement" if ch_type == 5 else f"Type {ch_type}"))
        if res and "id" in res:
            print(f"    [+] Created {type_str:12s}: {name} (ID: {res['id']})")
        else:
            print(f"    [-] Failed to create {type_str:12s}: {name}")
        await asyncio.sleep(0.4)

    async def run(self):
        async with aiohttp.ClientSession() as session:
            print(f"Authenticating Bot Token with Discord...")
            bot_user = await self.request(session, "GET", "/users/@me")
            if not bot_user:
                print("❌ ERROR: Bot Token is invalid or unauthorized (HTTP 401).")
                print("Please provide a valid Bot Token with --token <YOUR_TOKEN> or in your .env file.")
                return

            print(f"✓ Authenticated as: {bot_user.get('username')}#{bot_user.get('discriminator')} (ID: {bot_user.get('id')})")

            # Verify Source Guild
            src_guild = await self.fetch_guild(session, self.source_id)
            if not src_guild:
                print(f"❌ ERROR: Bot cannot access Source Guild {self.source_id}. Make sure the bot is invited to the Source Server.")
                return
            print(f"✓ Source Guild Found: '{src_guild.get('name')}' ({self.source_id})")

            # Verify Target Guild
            tgt_guild = await self.fetch_guild(session, self.target_id)
            if not tgt_guild:
                print(f"❌ ERROR: Bot cannot access Target Guild {self.target_id}. Make sure the bot is invited to the Target Server with Administrator permissions.")
                return
            print(f"✓ Target Guild Found: '{tgt_guild.get('name')}' ({self.target_id})")

            # Execute Cloning
            start_time = time.time()
            await self.clone_roles(session)
            await self.clone_categories_and_channels(session)
            elapsed = time.time() - start_time

            print("\n" + "=" * 60)
            print(f"🎉 SERVER LAYOUT CLONING COMPLETED in {elapsed:.1f}s!")
            print(f"Copied from: '{src_guild.get('name')}' -> '{tgt_guild.get('name')}'")
            print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description="Clone Discord Server Layout from Source to Target Guild.")
    parser.add_argument("--source", type=int, default=1525030316845301781, help="Source Guild ID")
    parser.add_argument("--target", type=int, default=1421455350330298472, help="Target Guild ID")
    parser.add_argument("--token", type=str, default="", help="Discord Bot Token")
    parser.add_argument("--delete-existing", action="store_true", help="Delete existing channels in Target Guild before cloning")
    args = parser.parse_args()

    token = args.token
    if not token:
        env_vals = dotenv_values(".env")
        token = (
            env_vals.get("DISCORD_TOKEN")
            or env_vals.get("MAIN_RAI_BOT_TOKEN")
            or env_vals.get("MUSIC_BOT_TOKEN")
            or os.getenv("DISCORD_TOKEN")
            or os.getenv("MAIN_RAI_BOT_TOKEN")
            or ""
        )

    cloner = DiscordCloner(
        token=token,
        source_id=args.source,
        target_id=args.target,
        delete_existing=args.delete_existing
    )
    asyncio.run(cloner.run())


if __name__ == "__main__":
    main()
