"""FastAPI Web Dashboard & API server for Autonomous YouTube Shorts."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import db, instagram_client, media_prep, pipeline, scheduler, style_themes, viral_research, voice_catalog, youtube_client

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(__file__).resolve().parent / "static"
OUTPUT_DIR = BASE_DIR / "output"


class SettingsPayload(BaseModel):
    niche: str | None = None
    video_style: str | None = None
    render_engine: str | None = None
    language: str | None = None
    voice: str | None = None
    voice_fallback: int | None = None
    show_subtitles: int | None = None
    cta_handle: str | None = None
    ig_cta_handle: str | None = None
    target_duration: int | None = None
    videos_per_day: int | None = None
    schedule_times: str | None = None
    scheduler_mode: str | None = None
    interval_minutes: int | None = None
    timezone: str | None = None
    scheduler_enabled: int | None = None
    auto_upload_youtube: int | None = None
    youtube_publish_mode: str | None = None
    youtube_publish_slots: str | None = None
    youtube_privacy: str | None = None
    youtube_category_id: str | None = None
    auto_upload_instagram: int | None = None
    instagram_share_to_feed: int | None = None
    custom_topics_queue: str | None = None


class RunRequest(BaseModel):
    topic: str | None = None
    publish_at: str | None = None
    style: str | None = None
    image_ids: list[str] | None = None


class BatchRequest(BaseModel):
    topics_text: str = ""
    count: int = 10
    publish_mode: str = "scheduled"
    style: str | None = None


class VoicePreviewRequest(BaseModel):
    voice_id: str
    text: str | None = None


class ViralDiscoverRequest(BaseModel):
    query_hint: str = ""
    count: int = 8


class UploadRequest(BaseModel):
    publish_mode: str | None = None
    publish_at: str | None = None
    privacy_status: str | None = None


class SecretsPayload(BaseModel):
    raw_json: str


class InstagramConnectPayload(BaseModel):
    access_token: str
    ig_user_id: str = ""
    app_id: str = ""
    app_secret: str = ""


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    scheduler.start_scheduler()
    try:
        yield
    finally:
        scheduler.stop_scheduler()


app = FastAPI(title="AI Shorts Automation Studio", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
def serve_dashboard() -> HTMLResponse:
    index_file = STATIC_DIR / "index.html"
    return HTMLResponse(index_file.read_text(encoding="utf-8"))


@app.get("/media/{filename}")
def serve_media(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    target = OUTPUT_DIR / safe_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Video file not found")
    return FileResponse(path=target, media_type="video/mp4", filename=safe_name)


@app.get("/api/state")
def get_dashboard_state() -> dict[str, Any]:
    videos = db.list_videos(limit=50)
    for v in videos:
        vp = v.get("video_path") or ""
        v["media_url"] = f"/media/{Path(vp).name}" if vp and Path(vp).is_file() else ""
    stats = db.get_stats()
    stats["active_progress"] = pipeline.get_live_progress(
        queued_count=int(stats.get("queued") or 0),
        active_job=stats.get("active_job"),
    )
    return {
        "settings": db.get_settings(),
        "stats": stats,
        "scheduler": scheduler.get_scheduler_info(),
        "youtube": youtube_client.get_youtube_status(),
        "instagram": instagram_client.get_instagram_status(),
        "styles": style_themes.list_styles(),
        "voices": voice_catalog.list_voices(),
        "viral": viral_research.load_cached_viral_topics(),
        "videos": videos,
        "logs": db.list_logs(limit=60),
    }


@app.post("/api/settings")
def save_settings(payload: SettingsPayload) -> dict[str, Any]:
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updated = db.update_settings(updates)
    scheduler.sync_scheduler_jobs()
    db.add_log("Updated automation core & schedule settings.")
    return {"settings": updated, "scheduler": scheduler.get_scheduler_info()}


@app.post("/api/uploads")
async def upload_source_images(files: list[UploadFile] = File(...)) -> dict[str, Any]:
    """Upload 1-4 photos/screenshots for Coder Pavan Studio Mode A video creation."""
    saved = []
    for f in files[:4]:
        raw = await f.read()
        saved.append(media_prep.save_uploaded_image(f.filename or "photo.jpg", raw))
    return {"items": saved}


@app.get("/api/uploads/{filename}")
def serve_uploaded_image(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    target = media_prep.UPLOAD_DIR / safe_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Uploaded image not found")
    return FileResponse(path=target, filename=safe_name)


@app.post("/api/run")
def trigger_manual_run(req: RunRequest) -> dict[str, str]:
    try:
        scheduler.trigger_run_async(
            custom_topic=req.topic,
            trigger_source="manual",
            publish_at=req.publish_at,
            style=req.style,
            image_ids=req.image_ids,
        )
        return {"status": "started"}
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/batch")
def start_batch(req: BatchRequest) -> dict[str, Any]:
    try:
        return scheduler.trigger_batch_async(
            topics_text=req.topics_text,
            count=req.count,
            publish_mode=req.publish_mode,
            style=req.style,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/videos/{video_id}")
def get_video_details(video_id: int) -> dict[str, Any]:
    video = db.get_video(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    vp = video.get("video_path") or ""
    video["media_url"] = f"/media/{Path(vp).name}" if vp and Path(vp).is_file() else ""
    return {
        "video": video,
        "logs": db.list_logs(limit=80, video_id=video_id),
    }


@app.post("/api/voices/preview")
def preview_voice(req: VoicePreviewRequest) -> dict[str, str]:
    try:
        path = voice_catalog.generate_voice_preview(req.voice_id, req.text)
        return {"audio_url": f"/api/voices/preview/{path.name}", "voice_id": req.voice_id}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/voices/preview/{filename}")
def serve_voice_preview(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    target = voice_catalog.PREVIEW_DIR / safe_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Voice preview not found")
    return FileResponse(path=target, media_type="audio/mpeg", filename=safe_name)


@app.get("/api/viral/list")
def get_viral_topics() -> dict[str, Any]:
    return viral_research.load_cached_viral_topics()


@app.post("/api/viral/discover")
def scan_viral_topics(req: ViralDiscoverRequest | None = None) -> dict[str, Any]:
    try:
        return viral_research.discover_viral_topics(
            query_hint=(req.query_hint if req else ""),
            count=(req.count if req else 8),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/batch/cancel")
def cancel_batch() -> dict[str, int]:
    cancelled = scheduler.cancel_batch()
    return {"cancelled": cancelled}


@app.post("/api/videos/upload-pending")
def upload_all_pending_videos() -> dict[str, Any]:
    return pipeline.upload_pending_videos_to_youtube()


@app.post("/api/videos/upload-pending-instagram")
def upload_all_pending_instagram_videos() -> dict[str, Any]:
    return pipeline.upload_pending_videos_to_instagram()


@app.post("/api/videos/reset-fresh")
def reset_all_videos_fresh() -> dict[str, Any]:
    """Clear generated videos and logs for a fresh start while preserving YouTube/Instagram connections."""
    removed = db.reset_videos_and_logs()
    db.add_log(f"Cleared {removed} old video record(s). Studio reset fresh — connections preserved.")
    return {"status": "reset", "removed": removed}


@app.post("/api/videos/{video_id}/instagram")
def upload_video_instagram(video_id: int) -> dict[str, Any]:
    try:
        res = pipeline.upload_existing_video_to_instagram(video_id)
        return {"status": "uploaded", **res}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/videos/{video_id}/upload")
def retry_youtube_upload(video_id: int, req: UploadRequest | None = None) -> dict[str, Any]:
    try:
        res = pipeline.upload_existing_video_to_youtube(
            video_id,
            publish_mode=req.publish_mode if req else None,
            publish_at=req.publish_at if req else None,
            privacy_override=req.privacy_status if req else None,
        )
        return {"status": "uploaded", **res}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/videos/{video_id}")
def delete_video(video_id: int) -> dict[str, str]:
    with db.get_conn() as conn:
        conn.execute("DELETE FROM run_logs WHERE video_id = ?", (video_id,))
        conn.execute("DELETE FROM videos WHERE id = ?", (video_id,))
    return {"status": "deleted"}


@app.post("/api/youtube/secrets")
def upload_client_secrets(payload: SecretsPayload) -> dict[str, Any]:
    try:
        youtube_client.save_client_secrets_json(payload.raw_json)
        db.add_log("Saved Google OAuth client_secrets.json.")
        return {"status": "saved", "youtube": youtube_client.get_youtube_status()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/youtube/auth/start")
def youtube_auth_start(request: Request) -> dict[str, str]:
    callback_url = str(request.url_for("youtube_auth_callback"))
    try:
        auth_url = youtube_client.start_oauth_flow(callback_url)
        return {"auth_url": auth_url, "redirect_uri": callback_url}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/youtube/auth/callback", name="youtube_auth_callback", response_class=HTMLResponse)
def youtube_auth_callback(request: Request, state: str = "", error: str = "") -> HTMLResponse:
    if error:
        return HTMLResponse(f"<h2>YouTube Auth Cancelled</h2><p>{error}</p>", status_code=400)
    try:
        status = youtube_client.finish_oauth_flow(state, str(request.url))
        ch_title = (status.get("channel") or {}).get("title") or "YouTube Channel"
        db.add_log(f"Connected YouTube channel: {ch_title}")
        return HTMLResponse(
            """
            <!doctype html><html><body style="font-family:sans-serif;background:#0b1120;color:#f8fafc;display:grid;place-items:center;height:100vh;margin:0">
              <div style="text-align:center;padding:32px;background:#111827;border-radius:16px;border:1px solid #334155">
                <h2 style="color:#4ade80;margin-top:0">YouTube Connected!</h2>
                <p>Channel linked successfully. Returning to dashboard...</p>
                <script>setTimeout(() => { window.location.href = '/'; }, 1200);</script>
              </div>
            </body></html>
            """
        )
    except Exception as exc:
        return HTMLResponse(f"<h2>Connection Error</h2><p>{exc}</p>", status_code=400)


@app.post("/api/youtube/disconnect")
def youtube_disconnect() -> JSONResponse:
    youtube_client.disconnect_youtube()
    db.add_log("Disconnected YouTube channel.")
    return JSONResponse({"status": "disconnected", "youtube": youtube_client.get_youtube_status()})


@app.post("/api/instagram/connect")
def instagram_connect(payload: InstagramConnectPayload) -> dict[str, Any]:
    try:
        ig = instagram_client.save_and_verify_instagram_token(
            access_token=payload.access_token,
            ig_user_id=payload.ig_user_id,
            app_id=payload.app_id,
            app_secret=payload.app_secret,
        )
        acct = (ig.get("account") or {}).get("username") or "Instagram"
        db.add_log(f"Connected Instagram Reels account: @{acct}")
        return {"status": "connected", "instagram": ig}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/instagram/disconnect")
def instagram_disconnect() -> JSONResponse:
    instagram_client.disconnect_instagram()
    db.add_log("Disconnected Instagram account.")
    return JSONResponse({"status": "disconnected", "instagram": instagram_client.get_instagram_status()})
