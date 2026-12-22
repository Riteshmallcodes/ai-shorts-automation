"""Direct YouTube Data API v3 OAuth2 client & resumable Shorts uploader."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

# Allow local HTTP redirect for localhost OAuth callback
os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

BASE_DIR = Path(__file__).resolve().parent.parent
CREDS_DIR = BASE_DIR / "credentials"
CLIENT_SECRETS_PATH = CREDS_DIR / "client_secrets.json"
TOKEN_PATH = CREDS_DIR / "youtube_token.json"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

# Store pending OAuth state/PKCE verifier in memory for local single-user dashboard
_PENDING_FLOWS: dict[str, Flow] = {}


def ensure_creds_dir() -> None:
    CREDS_DIR.mkdir(parents=True, exist_ok=True)


def has_client_secrets() -> bool:
    return CLIENT_SECRETS_PATH.is_file()


def save_client_secrets_json(raw_json: str) -> None:
    ensure_creds_dir()
    data = json.loads(raw_json)
    if "installed" not in data and "web" not in data:
        raise ValueError("Invalid Google OAuth JSON: expected 'installed' or 'web' client config.")
    CLIENT_SECRETS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _load_credentials() -> Credentials | None:
    if not TOKEN_PATH.is_file():
        return None
    creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
        TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    return creds


def is_youtube_connected() -> bool:
    try:
        creds = _load_credentials()
        return bool(creds and creds.valid)
    except Exception:
        return False


def get_youtube_status() -> dict[str, Any]:
    """Return client_secrets presence, connection state, and channel metadata if connected."""
    has_secrets = has_client_secrets()
    result: dict[str, Any] = {
        "has_client_secrets": has_secrets,
        "client_secrets_path": str(CLIENT_SECRETS_PATH),
        "connected": False,
        "channel": None,
        "error": "",
    }
    if not has_secrets:
        return result

    try:
        creds = _load_credentials()
        if not creds or not creds.valid:
            return result
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        resp = yt.channels().list(part="snippet,statistics", mine=True).execute()
        items = resp.get("items") or []
        result["connected"] = True
        if items:
            ch = items[0]
            sn = ch.get("snippet", {})
            st = ch.get("statistics", {})
            result["channel"] = {
                "id": ch.get("id"),
                "title": sn.get("title"),
                "custom_url": sn.get("customUrl"),
                "subscribers": st.get("subscriberCount"),
                "videos": st.get("videoCount"),
            }
    except Exception as exc:
        result["error"] = str(exc)
    return result


def start_oauth_flow(redirect_uri: str) -> str:
    """Create Google OAuth authorization URL for connecting the user's YouTube channel."""
    if not has_client_secrets():
        raise FileNotFoundError(
            f"Missing Google OAuth credentials at {CLIENT_SECRETS_PATH}. "
            "Upload your client_secrets.json in Settings first."
        )
    ensure_creds_dir()
    flow = Flow.from_client_secrets_file(
        str(CLIENT_SECRETS_PATH),
        scopes=SCOPES,
        redirect_uri=redirect_uri,
    )
    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    _PENDING_FLOWS[state] = flow
    return auth_url


def finish_oauth_flow(state: str, authorization_response_url: str) -> dict[str, Any]:
    """Exchange OAuth callback code for refreshable YouTube credentials."""
    flow = _PENDING_FLOWS.pop(state, None)
    if flow is None:
        raise ValueError("OAuth session expired or invalid state. Please click Connect YouTube again.")
    flow.fetch_token(authorization_response=authorization_response_url)
    ensure_creds_dir()
    TOKEN_PATH.write_text(flow.credentials.to_json(), encoding="utf-8")
    return get_youtube_status()


def disconnect_youtube() -> None:
    if TOKEN_PATH.is_file():
        TOKEN_PATH.unlink()


