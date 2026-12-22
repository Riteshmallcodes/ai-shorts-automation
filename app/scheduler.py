"""APScheduler daily schedule manager and async job runner."""

from __future__ import annotations

import re
import threading
import time
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from app import db, pipeline, style_themes

_scheduler: BackgroundScheduler | None = None
_LOCK = threading.Lock()
_BATCH_LOCK = threading.Lock()


DAILY_FOUR_SLOTS: list[dict[str, str]] = [
    {
        "key": "morning",
        "label": "Morning",
        "ig_time": "07:47",
        "yt_time": "07:47",
        "run_time": "07:47",
        "pillar": "Phone & Browser Secret Hacks",
        "prompt_focus": "Smartphone, Chrome, WhatsApp, Battery or Storage Settings — specific actionable trick every phone user saves & shares",
        "example": "Phone mein yeh 1 hidden setting abhi check karo!",
    },
    {
        "key": "afternoon",
        "label": "Afternoon",
        "ig_time": "12:17",
        "yt_time": "12:17",
        "run_time": "12:17",
        "pillar": "OTP, UPI & Cyber Safety",
        "prompt_focus": "Real OTP/UPI/Wi-Fi scam traps, leaked app data, or practical coding/security mistakes with a concrete 1-step fix",
        "example": "Fake UPI/OTP scam link pehchanne ka 5-sec test",
    },
    {
        "key": "evening",
        "label": "Evening",
        "ig_time": "17:43",
        "yt_time": "17:43",
        "run_time": "17:43",
        "pillar": "Free AI Websites & Tools",
        "prompt_focus": "Specific real free AI website or productivity tool (verified features only) that saves students & creators hours",
        "example": "Notes aur PDF ko 30 sec mein summary banani hai?",
    },
    {
        "key": "night",
        "label": "Night",
        "ig_time": "20:13",
        "yt_time": "20:13",
        "run_time": "20:13",
        "pillar": "Viral Tech & Internet Secrets",
        "prompt_focus": "Strongest 0-2s Hook — how Google, YouTube, UPI, GPS or AI works behind the scenes with surprising concrete numbers",
        "example": "Internet aakhir bina taar ke aapke phone tak kaise pahunchta hai?",
    },
]

BEST_POSTING_DAYS: dict[int, dict[str, str]] = {
    0: {"day": "Monday", "ig": "7:00 PM", "yt": "8:00 PM", "highlight": "Solid start — balanced IG & YT evening reach"},
    1: {"day": "Tuesday", "ig": "7:00 PM", "yt": "7:00 PM", "highlight": "Double 7 PM peak on both Instagram & YouTube"},
    2: {"day": "Wednesday", "ig": "9:00 PM", "yt": "8:00 PM", "highlight": "Instagram Priority Night (Buffer top engagement day)"},
    3: {"day": "Thursday", "ig": "8:00 PM", "yt": "7:00 PM", "highlight": "Instagram Priority Evening (High save/share window)"},
    4: {"day": "Friday", "ig": "8:00 PM", "yt": "6:00 PM", "highlight": "YouTube Shorts Priority Day (4–7 PM peak window)"},
    5: {"day": "Saturday", "ig": "9:00 PM", "yt": "7:00 PM", "highlight": "Weekend Night Reel Surge (9 PM IG priority)"},
    6: {"day": "Sunday", "ig": "8:00 PM", "yt": "8:00 PM", "highlight": "Sunday 8 PM binge-watch peak on both platforms"},
}


def get_slot_pillar_for_hour(hh: int, mm: int) -> dict[str, str]:
    """Match a run time to the closest Daily 4-Video Content Strategy pillar."""
    mins = hh * 60 + mm
    if mins < 10 * 60 + 30:
        return DAILY_FOUR_SLOTS[0]
    if mins < 15 * 60 + 30:
        return DAILY_FOUR_SLOTS[1]
    if mins < 19 * 60 + 30:
        return DAILY_FOUR_SLOTS[2]
    return DAILY_FOUR_SLOTS[3]


