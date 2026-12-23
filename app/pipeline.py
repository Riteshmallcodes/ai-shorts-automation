"""End-to-end autonomous pipeline: Research -> Script -> Render -> YouTube Upload."""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from app import db, hyperframes_engine, instagram_client, media_prep, research_ai, shorts_director, style_themes, video_engine, viral_research, visual_fetcher, youtube_client

BASE_DIR = Path(__file__).resolve().parent.parent
PIPELINE_LOCK = threading.Lock()

STAGE_EST_SEC: list[tuple[str, float]] = [
    ("researching", 7.0),
    ("scripting", 13.0),
    ("voicing", 20.0),
    ("rendering", 42.0),
    ("uploading", 8.0),
]

_PROGRESS_LOCK = threading.Lock()
_PROGRESS_STATE: dict[str, Any] = {
    "active": False,
    "video_id": None,
    "stage": "researching",
    "started_ts": 0.0,
    "stage_started_ts": 0.0,
    "recent_durations": [90.0],
}


def _set_progress(video_id: int | None, stage: str, reset_job: bool = False) -> None:
    now = time.time()
    with _PROGRESS_LOCK:
        if reset_job or not _PROGRESS_STATE["active"]:
            _PROGRESS_STATE["started_ts"] = now
        _PROGRESS_STATE["active"] = True
        _PROGRESS_STATE["video_id"] = video_id
        if _PROGRESS_STATE["stage"] != stage or reset_job:
            _PROGRESS_STATE["stage"] = stage
            _PROGRESS_STATE["stage_started_ts"] = now


def _finish_progress(success: bool = False) -> None:
    now = time.time()
    with _PROGRESS_LOCK:
        if success and _PROGRESS_STATE["started_ts"] > 0:
            dur = max(35.0, min(240.0, now - float(_PROGRESS_STATE["started_ts"])))
            hist = list(_PROGRESS_STATE["recent_durations"])[-5:]
            hist.append(dur)
            _PROGRESS_STATE["recent_durations"] = hist
        _PROGRESS_STATE["active"] = False
        _PROGRESS_STATE["video_id"] = None


