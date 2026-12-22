"""Headless 24/7 cloud runner for GitHub Actions & automated cron execution."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import db, instagram_client, pipeline, scheduler, video_engine, youtube_client

IST = ZoneInfo("Asia/Kolkata")
CRED_FILES: tuple[tuple[str, Path], ...] = (
    ("YOUTUBE_CLIENT_SECRETS_JSON", BASE_DIR / "credentials" / "client_secrets.json"),
    ("YOUTUBE_TOKEN_JSON", BASE_DIR / "credentials" / "youtube_token.json"),
    ("INSTAGRAM_CREDS_JSON", BASE_DIR / "credentials" / "instagram_creds.json"),
)


def restore_credentials_from_env() -> dict[str, bool]:
    """Hydrate credentials/*.json from GitHub Actions Secrets env vars when running in the cloud."""
    load_dotenv(BASE_DIR / ".env", override=False)
    cred_dir = BASE_DIR / "credentials"
    cred_dir.mkdir(parents=True, exist_ok=True)
    status: dict[str, bool] = {}

    for env_name, target_path in CRED_FILES:
        raw = os.environ.get(env_name, "").strip()
        if raw:
            try:
                parsed = json.loads(raw)
                target_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
            except json.JSONDecodeError:
                target_path.write_text(raw, encoding="utf-8")
        status[env_name] = target_path.is_file() and target_path.stat().st_size > 10
    return status


def resolve_slot_info(slot_arg: str) -> dict[str, str]:
    """Pick the matching Daily 4-Video Content Strategy slot in IST."""
    key = (slot_arg or "auto").strip().lower()
    for slot in scheduler.DAILY_FOUR_SLOTS:
        if slot["key"] == key:
            return slot
    now_ist = datetime.now(IST)
    return scheduler.get_slot_pillar_for_hour(now_ist.hour, now_ist.minute)


def configure_cloud_defaults(skip_youtube: bool = False, skip_instagram: bool = False) -> None:
    """Ensure DB is initialized with public direct upload settings for unattended runs."""
    db.init_db()
    updates: dict[str, Any] = {
        "youtube_publish_mode": "immediate",
        "youtube_privacy": "public",
        "auto_upload_youtube": 0 if skip_youtube else 1,
        "auto_upload_instagram": 0 if skip_instagram else 1,
        "show_subtitles": 1,
    }
    if os.environ.get("IG_CTA_HANDLE"):
        updates["ig_cta_handle"] = os.environ["IG_CTA_HANDLE"].strip()
    if os.environ.get("YT_CTA_HANDLE"):
        updates["cta_handle"] = os.environ["YT_CTA_HANDLE"].strip()
    if os.environ.get("CLOUD_VOICE_ID"):
        updates["voice"] = os.environ["CLOUD_VOICE_ID"].strip()
    db.update_settings(updates)


def main() -> int:
    parser = argparse.ArgumentParser(description="Headless cloud runner for Coder Pavan & @abcd_coder 9:16 Shorts.")
    parser.add_argument("--slot", default="auto", choices=("auto", "morning", "afternoon", "evening", "night"))
    parser.add_argument("--topic", default="", help="Optional custom topic override.")
    parser.add_argument("--style", default="", help="Optional HyperFrames theme override (or auto_mix).")
    parser.add_argument("--skip-youtube", action="store_true", help="Do not upload to YouTube.")
    parser.add_argument("--skip-instagram", action="store_true", help="Do not upload to Instagram.")
    parser.add_argument("--dry-run", action="store_true", help="Verify environment, slot, credentials & tools without generating video.")
    args = parser.parse_args()
    os.environ["CLOUD_STREAM_LOGS"] = "1"

    cred_status = restore_credentials_from_env()
    db.init_db()

    slot_meta = resolve_slot_info(args.slot)
    slot_pillar = f"{slot_meta['label']} · {slot_meta['prompt_focus']}"
    now_ist = datetime.now(IST)
    env = video_engine.build_runtime_env()
    gemini_ready = bool(os.environ.get("GEMINI_API_KEY", "").strip())
    yt_ready = youtube_client.is_youtube_connected()
    ig_ready = instagram_client.is_instagram_connected()
    covered_count = len(db.load_covered_topics())

    print(f"[CloudRun] IST time: {now_ist.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"[CloudRun] Active slot: {slot_meta['key']} ({slot_meta['label']} — {slot_meta['pillar']})")
    print(f"[CloudRun] Env checks -> GEMINI_API_KEY={gemini_ready}, YouTube={yt_ready}, Instagram={ig_ready}, covered_topics={covered_count}")
    print(f"[CloudRun] Credential files present -> { {k: v for k, v in cred_status.items()} }")

    if args.dry_run:
        ffmpeg_ok = bool(env.get("PATH"))
        print(f"[CloudRun] Dry-run OK (ffmpeg PATH ready={ffmpeg_ok}). Exiting without video generation.")
        return 0

    configure_cloud_defaults(skip_youtube=args.skip_youtube, skip_instagram=args.skip_instagram)

    if not gemini_ready:
        raise RuntimeError("GEMINI_API_KEY is missing! Add it to GitHub Repository Secrets.")

    video_id = pipeline.run_autonomous_video_job(
        custom_topic=args.topic.strip() or None,
        trigger_source=f"cloud_{slot_meta['key']}",
        publish_mode="immediate",
        style_override=args.style.strip() or None,
        slot_pillar=slot_pillar,
    )
    row = db.get_video(video_id) or {}
    print(f"[CloudRun] Finished Video #{video_id}: {row.get('title') or row.get('topic')}")
    print(f"[CloudRun] Status={row.get('status')} | YouTube={row.get('youtube_url') or row.get('youtube_status')} | Instagram={row.get('instagram_url') or row.get('instagram_status')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