def parse_schedule_slots(schedule_times: str, videos_per_day: int) -> list[tuple[int, int]]:
    """Parse HH:MM strings and align count with videos_per_day."""
    parsed: list[tuple[int, int]] = []
    for token in re.split(r"[,\s]+", (schedule_times or "").strip()):
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", token.strip())
        if not m:
            continue
        hh, mm = int(m.group(1)), int(m.group(2))
        if 0 <= hh <= 23 and 0 <= mm <= 59 and (hh, mm) not in parsed:
            parsed.append((hh, mm))

    count = max(1, min(8, int(videos_per_day or 4)))
    if not parsed:
        parsed = [(8, 0), (12, 30), (18, 0), (20, 30)]
    elif len(parsed) < count:
        last_h = parsed[-1][0]
        while len(parsed) < count:
            last_h = (last_h + 3) % 24
            slot = (last_h, 0)
            if slot not in parsed:
                parsed.append(slot)
    return parsed[:count]


def _scheduled_tick(slot_pillar: str = "") -> None:
    try:
        pipeline.run_autonomous_video_job(trigger_source="scheduler", slot_pillar=slot_pillar)
    except Exception:
        pass


def start_scheduler() -> None:
    global _scheduler
    with _LOCK:
        if _scheduler is None:
            _scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
            _scheduler.start()
        sync_scheduler_jobs()


def stop_scheduler() -> None:
    global _scheduler
    with _LOCK:
        if _scheduler is not None:
            _scheduler.shutdown(wait=False)
            _scheduler = None


