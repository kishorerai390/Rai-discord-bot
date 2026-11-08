# MongoDB Atlas persistence and backup runbook

## What is stored in Atlas

The active Discord bot initializes `MongoDBHandler` from `MONGODB_URL` and `MONGODB_NAME`. Guild settings and user playlists/history are stored in Atlas. Active player/queue snapshots are written to the `PlayerSessions` collection every 60 seconds and on the manual Stop-Bot flow.

The old `last-session.json` file is read only as a backward-compatible fallback. New snapshots are stored in Atlas first.

## Required Render environment

Set these in the Render service's Environment settings:

- `MONGODB_URL`: the rotated Atlas connection string (mark it secret)
- `MONGODB_NAME`: `MusicMaid` unless the actual Atlas database uses another name

Do not put the connection string in `render.yaml`, source files, logs, screenshots, or chat. The Blueprint intentionally declares `MONGODB_URL` with `sync: false`.

The bot fails its MongoDB initialization if the URI or database name is missing; it must not silently fall back to a committed credential.

## Create an offline backup

Run this from a trusted machine with network access to Atlas. Do not run it from a disposable Render filesystem and assume the output is durable.

```bash
export MONGODB_URL='your-rotated-atlas-uri'
export MONGODB_NAME='MusicMaid'
python scripts/atlas_backup.py backup --output ./backups/atlas
```

The command:
- pings Atlas before reading data;
- exports every collection as gzip-compressed BSON-aware Extended JSON Lines;
- writes document counts and SHA-256 checksums into `manifest.json`;
- publishes the backup directory only after all collection exports complete.

Copy the resulting backup directory to storage independent of both Render and the Atlas cluster (for example, an encrypted private drive or another approved backup provider). The `backups/` directory is git-ignored. Record the backup timestamp, manifest, document counts, and checksum verification result. Do not share the URI.

## Restore into a separate test database (required before rollout)

The restore command requires an explicit destination database name and refuses to target the source database unless the additional `--allow-source-database` flag is supplied. All collection checksums are validated before the first database write.

Use the same Atlas cluster only if the test database is isolated and the database user is authorized to access it. Prefer a separate test cluster for stronger isolation.

```bash
python scripts/atlas_backup.py restore \
  --backup-dir ./backups/atlas/MusicMaid-YYYYMMDDTHHMMSSZ \
  --target-database MusicMaid_restore_test \
  --confirm-restore
```

After restore, compare each collection's restored document count with the backup manifest and run read-only application checks against the test database. Do not point the production bot at the test database. The restore merges documents by `_id`; it does not drop collections or delete documents absent from the backup.

A restore into the source database is intentionally a separate, explicitly dangerous operation and is not part of rollout verification. It requires both `--confirm-restore` and `--allow-source-database`.

## Atlas-managed backups

If the Atlas cluster tier supports Cloud Backup / point-in-time recovery, enable a scheduled backup policy in the Atlas console and test a restore into a separate database/cluster. A second copy in the same Atlas cluster is not a disaster-recovery backup.

## Rollout checklist

1. Rotate the previously exposed database-user credential in Atlas.
2. Update Render's secret `MONGODB_URL` with the new connection string.
3. Run the offline backup command and verify the manifest/checksums.
4. Copy the completed backup to independent storage outside both Render and Atlas.
5. Confirm the `PlayerSessions` collection is created and updated in Atlas.
6. Restore into a separate test database and verify collection counts and application reads.
7. Confirm Atlas Cloud Backup / point-in-time recovery availability and policy for the current cluster tier.
8. Only then approve the production deployment.