def normalize_publish_at(raw_dt: str, tz_name: str = "Asia/Kolkata") -> str:
    """Parse a local or ISO datetime string into UTC ISO-8601 (YYYY-MM-DDTHH:MM:SSZ) for YouTube publishAt."""
    txt = (raw_dt or "").strip()
    if not txt:
        return ""
    try:
        tz = ZoneInfo(tz_name or "Asia/Kolkata")
    except Exception:
        tz = timezone.utc

    dt = datetime.fromisoformat(txt.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    dt_utc = dt.astimezone(timezone.utc).replace(microsecond=0)
    if dt_utc <= datetime.now(timezone.utc) + timedelta(minutes=2):
        raise ValueError("Scheduled publish time must be at least 2 minutes in the future.")
    return dt_utc.isoformat().replace("+00:00", "Z")


def compute_next_publish_slot(
    slots_str: str,
    tz_name: str = "Asia/Kolkata",
    taken_utc_iso: set[str] | None = None,
    min_lead_minutes: int = 10,
) -> str:
    """Find the earliest future daily slot not already claimed by another scheduled video."""
    try:
        tz = ZoneInfo(tz_name or "Asia/Kolkata")
    except Exception:
        tz = timezone.utc

    parsed: list[tuple[int, int]] = []
    for token in re.split(r"[,\s]+", (slots_str or "").strip()):
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", token.strip())
        if m:
            hh, mm = int(m.group(1)), int(m.group(2))
            if 0 <= hh <= 23 and 0 <= mm <= 59 and (hh, mm) not in parsed:
                parsed.append((hh, mm))
    if not parsed:
        parsed = [(9, 0), (18, 0)]
    parsed.sort()

    now_local = datetime.now(tz)
    earliest_utc = datetime.now(timezone.utc) + timedelta(minutes=min_lead_minutes)
    taken = taken_utc_iso or set()

    for day_offset in range(60):
        day = (now_local + timedelta(days=day_offset)).date()
        for hh, mm in parsed:
            cand_local = datetime(day.year, day.month, day.day, hh, mm, 0, tzinfo=tz)
            cand_utc = cand_local.astimezone(timezone.utc).replace(microsecond=0)
            cand_iso = cand_utc.isoformat().replace("+00:00", "Z")
            if cand_utc >= earliest_utc and cand_iso not in taken:
                return cand_iso

    # Fallback: 24 hours from now
    return (datetime.now(timezone.utc) + timedelta(hours=24)).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def upload_video_to_youtube(
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    category_id: str = "28",
    privacy_status: str = "public",
    default_language: str = "hi",
    publish_at: str | None = None,
) -> dict[str, str]:
    """Upload MP4 directly to YouTube Data API v3 (immediate or scheduled via publishAt)."""
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file not found: {video_path}")
    creds = _load_credentials()
    if not creds or not creds.valid:
        raise RuntimeError("YouTube account is not connected. Connect YouTube in the dashboard first.")

    if "#shorts" not in description.lower():
        description = f"{description.strip()}\n\n#shorts"

    clean_tags = [t.lstrip("#").strip() for t in tags if t and t.strip()][:15]

    effective_privacy = privacy_status if privacy_status in ("public", "unlisted", "private") else "public"
    status_obj: dict[str, Any] = {
        "privacyStatus": effective_privacy,
        "selfDeclaredMadeForKids": False,
        "embeddable": True,
    }
    if publish_at:
        # YouTube Data API requires privacyStatus="private" when publishAt is set
        status_obj["privacyStatus"] = "private"
        status_obj["publishAt"] = publish_at

    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    body = {
        "snippet": {
            "title": title[:95],
            "description": description[:4900],
            "tags": clean_tags,
            "categoryId": str(category_id or "28"),
            "defaultLanguage": default_language,
            "defaultAudioLanguage": default_language,
        },
        "status": status_obj,
    }

    media = MediaFileUpload(
        str(video_path),
        mimetype="video/mp4",
        chunksize=4 * 1024 * 1024,
        resumable=True,
    )
    request = yt.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    for _ in range(120):
        _, response = request.next_chunk()
        if response is not None:
            break
    if response is None:
        raise RuntimeError("YouTube resumable upload did not complete within chunk limit.")

    video_id = response["id"]
    return {
        "video_id": video_id,
        "watch_url": f"https://www.youtube.com/watch?v={video_id}",
        "shorts_url": f"https://www.youtube.com/shorts/{video_id}",
        "publish_at": publish_at or "",
    }