def sync_scheduler_jobs() -> None:
    """Rebuild cron triggers from current DB settings."""
    if _scheduler is None:
        return
    for job in _scheduler.get_jobs():
        if job.id.startswith("auto_short_"):
            _scheduler.remove_job(job.id)

    cfg = db.get_settings()
    if not bool(cfg.get("scheduler_enabled")):
        return

    tz_name = str(cfg.get("timezone") or "Asia/Kolkata")
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("Asia/Kolkata")

    mode = str(cfg.get("scheduler_mode") or "daily").strip().lower()
    if mode == "interval":
        mins = max(2, min(1440, int(cfg.get("interval_minutes") or 5)))
        _scheduler.add_job(
            _scheduled_tick,
            trigger=IntervalTrigger(minutes=mins, timezone=tz),
            next_run_time=datetime.now(tz) + timedelta(seconds=15),
            id="auto_short_interval",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        return

    slots = parse_schedule_slots(
        str(cfg.get("schedule_times") or "08:00,12:30,18:00,20:30"),
        int(cfg.get("videos_per_day") or 4),
    )
    for idx, (hh, mm) in enumerate(slots):
        slot_meta = get_slot_pillar_for_hour(hh, mm)
        _scheduler.add_job(
            _scheduled_tick,
            kwargs={"slot_pillar": f"{slot_meta['label']} · {slot_meta['prompt_focus']}"},
            trigger=CronTrigger(hour=hh, minute=mm, timezone=tz),
            id=f"auto_short_{idx}",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )


def get_scheduler_info() -> dict[str, Any]:
    cfg = db.get_settings()
    enabled = bool(cfg.get("scheduler_enabled"))
    tz_name = str(cfg.get("timezone") or "Asia/Kolkata")
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        tz = ZoneInfo("Asia/Kolkata")
    now_local = datetime.now(tz)
    day_priority = BEST_POSTING_DAYS.get(now_local.weekday(), BEST_POSTING_DAYS[0])

    jobs_out: list[dict[str, str]] = []
    if _scheduler is not None:
        for job in sorted(_scheduler.get_jobs(), key=lambda j: (j.next_run_time.timestamp() if isinstance(j.next_run_time, datetime) else 9e12)):
            nrt = job.next_run_time
            slot_meta = get_slot_pillar_for_hour(nrt.hour, nrt.minute) if isinstance(nrt, datetime) else DAILY_FOUR_SLOTS[0]
            jobs_out.append({
                "id": job.id,
                "next_run": nrt.isoformat() if isinstance(nrt, datetime) else "",
                "slot_label": slot_meta["label"],
                "pillar": slot_meta["pillar"],
                "ig_time": slot_meta["ig_time"],
                "yt_time": slot_meta["yt_time"],
            })

    next_job = jobs_out[0] if jobs_out else None
    if not next_job and enabled:
        fallback_slot = get_slot_pillar_for_hour(now_local.hour, now_local.minute)
        next_job = {
            "id": "pending",
            "next_run": "",
            "slot_label": fallback_slot["label"],
            "pillar": fallback_slot["pillar"],
            "ig_time": fallback_slot["ig_time"],
            "yt_time": fallback_slot["yt_time"],
        }

    return {
        "enabled": enabled,
        "mode": str(cfg.get("scheduler_mode") or "daily"),
        "interval_minutes": int(cfg.get("interval_minutes") or 60),
        "busy": pipeline.PIPELINE_LOCK.locked() or _BATCH_LOCK.locked(),
        "batch_active": _BATCH_LOCK.locked(),
        "timezone": tz_name,
        "day_priority": day_priority,
        "daily_plan": DAILY_FOUR_SLOTS,
        "next_job": next_job,
        "jobs": jobs_out,
    }


def trigger_run_async(
    custom_topic: str | None = None,
    trigger_source: str = "manual",
    publish_at: str | None = None,
    style: str | None = None,
    image_ids: list[str] | None = None,
) -> None:
    if pipeline.PIPELINE_LOCK.locked() or _BATCH_LOCK.locked():
        raise RuntimeError("A video job or batch is already running right now.")

    def _worker() -> None:
        try:
            pipeline.run_autonomous_video_job(
                custom_topic=custom_topic,
                trigger_source=trigger_source,
                publish_at=publish_at,
                style_override=style,
                image_ids=image_ids,
            )
        except Exception:
            pass

    t = threading.Thread(target=_worker, daemon=True)
    t.start()


def trigger_batch_async(
    topics_text: str = "",
    count: int = 10,
    publish_mode: str = "scheduled",
    style: str | None = None,
) -> dict[str, Any]:
    """Queue N independent topic-wise videos and process + schedule them sequentially."""
    if not _BATCH_LOCK.acquire(blocking=False):
        raise RuntimeError("A batch is already running. Cancel or wait for it to finish.")
    if pipeline.PIPELINE_LOCK.locked():
        _BATCH_LOCK.release()
        raise RuntimeError("A video job is currently running. Wait for it to finish first.")

    raw_topics = [ln.strip() for ln in (topics_text or "").splitlines() if ln.strip()]
    total_count = max(len(raw_topics), max(1, min(20, int(count or 1))))
    total_count = min(20, total_count)

    cfg = db.get_settings()
    req_style = (style or cfg.get("video_style") or "auto_mix").strip()
    batch_id = f"batch_{int(time.time())}"
    queued_items: list[tuple[int, str]] = []

    prev_style = db.get_last_video_style()
    for idx in range(total_count):
        topic = raw_topics[idx] if idx < len(raw_topics) else f"AI Auto-Research #{idx + 1}"
        item_style = style_themes.resolve_style_for_video(req_style, idx + 1, last_style=prev_style)
        prev_style = item_style
        vid_id = db.create_video_record(
            topic=topic,
            style=item_style,
            language=cfg["language"],
            trigger_source="batch",
            batch_id=batch_id,
        )
        queued_items.append((vid_id, topic))

    db.add_log(
        f"Started batch {batch_id}: {total_count} video(s) queued (YouTube mode={publish_mode})."
    )

    def _batch_worker() -> None:
        try:
            for idx, (vid_id, topic_label) in enumerate(queued_items, start=1):
                row = db.get_video(vid_id)
                if not row or row.get("status") != "queued":
                    continue
                db.add_log(f"Batch {batch_id} [{idx}/{total_count}] starting...", video_id=vid_id)
                try:
                    pipeline.run_autonomous_video_job(
                        custom_topic=topic_label,
                        trigger_source="batch",
                        publish_mode=publish_mode,
                        existing_video_id=vid_id,
                    )
                except Exception as exc:
                    db.add_log(
                        f"Batch [{idx}/{total_count}] failed ({exc}); moving to next video.",
                        video_id=vid_id,
                        level="ERROR",
                    )
        finally:
            _BATCH_LOCK.release()
            db.add_log(f"Finished batch {batch_id}.")

    t = threading.Thread(target=_batch_worker, daemon=True)
    t.start()
    return {"batch_id": batch_id, "count": total_count, "video_ids": [v for v, _ in queued_items]}


def cancel_batch() -> int:
    cancelled = db.cancel_queued_videos()
    if cancelled:
        db.add_log(f"Cancelled {cancelled} queued batch video(s).", level="WARN")
    return cancelled