def get_live_progress(queued_count: int = 0, active_job: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Return live progress %, ETA remaining seconds, and exact ready_at ISO timestamp."""
    now = time.time()
    with _PROGRESS_LOCK:
        active = bool(_PROGRESS_STATE["active"])
        stage = str(_PROGRESS_STATE["stage"] or "researching")
        started_ts = float(_PROGRESS_STATE["started_ts"] or now)
        stage_started_ts = float(_PROGRESS_STATE["stage_started_ts"] or started_ts)
        hist = list(_PROGRESS_STATE["recent_durations"]) or [90.0]

    if not active:
        if not active_job and queued_count <= 0:
            return None
        stage = str((active_job or {}).get("status") or "researching")

    avg_total = sum(hist) / len(hist)
    base_sum = sum(d for _, d in STAGE_EST_SEC)
    scale = avg_total / base_sum if base_sum > 0 else 1.0
    stages_scaled = [(name, round(dur * scale, 1)) for name, dur in STAGE_EST_SEC]

    idx_map = {name: i for i, (name, _) in enumerate(stages_scaled)}
    cur_idx = idx_map.get(stage, 0)

    completed_est = sum(d for _, d in stages_scaled[:cur_idx])
    cur_dur = stages_scaled[cur_idx][1]
    elapsed_in_stage = max(0.0, now - stage_started_ts)
    stage_frac = min(0.88, elapsed_in_stage / cur_dur) if cur_dur > 0 else 0.5
    cur_rem = max(2.0, cur_dur * (1.0 - stage_frac))
    later_rem = sum(d for _, d in stages_scaled[cur_idx + 1 :])

    eta_sec = max(2.0, round(cur_rem + later_rem, 1))
    progress_pct = int(min(97, max(4, round(((completed_est + cur_dur * stage_frac) / avg_total) * 100))))
    ready_at_iso = datetime.fromtimestamp(now + eta_sec, tz=timezone.utc).replace(microsecond=0).isoformat()

    batch_eta_sec = round(eta_sec + max(0, queued_count) * avg_total, 1)
    batch_ready_at_iso = datetime.fromtimestamp(now + batch_eta_sec, tz=timezone.utc).replace(microsecond=0).isoformat()

    return {
        "stage": stage,
        "elapsed_sec": round(max(0.0, now - started_ts), 1),
        "estimated_total_sec": round(avg_total, 1),
        "eta_remaining_sec": eta_sec,
        "ready_at_iso": ready_at_iso,
        "progress_pct": progress_pct,
        "queued_count": queued_count,
        "batch_eta_sec": batch_eta_sec,
        "batch_ready_at_iso": batch_ready_at_iso,
    }


def _get_gemini_key() -> str:
    load_dotenv(BASE_DIR / ".env", override=True)
    return os.getenv("GEMINI_API_KEY", "").strip()


def run_autonomous_video_job(
    custom_topic: str | None = None,
    trigger_source: str = "manual",
    publish_at: str | None = None,
    publish_mode: str | None = None,
    existing_video_id: int | None = None,
    style_override: str | None = None,
    slot_pillar: str = "",
    image_ids: list[str] | None = None,
) -> int:
    """Execute one complete world-signal / uploaded-photo research -> rated script -> dual CTA render -> direct YouTube & Instagram upload cycle."""
    if not PIPELINE_LOCK.acquire(blocking=False):
        raise RuntimeError("Another video generation job is already running. Please wait for it to finish.")

    video_id: int | None = existing_video_id
    job_succeeded = False
    try:
        _set_progress(video_id, "researching", reset_job=True)
        settings = db.get_settings()
        api_key = _get_gemini_key()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is missing in .env or environment")

        # 1. Inspect uploaded photos (Mode A) or pick/research a high-virality topic
        topic = (custom_topic or "").strip()
        if topic.startswith("AI Auto-Research"):
            topic = ""
        angle = ""
        view_score = 92
        why_views = ""
        social_refs: list[str] = []
        uploaded_images = media_prep.resolve_uploaded_images(image_ids)

        if not topic and not uploaded_images and video_id is None:
            queued = db.pop_next_custom_topic()
            if queued:
                topic = queued
                angle = "Creator queued topic"

        if uploaded_images:
            if video_id is None:
                video_id = db.create_video_record(
                    topic=topic or "Analyzing uploaded photos (Coder Pavan Studio Mode A)...",
                    style=settings["video_style"],
                    language=settings["language"],
                    trigger_source=trigger_source,
                )
            db.update_video_record(video_id, status="researching", topic=topic or "Analyzing uploaded photos...")
            _set_progress(video_id, "researching")
            db.add_log(f"Inspecting {len(uploaded_images)} uploaded photo(s) via Gemini Vision (Mode A)...", video_id=video_id)
            img_analysis = research_ai.analyze_uploaded_images(
                image_items=uploaded_images,
                language=settings["language"],
                niche=settings["niche"],
                api_key=api_key,
                user_topic=topic,
            )
            topic = img_analysis["topic"]
            angle = img_analysis["angle"]
            view_score = int(img_analysis.get("view_score") or 92)
            why_views = str(img_analysis.get("why_views") or "")
            uploaded_images = img_analysis["images"]
            social_refs = [f"Uploaded Photo #{im['index'] + 1} ({im.get('role')})" for im in uploaded_images]
            db.update_video_record(video_id, topic=topic)
            db.add_log(f"Mode A photo topic selected ({view_score}/100): {topic}", video_id=video_id)
        elif not topic:
            if video_id is None:
                video_id = db.create_video_record(
                    topic="Researching global Tech/AI/Business topic...",
                    style=settings["video_style"],
                    language=settings["language"],
                    trigger_source=trigger_source,
                )
            db.update_video_record(video_id, status="researching", topic="Researching global Tech/AI/Business topic...")
            _set_progress(video_id, "researching")
            db.add_log(f"Scanning world Tech/AI/Business & social trends ({slot_pillar or settings['niche']})...", video_id=video_id)
            live_signals = viral_research.collect_live_world_signals(settings["niche"])
            recent = db.list_recent_topics()
            picked = research_ai.research_fresh_topic(
                niche=settings["niche"],
                language=settings["language"],
                recent_topics=recent,
                api_key=api_key,
                slot_pillar=slot_pillar,
                live_signals=live_signals,
            )
            topic = picked["topic"]
            angle = picked["angle"]
            view_score = int(picked.get("view_score") or 92)
            why_views = str(picked.get("why_views") or "")
            social_refs = list(picked.get("social_refs") or [])
            db.update_video_record(video_id, topic=topic)
            db.add_log(f"Picked topic (View Score {view_score}/100): {topic}", video_id=video_id)
        else:
            if video_id is None:
                video_id = db.create_video_record(
                    topic=topic,
                    style=settings["video_style"],
                    language=settings["language"],
                    trigger_source=trigger_source,
                )
            db.add_log(f"Using topic: {topic}", video_id=video_id)

        # Auto-fetch 2 Vision-verified atmospheric cinema B-roll photos (bg_main + bg_payoff)
        engine_choice = str(settings.get("render_engine") or "hyperframes").strip().lower()
        broll_images: dict[str, Any] = {}
        if engine_choice == "hyperframes":
            try:
                broll_images = visual_fetcher.fetch_cinema_broll_pair(topic=topic, angle=angle, api_key=api_key)
                if broll_images:
                    desc_list = [f"{k}:{v.get('subject', '')}" for k, v in broll_images.items()]
                    db.add_log(f"Attached Vision-verified cinema B-roll ({', '.join(desc_list)})", video_id=video_id)
            except Exception:
                broll_images = {}

        # Resolve concrete visual style (auto_mix rotates so consecutive videos vary!)
        existing_row = db.get_video(video_id) if video_id is not None else None
        raw_style = (
            (style_override or "").strip()
            or (existing_row.get("style") if existing_row and existing_row.get("style") not in ("", "auto_mix") else "")
            or str(settings.get("video_style") or "auto_mix")
        )
        last_style = db.get_last_video_style(exclude_id=video_id)
        chosen_style = style_themes.resolve_style_for_video(raw_style, video_id or 1, last_style=last_style)
        theme_info = style_themes.get_theme(chosen_style)
        db.update_video_record(video_id, style=chosen_style)

        # 2. Generate script + storyboard + self-rate & polish hook
        db.update_video_record(video_id, status="scripting")
        _set_progress(video_id, "scripting")
        db.add_log(f"Writing, rating & polishing '{theme_info['name']}' script...", video_id=video_id)
        fmt = "legacy"
        if str(settings.get("render_engine") or "hyperframes").strip().lower()=="hyperframes":
            recent_db = shorts_director.recent_formats(db.list_videos(limit=24))
            recent = recent_db if recent_db else db.list_recent_formats(limit=3)
            fmt = shorts_director.choose(topic, video_id or 1, recent)
            db.add_log(f"Composition route: {fmt}",video_id=video_id)
        pkg = research_ai.generate_script_and_storyboard(
            direction=fmt,
            topic=topic,
            angle=angle,
            niche=settings["niche"],
            language=settings["language"],
            cta_handle=settings["cta_handle"],
            target_duration=int(settings["target_duration"]),
            api_key=api_key,
            slot_pillar=slot_pillar,
            social_refs=social_refs,
            uploaded_images=uploaded_images,
        )
        shorts_director.assign(pkg["storyboard"],fmt)
        rating = pkg.get("script_rating") or {}
        db.update_video_record(
            video_id,
            title=pkg["title"],
            description=pkg["description"],
            tags=pkg["tags"],
            script={
                "lines": pkg["lines"],
                "rating": rating,
                "view_score": view_score,
                "why_views": why_views,
                "social_refs": social_refs,
                "slot_pillar": slot_pillar,
            },
            storyboard=pkg["storyboard"],
        )
        db.add_log(
            f"Script rated {rating.get('overall', 'unrated')}/10 ({len(pkg['lines'])} cuts, style={chosen_style}): '{pkg['title']}'",
            video_id=video_id,
        )

        # 3. Render video (YT Subscribe CTA + IG Follow @abcd_coder CTA outro)
        def on_stage(status: str, msg: str) -> None:
            _set_progress(video_id, status)
            if video_id is not None:
                db.update_video_record(video_id, status=status)
                db.add_log(msg, video_id=video_id)

        engine_choice = str(settings.get("render_engine") or "hyperframes").strip().lower()
        if engine_choice == "hyperframes":
            render_res = hyperframes_engine.render_hyperframes_video(
                video_id=video_id,
                topic=topic,
                language=settings["language"],
                voice=settings["voice"],
                voice_fallback=bool(settings["voice_fallback"]),
                script_payload=pkg,
                style=chosen_style,
                show_subtitles=bool(settings.get("show_subtitles", 0)),
                ig_cta_handle=str(settings.get("ig_cta_handle") or "@abcd_coder"),
                uploaded_images=uploaded_images,
                broll_images=broll_images,
                on_stage=on_stage,
            )
        else:
            render_res = video_engine.render_inside_out_video(
                video_id=video_id,
                topic=topic,
                language=settings["language"],
                voice=settings["voice"],
                voice_fallback=bool(settings["voice_fallback"]),
                script_payload=pkg,
                style=chosen_style,
                show_subtitles=bool(settings.get("show_subtitles", 0)),
                on_stage=on_stage,
            )
        db.update_video_record(
            video_id,
            project_dir=render_res["project_dir"],
            video_path=render_res["video_path"],
            ig_video_path=render_res.get("ig_video_path", render_res["video_path"]),
            voice_used=render_res["voice_used"],
            duration_sec=render_res["duration_sec"],
            status="rendered",
        )
        db.add_log(
            f"Video rendered ({render_res['duration_sec']:.1f}s, voice={render_res['voice_used']})",
            video_id=video_id,
        )

        # 4. Auto-upload to YouTube if enabled & connected (keep status='rendered' if YT limit/error happens)
        if os.getenv("CP_PREVIEW") != "1" and bool(settings["auto_upload_youtube"]):
            if youtube_client.is_youtube_connected():
                _set_progress(video_id, "uploading")
                try:
                    upload_existing_video_to_youtube(
                        video_id,
                        settings=settings,
                        publish_mode=publish_mode,
                        publish_at=publish_at,
                    )
                except Exception as up_exc:
                    db.add_log(
                        f"Saved rendered video locally; YouTube upload deferred: {up_exc}",
                        video_id=video_id,
                        level="WARN",
                    )
            else:
                db.update_video_record(
                    video_id,
                    youtube_status="skipped_not_connected",
                )
                db.add_log(
                    "Video rendered locally; YouTube upload skipped (connect YouTube in Settings).",
                    video_id=video_id,
                    level="WARN",
                )

        # 4b. Auto-upload to Instagram Reels if enabled & connected
        if os.getenv("CP_PREVIEW") != "1" and bool(settings.get("auto_upload_instagram")):
            if instagram_client.is_instagram_connected():
                _set_progress(video_id, "uploading")
                try:
                    upload_existing_video_to_instagram(video_id, settings=settings)
                except Exception as ig_exc:
                    db.add_log(
                        f"Saved rendered video locally; Instagram upload deferred: {ig_exc}",
                        video_id=video_id,
                        level="WARN",
                    )
            else:
                db.update_video_record(
                    video_id,
                    instagram_status="skipped_not_connected",
                )
                db.add_log(
                    "Video rendered locally; Instagram upload skipped (connect Instagram in Schedule & Connections).",
                    video_id=video_id,
                    level="WARN",
                )

        try:
            final_row = db.get_video(video_id) or {}
            db.record_covered_topic(
                topic=str(final_row.get("topic") or topic),
                title=str(final_row.get("title") or pkg.get("title") or ""),
                style=chosen_style,
                slot=slot_pillar,
                youtube_url=str(final_row.get("youtube_url") or ""),
                instagram_url=str(final_row.get("instagram_url") or ""),
                cp_format=fmt,
            )
        except Exception:
            pass

        job_succeeded = True
        return video_id

    except Exception as exc:
        if video_id is not None:
            db.update_video_record(video_id, status="failed", error_message=str(exc))
            db.add_log(f"Job failed: {exc}", video_id=video_id, level="ERROR")
        else:
            db.add_log(f"Job failed before record creation: {exc}", level="ERROR")
        raise
    finally:
        _finish_progress(success=job_succeeded)
        PIPELINE_LOCK.release()


def upload_existing_video_to_youtube(
    video_id: int,
    settings: dict[str, Any] | None = None,
    publish_mode: str | None = None,
    publish_at: str | None = None,
    privacy_override: str | None = None,
) -> dict[str, str]:
    """Upload or schedule a rendered video on YouTube (immediate or publishAt)."""
    if os.getenv("CP_PREVIEW")=="1":
        raise RuntimeError("Upload disabled in CP_PREVIEW mode")
    video = db.get_video(video_id)
    if not video:
        raise ValueError(f"Video #{video_id} not found.")
    if not video.get("video_path") or not Path(video["video_path"]).is_file():
        raise FileNotFoundError("Rendered MP4 file not found on disk.")

    cfg = settings or db.get_settings()
    tz_name = str(cfg.get("timezone") or "Asia/Kolkata")
    mode = publish_mode or str(cfg.get("youtube_publish_mode") or "scheduled")

    resolved_publish_at: str | None = None
    if publish_at and publish_at.strip():
        resolved_publish_at = youtube_client.normalize_publish_at(publish_at, tz_name)
    elif mode == "scheduled":
        slots_str = str(cfg.get("youtube_publish_slots") or cfg.get("schedule_times") or "06:00,09:00,13:00,15:00,18:00,21:00")
        taken = db.list_scheduled_publish_times()
        resolved_publish_at = youtube_client.compute_next_publish_slot(slots_str, tz_name, taken_utc_iso=taken)

    privacy = privacy_override or str(cfg.get("youtube_privacy") or "public")
    label = f"scheduled for {resolved_publish_at}" if resolved_publish_at else privacy

    db.update_video_record(video_id, status="uploading", youtube_status="uploading", error_message="")
    db.add_log(f"Uploading '{video['title']}' to YouTube ({label})...", video_id=video_id)

    try:
        default_lang = "en" if str(video.get("language", "")).lower() == "english" else "hi"
        res = youtube_client.upload_video_to_youtube(
            video_path=Path(video["video_path"]),
            title=video["title"] or video["topic"],
            description=video["description"] or video["topic"],
            tags=video.get("tags") or ["Shorts"],
            category_id=str(cfg.get("youtube_category_id") or "28"),
            privacy_status=privacy,
            default_language=default_lang,
            publish_at=resolved_publish_at,
        )
        yt_state = "scheduled" if resolved_publish_at else "uploaded"
        ig_failed = str(video.get("instagram_status") or "") == "failed"
        db.update_video_record(
            video_id,
            status="uploaded",
            youtube_status=yt_state,
            youtube_id=res["video_id"],
            youtube_url=res["shorts_url"],
            publish_at=resolved_publish_at or "",
            **({} if ig_failed else {"error_message": ""}),
        )
        db.add_log(
            f"YouTube {yt_state}: {res['shorts_url']}" + (f" (live at {resolved_publish_at})" if resolved_publish_at else ""),
            video_id=video_id,
        )
        return res
    except Exception as exc:
        raw_msg = str(exc)
        if "uploadLimitExceeded" in raw_msg or "exceeded the number of videos they may upload" in raw_msg:
            friendly = (
                "YouTube 24h channel upload limit reached. Video is saved locally — "
                "click 'Upload Pending to YouTube' tomorrow after the 24h limit resets."
            )
            yt_err_state = "limit_reached"
        else:
            friendly = raw_msg
            yt_err_state = "failed"
        db.update_video_record(
            video_id,
            status="rendered",
            youtube_status=yt_err_state,
            error_message=friendly,
        )
        db.add_log(f"YouTube upload deferred: {friendly}", video_id=video_id, level="WARN")
        raise RuntimeError(friendly) from exc


def upload_pending_videos_to_youtube() -> dict[str, Any]:
    """Upload & auto-schedule all rendered local videos that are not yet on YouTube."""
    videos = db.list_videos(limit=100)
    pending = [
        v for v in reversed(videos)
        if v.get("status") == "rendered"
        and not v.get("youtube_url")
        and v.get("video_path")
        and Path(v["video_path"]).is_file()
    ]
    uploaded = 0
    deferred = 0
    last_error = ""
    for v in pending:
        try:
            upload_existing_video_to_youtube(int(v["id"]))
            uploaded += 1
        except Exception as exc:
            deferred += 1
            last_error = str(exc)
            if "upload limit" in last_error.lower():
                break
    return {"checked": len(pending), "uploaded": uploaded, "deferred": deferred, "error": last_error}


def upload_existing_video_to_instagram(
    video_id: int,
    settings: dict[str, Any] | None = None,
) -> dict[str, str]:
    """Upload a rendered 9:16 video to Instagram Reels using Meta Graph API + cloudflared tunnel."""
    if os.getenv("CP_PREVIEW")=="1":
        raise RuntimeError("Upload disabled in CP_PREVIEW mode")
    video = db.get_video(video_id)
    if not video:
        raise ValueError(f"Video #{video_id} not found.")
    if not video.get("video_path") or not Path(video["video_path"]).is_file():
        raise FileNotFoundError("Rendered MP4 file not found on disk.")

    cfg = settings or db.get_settings()
    share_to_feed = bool(cfg.get("instagram_share_to_feed", 1))
    ig_handle = str(cfg.get("ig_cta_handle") or "@abcd_coder")
    caption = instagram_client.build_reel_caption(
        title=str(video.get("title") or video.get("topic") or ""),
        description=str(video.get("description") or video.get("topic") or ""),
        tags=video.get("tags") or [],
        cta_handle=ig_handle,
    )

    ig_file = Path(str(video.get("ig_video_path") or video["video_path"]))
    if not ig_file.is_file():
        ig_file = Path(video["video_path"])

    prev_status = str(video.get("status") or "rendered")
    db.update_video_record(video_id, status="uploading", instagram_status="uploading", error_message="")
    db.add_log(f"Uploading '{video['title'] or video['topic']}' to Instagram Reels...", video_id=video_id)

    try:
        res = instagram_client.upload_reel_to_instagram(
            video_path=ig_file,
            caption=caption,
            share_to_feed=share_to_feed,
        )
        yt_deferred = str(video.get("youtube_status") or "") in ("failed", "limit_reached")
        db.update_video_record(
            video_id,
            status="uploaded",
            instagram_id=res["media_id"],
            instagram_url=res["permalink"],
            instagram_status="uploaded",
            **({} if yt_deferred else {"error_message": ""}),
        )
        db.add_log(f"Instagram Reel live (@{res['username']}): {res['permalink']}", video_id=video_id)
        return res
    except Exception as exc:
        friendly = str(exc)
        db.update_video_record(
            video_id,
            status="uploaded" if (video.get("youtube_url") or prev_status == "uploaded") else "rendered",
            instagram_status="failed",
            error_message=friendly,
        )
        db.add_log(f"Instagram upload failed: {friendly}", video_id=video_id, level="WARN")
        raise RuntimeError(friendly) from exc


def upload_pending_videos_to_instagram() -> dict[str, Any]:
    """Upload all rendered local videos that are not yet posted to Instagram Reels."""
    videos = db.list_videos(limit=100)
    pending = [
        v for v in reversed(videos)
        if v.get("status") in ("rendered", "uploaded")
        and not v.get("instagram_url")
        and v.get("video_path")
        and Path(v["video_path"]).is_file()
    ]
    uploaded = 0
    deferred = 0
    last_error = ""
    for v in pending:
        try:
            upload_existing_video_to_instagram(int(v["id"]))
            uploaded += 1
        except Exception as exc:
            deferred += 1
            last_error = str(exc)
            if "rate" in last_error.lower() or "limit" in last_error.lower() or "code 9" in last_error.lower():
                break
    return {"checked": len(pending), "uploaded": uploaded, "deferred": deferred, "error": last_error}
