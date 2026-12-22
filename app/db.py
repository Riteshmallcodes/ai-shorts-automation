"""SQLite storage for automation core settings, video pipeline state, and logs."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "automation.db"

DEFAULT_SETTINGS: dict[str, Any] = {
    "niche": "Tech Facts, Coding Mistakes, AI & Technology, Business Tech",
    "video_style": "auto_mix",
    "render_engine": "hyperframes",
    "language": "hinglish",
    "voice": "gem_charon",
    "voice_fallback": 1,
    "show_subtitles": 1,
    "cta_handle": "Coder Pavan",
    "ig_cta_handle": "@abcd_coder",
    "target_duration": 32,
    "videos_per_day": 4,
    "schedule_times": "08:00,12:30,18:00,20:30",
    "scheduler_mode": "daily",
    "interval_minutes": 60,
    "timezone": "Asia/Kolkata",
    "scheduler_enabled": 1,
    "auto_upload_youtube": 1,
    "youtube_publish_mode": "immediate",
    "youtube_publish_slots": "08:30,13:00,18:00,20:30",
    "youtube_privacy": "public",
    "youtube_category_id": "28",
    "auto_upload_instagram": 1,
    "instagram_share_to_feed": 1,
    "custom_topics_queue": "",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    """Create tables if missing and seed default settings."""
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                niche TEXT NOT NULL,
                video_style TEXT NOT NULL,
                language TEXT NOT NULL,
                voice TEXT NOT NULL,
                voice_fallback INTEGER NOT NULL DEFAULT 1,
                cta_handle TEXT NOT NULL,
                target_duration INTEGER NOT NULL DEFAULT 45,
                videos_per_day INTEGER NOT NULL DEFAULT 2,
                schedule_times TEXT NOT NULL,
                timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
                scheduler_enabled INTEGER NOT NULL DEFAULT 0,
                auto_upload_youtube INTEGER NOT NULL DEFAULT 1,
                youtube_publish_mode TEXT NOT NULL DEFAULT 'scheduled',
                youtube_publish_slots TEXT NOT NULL DEFAULT '09:00,18:00',
                youtube_privacy TEXT NOT NULL DEFAULT 'public',
                youtube_category_id TEXT NOT NULL DEFAULT '28',
                auto_upload_instagram INTEGER NOT NULL DEFAULT 0,
                custom_topics_queue TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                title TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                tags_json TEXT NOT NULL DEFAULT '[]',
                style TEXT NOT NULL DEFAULT 'inside-out',
                language TEXT NOT NULL DEFAULT 'hinglish',
                voice_used TEXT NOT NULL DEFAULT '',
                duration_sec REAL NOT NULL DEFAULT 0,
                script_json TEXT NOT NULL DEFAULT '{}',
                storyboard_json TEXT NOT NULL DEFAULT '[]',
                project_dir TEXT NOT NULL DEFAULT '',
                video_path TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'queued',
                youtube_id TEXT NOT NULL DEFAULT '',
                youtube_url TEXT NOT NULL DEFAULT '',
                youtube_status TEXT NOT NULL DEFAULT 'pending',
                publish_at TEXT NOT NULL DEFAULT '',
                batch_id TEXT NOT NULL DEFAULT '',
                instagram_url TEXT NOT NULL DEFAULT '',
                error_message TEXT NOT NULL DEFAULT '',
                trigger_source TEXT NOT NULL DEFAULT 'manual',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS run_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id INTEGER,
                level TEXT NOT NULL DEFAULT 'INFO',
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )

        # Safe schema migrations for existing automation.db
        settings_cols = {r[1] for r in conn.execute("PRAGMA table_info(settings)").fetchall()}
        if "youtube_publish_mode" not in settings_cols:
            conn.execute("ALTER TABLE settings ADD COLUMN youtube_publish_mode TEXT NOT NULL DEFAULT 'scheduled'")
        if "youtube_publish_slots" not in settings_cols:
            conn.execute("ALTER TABLE settings ADD COLUMN youtube_publish_slots TEXT NOT NULL DEFAULT '06:00,09:00,13:00,15:00,18:00,21:00'")
        if "show_subtitles" not in settings_cols:
            conn.execute("ALTER TABLE settings ADD COLUMN show_subtitles INTEGER NOT NULL DEFAULT 0")
        if "scheduler_mode" not in settings_cols:
            conn.execute("ALTER TABLE settings ADD COLUMN scheduler_mode TEXT NOT NULL DEFAULT 'daily'")
        if "interval_minutes" not in settings_cols:
            conn.execute("ALTER TABLE settings ADD COLUMN interval_minutes INTEGER NOT NULL DEFAULT 5")
        if "render_engine" not in settings_cols:
            conn.execute("ALTER TABLE settings ADD COLUMN render_engine TEXT NOT NULL DEFAULT 'hyperframes'")
        if "instagram_share_to_feed" not in settings_cols:
            conn.execute("ALTER TABLE settings ADD COLUMN instagram_share_to_feed INTEGER NOT NULL DEFAULT 1")
        if "ig_cta_handle" not in settings_cols:
            conn.execute("ALTER TABLE settings ADD COLUMN ig_cta_handle TEXT NOT NULL DEFAULT '@abcd_coder'")
        conn.execute("CREATE TABLE IF NOT EXISTS migrations_done (name TEXT PRIMARY KEY)")

        video_cols = {r[1] for r in conn.execute("PRAGMA table_info(videos)").fetchall()}
        if "publish_at" not in video_cols:
            conn.execute("ALTER TABLE videos ADD COLUMN publish_at TEXT NOT NULL DEFAULT ''")
        if "batch_id" not in video_cols:
            conn.execute("ALTER TABLE videos ADD COLUMN batch_id TEXT NOT NULL DEFAULT ''")
        if "instagram_id" not in video_cols:
            conn.execute("ALTER TABLE videos ADD COLUMN instagram_id TEXT NOT NULL DEFAULT ''")
        if "instagram_status" not in video_cols:
            conn.execute("ALTER TABLE videos ADD COLUMN instagram_status TEXT NOT NULL DEFAULT 'pending'")
        if "ig_video_path" not in video_cols:
            conn.execute("ALTER TABLE videos ADD COLUMN ig_video_path TEXT NOT NULL DEFAULT ''")

        row = conn.execute(
            "SELECT id, cta_handle, videos_per_day, schedule_times, youtube_publish_slots, video_style, voice, render_engine FROM settings WHERE id = 1"
        ).fetchone()
        if row:
            upgrades: dict[str, Any] = {}
            if row["cta_handle"] == "@abcd_coder":
                upgrades["cta_handle"] = "Coder Pavan"
            if int(row["videos_per_day"] or 0) == 2 and str(row["schedule_times"] or "") == "09:00,18:00":
                upgrades["videos_per_day"] = 6
                upgrades["schedule_times"] = "06:00,09:00,13:00,15:00,18:00,21:00"
            if str(row["youtube_publish_slots"] or "") in ("", "09:00,18:00"):
                upgrades["youtube_publish_slots"] = "06:00,09:00,13:00,15:00,18:00,21:00"
            if str(row["video_style"] or "") == "inside-out":
                upgrades["video_style"] = "auto_mix"
            if str(row["voice"] or "") in ("el_adam", "el_brian", "el_chris", "el_liam", "hi-IN-MadhurNeural"):
                upgrades["voice"] = "gem_charon"
            if str(row["render_engine"] or "") != "hyperframes":
                upgrades["render_engine"] = "hyperframes"
            done_cap = conn.execute("SELECT 1 FROM migrations_done WHERE name='dynamic_captions_v2'").fetchone()
            if not done_cap:
                upgrades["show_subtitles"] = 1
                conn.execute("INSERT OR IGNORE INTO migrations_done(name) VALUES ('dynamic_captions_v2')")
            if upgrades:
                sets = ", ".join(f"{k} = ?" for k in upgrades)
                conn.execute(f"UPDATE settings SET {sets} WHERE id = 1", list(upgrades.values()))

        # Clean up any stale in-progress rows interrupted by an earlier server restart
        conn.execute(
            """
            UPDATE videos
               SET status = CASE WHEN video_path != '' THEN 'rendered' ELSE 'failed' END,
                   error_message = CASE WHEN video_path != '' THEN error_message ELSE 'Interrupted by server restart' END
             WHERE status IN ('researching', 'scripting', 'voicing', 'rendering', 'uploading')
            """
        )

        # Repair previously rendered MP4s that were marked 'failed' only due to YouTube uploadLimitExceeded
        conn.execute(
            """
            UPDATE videos
               SET status = 'rendered',
                   youtube_status = 'limit_reached',
                   error_message = 'YouTube 24h channel upload limit reached. Video is saved locally — click Schedule / Upload tomorrow after limit resets.'
             WHERE status = 'failed'
               AND video_path != ''
               AND error_message LIKE '%uploadLimitExceeded%'
            """
        )

        row = conn.execute("SELECT id FROM settings WHERE id = 1").fetchone()
        if not row:
            now = utc_now_iso()
            cols = list(DEFAULT_SETTINGS.keys()) + ["id", "updated_at"]
            vals = list(DEFAULT_SETTINGS.values()) + [1, now]
            placeholders = ", ".join("?" for _ in cols)
            conn.execute(
                f"INSERT INTO settings ({', '.join(cols)}) VALUES ({placeholders})",
                vals,
            )


def get_settings() -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
        return dict(row) if row else dict(DEFAULT_SETTINGS)


def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    allowed = set(DEFAULT_SETTINGS.keys())
    clean = {k: v for k, v in payload.items() if k in allowed}
    if not clean:
        return get_settings()

    clean["updated_at"] = utc_now_iso()
    assignments = ", ".join(f"{k} = ?" for k in clean)
    values = list(clean.values())
    with get_conn() as conn:
        conn.execute(f"UPDATE settings SET {assignments} WHERE id = 1", values)
    return get_settings()


def pop_next_custom_topic() -> str | None:
    """Pop the first non-empty line from custom_topics_queue if present."""
    settings = get_settings()
    raw = str(settings.get("custom_topics_queue") or "").strip()
    if not raw:
        return None
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    if not lines:
        return None
    first = lines[0]
    remaining = "\n".join(lines[1:])
    update_settings({"custom_topics_queue": remaining})
    return first


def create_video_record(
    topic: str,
    style: str,
    language: str,
    trigger_source: str = "manual",
    batch_id: str = "",
) -> int:
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO videos (topic, style, language, status, trigger_source, batch_id, created_at, updated_at)
            VALUES (?, ?, ?, 'queued', ?, ?, ?, ?)
            """,
            (topic, style, language, trigger_source, batch_id, now, now),
        )
        return int(cur.lastrowid)


