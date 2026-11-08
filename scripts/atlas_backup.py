#!/usr/bin/env python3
"""Safe JSONL backup/restore utility for the MongoDB Atlas database.

Backups are written locally and should be copied to storage outside the Render
service and outside the Atlas cluster. Restore merges documents by _id; it never
drops collections or deletes documents absent from the backup.
"""
from __future__ import annotations

import argparse
import asyncio
import gzip
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from bson import json_util
from motor.motor_asyncio import AsyncIOMotorClient


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_file(path: Path, expected_sha256: str) -> bool:
    return path.is_file() and sha256_file(path) == expected_sha256


def validate_restore_target(
    source_database: str, target_database: str, *, allow_source_database: bool
) -> str:
    source = source_database.strip()
    target = target_database.strip()
    if not source or not target:
        raise ValueError("Source and target database names are required.")
    if target == source and not allow_source_database:
        raise ValueError(
            "Refusing to restore into the source database. "
            "Choose --target-database for a separate test database, or "
            "explicitly pass --allow-source-database for a live restore."
        )
    return target


def verify_backup_files(backup_dir: Path, manifest: dict[str, Any]) -> None:
    """Verify every collection file before any database write can occur."""
    for item in manifest.get("collections", []):
        file_path = backup_dir / item["file"]
        if not verify_file(file_path, item["sha256"]):
            raise ValueError(f"Backup checksum mismatch: {item['file']}")


async def backup_database(uri: str, database_name: str, output_dir: Path) -> Path:
    if not uri.strip() or not database_name.strip():
        raise ValueError("MONGODB_URL and MONGODB_NAME are required.")

    client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=10000)
    try:
        await client.admin.command("ping")
        database = client[database_name]
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        output_dir.mkdir(parents=True, exist_ok=True)
        final_dir = output_dir / f"{database_name}-{stamp}"
        temp_dir = output_dir / f".{database_name}-{stamp}.tmp"
        temp_dir.mkdir(parents=True, exist_ok=False)

        manifest: dict[str, Any] = {
            "format_version": 1,
            "database": database_name,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "collections": [],
        }

        try:
            for collection_name in sorted(await database.list_collection_names()):
                file_path = temp_dir / f"{collection_name}.jsonl.gz"
                count = 0
                with gzip.open(file_path, "wt", encoding="utf-8") as stream:
                    cursor = database[collection_name].find({}).batch_size(250)
                    async for document in cursor:
                        stream.write(json_util.dumps(document) + "\n")
                        count += 1

                manifest["collections"].append({
                    "name": collection_name,
                    "file": file_path.name,
                    "documents": count,
                    "sha256": sha256_file(file_path),
                })

            manifest_path = temp_dir / "manifest.json"
            manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            os.replace(temp_dir, final_dir)
            return final_dir
        except Exception:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)
            raise
    finally:
        client.close()


async def restore_database(
    uri: str,
    source_database_name: str,
    backup_dir: Path,
    *,
    target_database_name: str,
    confirmed: bool,
    allow_source_database: bool = False,
) -> int:
    if not confirmed:
        raise ValueError("Restore requires --confirm-restore.")
    if not uri.strip() or not source_database_name.strip():
        raise ValueError("MONGODB_URL and MONGODB_NAME are required.")

    manifest_path = backup_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format_version") != 1:
        raise ValueError("Unsupported backup format.")
    if manifest.get("database") != source_database_name:
        raise ValueError("Backup source database does not match MONGODB_NAME.")

    target_name = validate_restore_target(
        source_database_name,
        target_database_name,
        allow_source_database=allow_source_database,
    )
    # Complete integrity validation before opening a writable database handle.
    verify_backup_files(backup_dir, manifest)

    client = AsyncIOMotorClient(uri, serverSelectionTimeoutMS=10000)
    restored = 0
    try:
        await client.admin.command("ping")
        database = client[target_name]
        for item in manifest.get("collections", []):
            file_path = backup_dir / item["file"]
            with gzip.open(file_path, "rt", encoding="utf-8") as stream:
                for line in stream:
                    if not line.strip():
                        continue
                    document = json_util.loads(line)
                    if "_id" not in document:
                        raise ValueError(f"Document without _id in {item['file']}")
                    await database[item["name"]].replace_one(
                        {"_id": document["_id"]}, document, upsert=True
                    )
                    restored += 1
        return restored
    finally:
        client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="MongoDB Atlas backup/restore")
    subparsers = parser.add_subparsers(dest="command", required=True)

    backup_parser = subparsers.add_parser("backup")
    backup_parser.add_argument("--output", type=Path, default=Path("backups/atlas"))

    restore_parser = subparsers.add_parser("restore")
    restore_parser.add_argument("--backup-dir", type=Path, required=True)
    restore_parser.add_argument(
        "--target-database",
        required=True,
        help="Destination database; use a separate name for a non-production restore.",
    )
    restore_parser.add_argument("--confirm-restore", action="store_true")
    restore_parser.add_argument(
        "--allow-source-database",
        action="store_true",
        help="Explicitly permit writing into MONGODB_NAME (normally avoid this).",
    )

    args = parser.parse_args()
    uri = os.getenv("MONGODB_URL", "").strip()
    database_name = os.getenv("MONGODB_NAME", "MusicMaid").strip()

    if args.command == "backup":
        path = asyncio.run(backup_database(uri, database_name, args.output))
        print(f"Atlas backup completed: {path}")
    else:
        count = asyncio.run(
            restore_database(
                uri,
                database_name,
                args.backup_dir,
                target_database_name=args.target_database,
                confirmed=args.confirm_restore,
                allow_source_database=args.allow_source_database,
            )
        )
        print(
            f"Atlas restore completed: {count} document(s) merged into "
            f"'{args.target_database}'."
        )


if __name__ == "__main__":
    main()
