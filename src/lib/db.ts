// Synchronous SQLite wrapper retained for local development and legacy helpers.
// Live dashboard requests are proxied to the Render bot backend by next.config.ts.
import Database from "better-sqlite3";
import path from "path";
import fs from "fs";

type SqliteDatabase = Database.Database;

// Resolve database paths relative to workspace root
const ROOT_DIR = process.cwd();
const MUSIC_DB_PATH = path.join(ROOT_DIR, "data", "music.db");
const BOT_DB_PATH = path.join(ROOT_DIR, "data", "bot.db");

let musicDbInstance: SqliteDatabase | null = null;
let botDbInstance: SqliteDatabase | null = null;

function initMusicSchema(db: SqliteDatabase): void {
  try {
    db.exec(`
      CREATE TABLE IF NOT EXISTS music_guild_settings (
        guild_id TEXT PRIMARY KEY,
        default_volume INTEGER DEFAULT 80,
        twenty_four_seven_enabled INTEGER DEFAULT 0,
        bound_channel_id TEXT,
        auto_leave_empty INTEGER DEFAULT 1,
        bitrate INTEGER DEFAULT 320,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
      );

      CREATE TABLE IF NOT EXISTS music_sessions (
        guild_id TEXT PRIMARY KEY,
        voice_channel_id TEXT,
        text_channel_id TEXT,
        state TEXT DEFAULT 'IDLE',
        is_playing INTEGER DEFAULT 0,
        is_paused INTEGER DEFAULT 0,
        volume INTEGER DEFAULT 80,
        current_track_json TEXT,
        current_track_title TEXT,
        current_track_author TEXT,
        current_track_url TEXT,
        current_track_thumbnail TEXT,
        current_track_duration INTEGER DEFAULT 0,
        position_seconds REAL DEFAULT 0,
        elapsed_seconds REAL DEFAULT 0,
        loop_mode TEXT DEFAULT 'off',
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
      );

      CREATE TABLE IF NOT EXISTS music_queues (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        guild_id TEXT NOT NULL,
        track_index INTEGER DEFAULT 0,
        position INTEGER DEFAULT 0,
        title TEXT NOT NULL,
        url TEXT NOT NULL,
        stream_url TEXT,
        author TEXT,
        artist TEXT,
        duration INTEGER DEFAULT 0,
        thumbnail TEXT,
        requester_name TEXT,
        requested_by TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
      );

      CREATE TABLE IF NOT EXISTS music_web_actions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        guild_id TEXT NOT NULL,
        action TEXT NOT NULL,
        payload_json TEXT,
        user_id TEXT,
        status TEXT DEFAULT 'PENDING',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
      );

      CREATE TABLE IF NOT EXISTS music_playlists (
        id TEXT PRIMARY KEY,
        guild_id TEXT,
        user_id TEXT,
        name TEXT NOT NULL,
        description TEXT,
        tracks_json TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
      );

      CREATE TABLE IF NOT EXISTS music_favorites (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        title TEXT NOT NULL,
        url TEXT NOT NULL,
        author TEXT,
        thumbnail TEXT,
        duration INTEGER DEFAULT 0,
        added_at TEXT DEFAULT CURRENT_TIMESTAMP
      );

      CREATE TABLE IF NOT EXISTS web_sessions (
        session_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        username TEXT,
        avatar TEXT,
        is_active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        expires_at TEXT
      );
    `);
  } catch (err) {
    console.warn("Schema init notice (non-fatal):", err);
  }
}

function initBotSchema(db: SqliteDatabase): void {
  try {
    db.exec(`
      CREATE TABLE IF NOT EXISTS web_sessions (
        session_id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        discord_user_id TEXT,
        username TEXT,
        discriminator TEXT DEFAULT '0',
        avatar TEXT,
        access_token TEXT,
        refresh_token TEXT,
        is_active INTEGER DEFAULT 1,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        expires_at TEXT
      );
      -- Add discriminator column if upgrading from older schema
      ALTER TABLE web_sessions ADD COLUMN discriminator TEXT DEFAULT '0';
      ALTER TABLE web_sessions ADD COLUMN discord_user_id TEXT;
      ALTER TABLE web_sessions ADD COLUMN access_token TEXT;
      ALTER TABLE web_sessions ADD COLUMN refresh_token TEXT;
    `);
  } catch (err) {
    // ALTER TABLE throws if column already exists — this is expected and non-fatal
    if (String(err).includes("duplicate column")) {
      // Schema already up-to-date
    } else {
      console.warn("Bot schema init notice (non-fatal):", err);
    }
  }
}

export function getMusicDb(): SqliteDatabase {
  if (!musicDbInstance) {
    const dir = path.dirname(MUSIC_DB_PATH);
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
    musicDbInstance = new Database(MUSIC_DB_PATH);
    musicDbInstance.exec("PRAGMA journal_mode = WAL");
    musicDbInstance.exec("PRAGMA busy_timeout = 5000");
    initMusicSchema(musicDbInstance);
  }
  return musicDbInstance;
}

export function getBotDb(): SqliteDatabase {
  if (!botDbInstance) {
    const dir = path.dirname(BOT_DB_PATH);
    if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
    botDbInstance = new Database(BOT_DB_PATH);
    botDbInstance.exec("PRAGMA journal_mode = WAL");
    botDbInstance.exec("PRAGMA busy_timeout = 5000");
    initBotSchema(botDbInstance);
  }
  return botDbInstance;
}

export function getWebSessionByToken(token: string) {
  try {
    const row = getBotDb()
      .prepare("SELECT * FROM web_sessions WHERE session_id = ? AND is_active = 1")
      .get(token) as any;
    if (!row) return null;
    if (row.expires_at) {
      try {
        const expiry = new Date(row.expires_at);
        if (!isNaN(expiry.getTime()) && expiry < new Date()) return null;
      } catch {}
    }
    return row;
  } catch {
    return null;
  }
}

export function getGuildSettings(guildId: string) {
  return (
    getMusicDb()
      .prepare("SELECT * FROM music_guild_settings WHERE guild_id = ?")
      .get(guildId) as any
  ) || null;
}

/**
 * Legacy local helpers are retained for local development only.
 * Vercel production requests use the Render backend as the source of truth.
 */
export function getActiveSession(guildId: string) {
  return (
    getMusicDb()
      .prepare("SELECT * FROM music_sessions WHERE guild_id = ? LIMIT 1")
      .get(guildId) as any
  ) || null;
}

export function getQueue(guildId: string) {
  return getMusicDb()
    .prepare("SELECT * FROM music_queues WHERE guild_id = ? ORDER BY position ASC, id ASC")
    .all(guildId) as any[];
}

export function getFavorites(userId: string) {
  return getMusicDb()
    .prepare("SELECT * FROM music_favorites WHERE user_id = ? ORDER BY added_at DESC")
    .all(userId) as any[];
}

export function getPlaylists(guildId: string, userId: string) {
  return getMusicDb()
    .prepare(
      "SELECT * FROM music_playlists WHERE (guild_id = ? OR guild_id IS NULL) AND user_id = ? ORDER BY created_at DESC"
    )
    .all(guildId, userId) as any[];
}

export function submitWebAction(
  guildId: string,
  action: string,
  payload: Record<string, unknown>,
  userId: string
): number {
  const result = getMusicDb()
    .prepare(
      "INSERT INTO music_web_actions (guild_id, action, payload_json, user_id, status, created_at) VALUES (?, ?, ?, ?, 'PENDING', ?)"
    )
    .run(guildId, action, JSON.stringify(payload ?? {}), userId, new Date().toISOString());
  return Number(result.lastInsertRowid);
}