def update_video_record(video_id: int, **fields: Any) -> None:
    if not fields:
        return
    if "tags" in fields:
        fields["tags_json"] = json.dumps(fields.pop("tags"), ensure_ascii=False)
    if "script" in fields:
        fields["script_json"] = json.dumps(fields.pop("script"), ensure_ascii=False)
    if "storyboard" in fields:
        fields["storyboard_json"] = json.dumps(fields.pop("storyboard"), ensure_ascii=False)

    fields["updated_at"] = utc_now_iso()
    assignments = ", ".join(f"{k} = ?" for k in fields)
    values = [*fields.values(), video_id]
    with get_conn() as conn:
        conn.execute(f"UPDATE videos SET {assignments} WHERE id = ?", values)


def get_video(video_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM videos WHERE id = ?", (video_id,)).fetchone()
        return _hydrate_video(row) if row else None


def list_videos(limit: int = 50) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM videos ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [_hydrate_video(r) for r in rows]


def load_covered_topics() -> list[dict[str, Any]]:
    """Read cross-run Git-tracked topic history from data/covered_topics.json."""
    path = DATA_DIR / "covered_topics.json"
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else []
    except Exception:
        return []


def record_covered_topic(
    topic: str,
    title: str = "",
    style: str = "",
    slot: str = "",
    youtube_url: str = "",
    instagram_url: str = "",
    cp_format: str = "",
) -> None:
    """Append a completed topic entry to data/covered_topics.json for stateless cloud runs."""
    clean_topic = str(topic or "").strip()
    if not clean_topic:
        return
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = DATA_DIR / "covered_topics.json"
    items = load_covered_topics()
    items.append({
        "topic": clean_topic,
        "title": str(title or "").strip(),
        "style": str(style or "").strip(),
        "cp_format": str(cp_format or "").strip(),
        "slot": str(slot or "").strip(),
        "youtube_url": str(youtube_url or "").strip(),
        "instagram_url": str(instagram_url or "").strip(),
        "created_at": utc_now_iso(),
    })
    # Keep recent 300 entries so repo file stays tiny
    path.write_text(json.dumps(items[-300:], indent=2, ensure_ascii=False), encoding="utf-8")


def list_recent_formats(limit: int = 3) -> list[str]:
    """Return recent cp_format names stored in covered_topics.json (for cloud format rotation)."""
    out: list[str] = []
    for item in reversed(load_covered_topics()):
        if isinstance(item, dict):
            fmt = str(item.get("cp_format") or "").strip().lower()
            if fmt and fmt != "legacy":
                out.append(fmt)
        if len(out) >= limit:
            break
    return out


def list_recent_topics(limit: int = 60) -> list[str]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT topic, title FROM videos WHERE status != 'failed' ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    topics: list[str] = []
    seen: set[str] = set()
    for r in rows:
        for val in (r["topic"], r["title"]):
            v = str(val or "").strip()
            if v and v.lower() not in seen:
                seen.add(v.lower())
                topics.append(v)
    for item in reversed(load_covered_topics()):
        if isinstance(item, dict):
            for val in (item.get("topic"), item.get("title")):
                v = str(val or "").strip()
                if v and v.lower() not in seen:
                    seen.add(v.lower())
                    topics.append(v)
        if len(topics) >= limit * 2:
            break
    return topics[: limit * 2]


def get_last_video_style(exclude_id: int | None = None) -> str:
    """Return concrete style of the most recent video (for auto_mix rotation)."""
    with get_conn() as conn:
        if exclude_id is not None:
            row = conn.execute(
                "SELECT style FROM videos WHERE id != ? AND style != 'auto_mix' ORDER BY id DESC LIMIT 1",
                (exclude_id,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT style FROM videos WHERE style != 'auto_mix' ORDER BY id DESC LIMIT 1"
            ).fetchone()
        if row and row["style"]:
            return str(row["style"])
    for item in reversed(load_covered_topics()):
        if isinstance(item, dict) and item.get("style") and item.get("style") != "auto_mix":
            return str(item["style"])
    return ""


def add_log(message: str, video_id: int | None = None, level: str = "INFO") -> None:
    now = utc_now_iso()
    if os.environ.get("CLOUD_STREAM_LOGS") == "1":
        prefix = f"[#{video_id}] " if video_id is not None else ""
        print(f"[{now}] {level}: {prefix}{message}", flush=True)
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO run_logs (video_id, level, message, created_at) VALUES (?, ?, ?, ?)",
            (video_id, level, message, now),
        )


def list_logs(limit: int = 80, video_id: int | None = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if video_id is not None:
            rows = conn.execute(
                "SELECT * FROM run_logs WHERE video_id = ? ORDER BY id DESC LIMIT ?",
                (video_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM run_logs ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]


def get_stats() -> dict[str, Any]:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
        uploaded = conn.execute(
            "SELECT COUNT(*) FROM videos WHERE youtube_status IN ('uploaded', 'scheduled')"
        ).fetchone()[0]
        uploaded_instagram = conn.execute(
            "SELECT COUNT(*) FROM videos WHERE instagram_status = 'uploaded'"
        ).fetchone()[0]
        rendered = conn.execute(
            "SELECT COUNT(*) FROM videos WHERE status IN ('rendered', 'uploaded')"
        ).fetchone()[0]
        failed = conn.execute(
            "SELECT COUNT(*) FROM videos WHERE status = 'failed'"
        ).fetchone()[0]
        active = conn.execute(
            "SELECT * FROM videos WHERE status IN ('researching','scripting','voicing','rendering','uploading') ORDER BY id DESC LIMIT 1"
        ).fetchone()
        queued_count = conn.execute(
            "SELECT COUNT(*) FROM videos WHERE status = 'queued'"
        ).fetchone()[0]
        return {
            "total": total,
            "uploaded_youtube": uploaded,
            "uploaded_instagram": uploaded_instagram,
            "rendered": rendered,
            "failed": failed,
            "queued": queued_count,
            "active_job": _hydrate_video(active) if active else None,
        }


def list_scheduled_publish_times() -> set[str]:
    """Return ISO timestamps of videos already scheduled on YouTube."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT publish_at FROM videos WHERE youtube_status = 'scheduled' AND publish_at != ''"
        ).fetchall()
        return {str(r["publish_at"]) for r in rows}


def cancel_queued_videos() -> int:
    """Mark any pending 'queued' batch videos as failed/cancelled."""
    now = utc_now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            "UPDATE videos SET status = 'failed', error_message = 'Cancelled from queue', updated_at = ? WHERE status = 'queued'",
            (now,),
        )
        return int(cur.rowcount)


def reset_videos_and_logs() -> int:
    """Wipe generated video rows and logs for a clean slate while preserving settings & OAuth credentials."""
    with get_conn() as conn:
        removed = conn.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
        conn.execute("DELETE FROM run_logs")
        conn.execute("DELETE FROM videos")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('videos', 'run_logs')")
        return int(removed)


def _hydrate_video(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    for src_key, dst_key in (
        ("tags_json", "tags"),
        ("script_json", "script"),
        ("storyboard_json", "storyboard"),
    ):
        try:
            d[dst_key] = json.loads(d.get(src_key) or "[]")
        except json.JSONDecodeError:
            d[dst_key] = [] if dst_key != "script" else {}
    return d
