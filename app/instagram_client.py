"""Direct Meta Instagram Graph API client & temporary Cloudflare Quick Tunnel MP4 host for Reels."""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
CREDS_DIR = BASE_DIR / "credentials"
IG_CREDS_PATH = CREDS_DIR / "instagram_creds.json"
GRAPH_VERSION = "v22.0"

_CLOUDFLARED_CANDIDATES = (
    shutil.which("cloudflared"),
    r"C:\Program Files (x86)\cloudflared\cloudflared.exe",
    r"C:\Program Files\cloudflared\cloudflared.exe",
)


def _find_cloudflared() -> str:
    for c in _CLOUDFLARED_CANDIDATES:
        if c and Path(c).is_file():
            return str(c)
    raise FileNotFoundError(
        "cloudflared.exe not found. Install it on Windows via: winget install Cloudflare.cloudflared"
    )


def _load_creds() -> dict[str, Any] | None:
    if not IG_CREDS_PATH.is_file():
        return None
    try:
        data = json.loads(IG_CREDS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("access_token") and data.get("ig_user_id"):
            return data
    except Exception:
        pass
    return None


def _save_creds(data: dict[str, Any]) -> None:
    CREDS_DIR.mkdir(parents=True, exist_ok=True)
    IG_CREDS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def is_instagram_connected() -> bool:
    return _load_creds() is not None


def disconnect_instagram() -> None:
    IG_CREDS_PATH.unlink(missing_ok=True)


def _exchange_long_lived_token(
    access_token: str,
    api_host: str,
    app_id: str = "",
    app_secret: str = "",
) -> str:
    """Upgrade a short-lived token to a 60-day token when app credentials are supplied."""
    try:
        if "graph.instagram.com" in api_host and app_secret:
            r = requests.get(
                "https://graph.instagram.com/access_token",
                params={
                    "grant_type": "ig_exchange_token",
                    "client_secret": app_secret,
                    "access_token": access_token,
                },
                timeout=15,
            )
            if r.ok and r.json().get("access_token"):
                return str(r.json()["access_token"])
        elif "graph.facebook.com" in api_host and app_id and app_secret:
            r = requests.get(
                f"https://graph.facebook.com/{GRAPH_VERSION}/oauth/access_token",
                params={
                    "grant_type": "fb_exchange_token",
                    "client_id": app_id,
                    "client_secret": app_secret,
                    "fb_exchange_token": access_token,
                },
                timeout=15,
            )
            if r.ok and r.json().get("access_token"):
                return str(r.json()["access_token"])
    except Exception:
        pass
    return access_token


def save_and_verify_instagram_token(
    access_token: str,
    ig_user_id: str = "",
    app_id: str = "",
    app_secret: str = "",
) -> dict[str, Any]:
    """Verify either an Instagram Login token or Facebook Page token and store credentials."""
    token = (access_token or "").strip()
    if not token:
        raise ValueError("Instagram Access Token is required.")
    manual_id = (ig_user_id or "").strip()
    app_id_clean = (app_id or "").strip()
    app_secret_clean = (app_secret or "").strip()

    errors: list[str] = []

    # 1. Try native Instagram Login host (graph.instagram.com — no Facebook Page needed)
    try:
        r = requests.get(
            f"https://graph.instagram.com/{GRAPH_VERSION}/me",
            params={"fields": "id,user_id,username,account_type", "access_token": token},
            timeout=15,
        )
        if r.ok:
            me = r.json()
            resolved_id = manual_id or str(me.get("user_id") or me.get("id") or "")
            if resolved_id:
                long_tok = _exchange_long_lived_token(token, "https://graph.instagram.com", app_id_clean, app_secret_clean)
                creds = {
                    "api_host": "https://graph.instagram.com",
                    "ig_user_id": resolved_id,
                    "username": str(me.get("username") or resolved_id),
                    "account_type": str(me.get("account_type") or "BUSINESS"),
                    "access_token": long_tok,
                    "app_id": app_id_clean,
                    "app_secret": app_secret_clean,
                    "connected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
                _save_creds(creds)
                return get_instagram_status()
        else:
            errors.append(f"graph.instagram.com: {r.text[:180]}")
    except Exception as exc:
        errors.append(f"graph.instagram.com: {exc}")

    # 2. Try Facebook Graph API host (Facebook Page linked to Instagram Business Account)
    try:
        if manual_id:
            r = requests.get(
                f"https://graph.facebook.com/{GRAPH_VERSION}/{manual_id}",
                params={"fields": "id,username,name,followers_count", "access_token": token},
                timeout=15,
            )
            if r.ok:
                info = r.json()
                long_tok = _exchange_long_lived_token(token, "https://graph.facebook.com", app_id_clean, app_secret_clean)
                creds = {
                    "api_host": "https://graph.facebook.com",
                    "ig_user_id": str(info.get("id") or manual_id),
                    "username": str(info.get("username") or info.get("name") or manual_id),
                    "account_type": "BUSINESS",
                    "access_token": long_tok,
                    "app_id": app_id_clean,
                    "app_secret": app_secret_clean,
                    "connected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
                _save_creds(creds)
                return get_instagram_status()
            errors.append(f"graph.facebook.com/{manual_id}: {r.text[:180]}")
        else:
            # 2a. Try Meta Unified Login assigned Instagram accounts (no Facebook Page needed)
            ar = requests.get(
                f"https://graph.facebook.com/{GRAPH_VERSION}/me/assigned_instagram_accounts",
                params={"fields": "id,username", "access_token": token},
                timeout=15,
            )
            if ar.ok:
                ig_accts = ar.json().get("data") or []
                for ig in ig_accts:
                    if ig and ig.get("id"):
                        long_tok = _exchange_long_lived_token(token, "https://graph.facebook.com", app_id_clean, app_secret_clean)
                        creds = {
                            "api_host": "https://graph.facebook.com",
                            "ig_user_id": str(ig["id"]),
                            "username": str(ig.get("username") or ig["id"]),
                            "account_type": "BUSINESS",
                            "access_token": long_tok,
                            "app_id": app_id_clean,
                            "app_secret": app_secret_clean,
                            "connected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        }
                        _save_creds(creds)
                        return get_instagram_status()

            # 2b. Fallback to Facebook Page-linked Instagram Business Account
            r = requests.get(
                f"https://graph.facebook.com/{GRAPH_VERSION}/me/accounts",
                params={
                    "fields": "id,name,access_token,instagram_business_account{id,username,name,followers_count}",
                    "access_token": token,
                },
                timeout=15,
            )
            if r.ok:
                pages = r.json().get("data") or []
                for page in pages:
                    ig = page.get("instagram_business_account")
                    if ig and ig.get("id"):
                        use_token = str(page.get("access_token") or token)
                        if not page.get("access_token"):
                            use_token = _exchange_long_lived_token(use_token, "https://graph.facebook.com", app_id_clean, app_secret_clean)
                        creds = {
                            "api_host": "https://graph.facebook.com",
                            "ig_user_id": str(ig["id"]),
                            "username": str(ig.get("username") or ig.get("name") or ig["id"]),
                            "account_type": "BUSINESS",
                            "access_token": use_token,
                            "app_id": app_id_clean,
                            "app_secret": app_secret_clean,
                            "connected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                        }
                        _save_creds(creds)
                        return get_instagram_status()
                errors.append("No Facebook Page with a linked Instagram Business Account was found. Pass IG User ID manually or link a Business IG account to your Page.")
            else:
                errors.append(f"graph.facebook.com/me/accounts: {r.text[:180]}")
    except Exception as exc:
        errors.append(f"graph.facebook.com: {exc}")

    raise RuntimeError("Could not verify Instagram token: " + " | ".join(errors))


def get_instagram_status() -> dict[str, Any]:
    """Return connection metadata, tunnel readiness, and live 24h publishing quota."""
    has_tunnel = True
    tunnel_error = ""
    try:
        _find_cloudflared()
    except Exception as exc:
        has_tunnel = False
        tunnel_error = str(exc)

    creds = _load_creds()
    result: dict[str, Any] = {
        "connected": False,
        "has_cloudflared": has_tunnel,
        "tunnel_error": tunnel_error,
        "account": None,
        "quota": None,
        "error": "",
    }
    if not creds:
        return result

    api_host = str(creds.get("api_host") or "https://graph.instagram.com").rstrip("/")
    ig_id = str(creds["ig_user_id"])
    token = str(creds["access_token"])

    result["connected"] = True
    result["account"] = {
        "id": ig_id,
        "username": creds.get("username") or ig_id,
        "api_host": api_host,
        "account_type": creds.get("account_type") or "BUSINESS",
    }

    try:
        qr = requests.get(
            f"{api_host}/{GRAPH_VERSION}/{ig_id}/content_publishing_limit",
            params={"fields": "quota_usage,quota_total,quota_duration", "access_token": token},
            timeout=10,
        )
        if qr.ok:
            qdata = (qr.json().get("data") or [None])[0]
            if isinstance(qdata, dict):
                result["quota"] = {
                    "usage": int(qdata.get("quota_usage") or 0),
                    "total": int(qdata.get("quota_total") or 50),
                    "duration_sec": int(qdata.get("quota_duration") or 86400),
                }
    except Exception:
        pass
    return result


@contextmanager
def _temporary_public_video_url(video_path: Path) -> Iterator[str]:
    """Expose one local MP4 briefly over HTTPS via cloudflared Quick Tunnel for Meta video_url ingestion."""
    cf_bin = _find_cloudflared()
    if not video_path.is_file():
        raise FileNotFoundError(f"Video file missing: {video_path}")

    secret_prefix = f"/ig_{secrets.token_urlsafe(12)}"
    expected_path = f"{secret_prefix}/{video_path.name}"
    file_size = video_path.stat().st_size

    class _SingleVideoHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_headers(self, status: int, length: int, content_range: str = "") -> None:
            self.send_response(status)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(length))
            if content_range:
                self.send_header("Content-Range", content_range)
            self.end_headers()

        def do_HEAD(self) -> None:
            if self.path.split("?")[0] != expected_path:
                self.send_error(404)
                return
            self._send_headers(200, file_size)

        def do_GET(self) -> None:
            if self.path.split("?")[0] != expected_path:
                self.send_error(404)
                return
            range_hdr = self.headers.get("Range")
            start, end = 0, file_size - 1
            status = 200
            if range_hdr:
                m = re.match(r"bytes=(\d+)-(\d*)", range_hdr.strip())
                if m:
                    start = min(int(m.group(1)), max(0, file_size - 1))
                    if m.group(2):
                        end = min(int(m.group(2)), max(0, file_size - 1))
                    if start > end:
                        self.send_error(416)
                        return
                    status = 206

            chunk_len = max(0, end - start + 1)
            c_range = f"bytes {start}-{end}/{file_size}" if status == 206 else ""
            self._send_headers(status, chunk_len, content_range=c_range)
            with open(video_path, "rb") as fh:
                fh.seek(start)
                remaining = chunk_len
                while remaining > 0:
                    buf = fh.read(min(65536, remaining))
                    if not buf:
                        break
                    self.wfile.write(buf)
                    remaining -= len(buf)

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _SingleVideoHandler)
    port = httpd.server_address[1]
    srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    srv_thread.start()

    proc = subprocess.Popen(
        [cf_bin, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{port}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    tunnel_base = ""
    registered = False
    stop_drain = threading.Event()
    import queue
    line_q: queue.Queue[str] = queue.Queue()

    def _drain_stdout() -> None:
        while not stop_drain.is_set() and proc.poll() is None:
            if proc.stdout:
                line = proc.stdout.readline()
                if not line:
                    break
                line_q.put(line)
            else:
                break

    threading.Thread(target=_drain_stdout, daemon=True).start()

    try:
        deadline = time.time() + 30.0
        url_re = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")
        while time.time() < deadline:
            if proc.poll() is not None and line_q.empty():
                break
            try:
                line = line_q.get(timeout=0.5)
            except queue.Empty:
                continue
            m = url_re.search(line)
            if m:
                tunnel_base = m.group(0)
            if "registered tunnel connection" in line.lower():
                registered = True
            if tunnel_base and registered:
                break

        if not tunnel_base:
            raise RuntimeError("Could not start cloudflared Quick Tunnel for Instagram video upload.")

        host = tunnel_base.replace("https://", "").split("/")[0]
        public_url = f"{tunnel_base}{expected_path}"

        # Poll Cloudflare DoH (1.1.1.1) before local OS lookup to avoid Windows negative NXDOMAIN caching
        doh_deadline = time.time() + 24.0
        dns_ready = False
        while time.time() < doh_deadline:
            try:
                dr = requests.get(
                    "https://1.1.1.1/dns-query",
                    params={"name": host, "type": "A"},
                    headers={"Accept": "application/dns-json"},
                    timeout=5,
                )
                if dr.ok and (dr.json().get("Answer") or []):
                    dns_ready = True
                    break
            except Exception:
                pass
            time.sleep(1.5)

        if dns_ready:
            time.sleep(1.5)

        # Verify HTTPS endpoint reaches our local HTTP server before handing URL to Meta
        probe_deadline = time.time() + 24.0
        while time.time() < probe_deadline:
            try:
                pr = requests.head(public_url, timeout=6)
                if pr.status_code == 200:
                    break
            except Exception:
                pass
            time.sleep(2.0)

        yield public_url
    finally:
        stop_drain.set()
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        try:
            # Shut down HTTP server in a bounded daemon thread so keep-alive sockets never hang 25m
            sd_thread = threading.Thread(target=httpd.shutdown, daemon=True)
            sd_thread.start()
            sd_thread.join(timeout=2.0)
            httpd.server_close()
        except Exception:
            pass


def build_reel_caption(title: str, description: str, tags: list[str] | None, cta_handle: str = "Coder Pavan") -> str:
    """Format a clean, engaging Instagram Reels caption with hashtags (max 2200 chars)."""
    clean_desc = re.sub(r"#shorts\b", "#reels", (description or "").strip(), flags=re.I)
    clean_title = (title or "").strip()
    if clean_title and clean_title.lower() not in clean_desc.lower():
        body = f"{clean_title}\n\n{clean_desc}".strip()
    else:
        body = clean_desc or clean_title

    tag_tokens = []
    seen = set()
    for raw in [*(tags or []), "reels", "instagramreels", "coding", "tech", "ai", "webdev", "hinglish", "coderpavan"]:
        clean = re.sub(r"[^A-Za-z0-9_]", "", str(raw).lstrip("#")).lower()
        if clean and clean != "shorts" and clean not in seen:
            seen.add(clean)
            tag_tokens.append(f"#{clean}")
        if len(tag_tokens) >= 12:
            break

    if "follow" not in body.lower():
        body += f"\n\nFollow {cta_handle} for daily tech & AI explainers!"
    caption = f"{body}\n\n{' '.join(tag_tokens)}".strip()
    return caption[:2180]


def upload_reel_to_instagram(
    video_path: Path,
    caption: str,
    share_to_feed: bool = True,
) -> dict[str, str]:
    """Upload a 9:16 MP4 as an Instagram Reel via Meta Graph API + temporary Cloudflare Quick Tunnel."""
    creds = _load_creds()
    if not creds:
        raise RuntimeError("Instagram account is not connected. Connect it in Schedule & Connections first.")

    api_host = str(creds.get("api_host") or "https://graph.instagram.com").rstrip("/")
    ig_id = str(creds["ig_user_id"])
    token = str(creds["access_token"])
    username = str(creds.get("username") or ig_id)

    with _temporary_public_video_url(video_path) as public_url:
        # Step 1: Create REELS media container
        create_resp = requests.post(
            f"{api_host}/{GRAPH_VERSION}/{ig_id}/media",
            data={
                "media_type": "REELS",
                "video_url": public_url,
                "caption": caption[:2200],
                "share_to_feed": "true" if share_to_feed else "false",
                "access_token": token,
            },
            timeout=30,
        )
        if not create_resp.ok:
            raise RuntimeError(f"Instagram container creation failed: {create_resp.text[:300]}")
        creation_id = str(create_resp.json().get("id") or "")
        if not creation_id:
            raise RuntimeError(f"Instagram API returned empty container id: {create_resp.text[:250]}")

        # Step 2: Poll container status until Meta finishes downloading & processing the MP4
        poll_deadline = time.time() + 140.0
        finished = False
        last_status = ""
        while time.time() < poll_deadline:
            time.sleep(3.5)
            st_resp = requests.get(
                f"{api_host}/{GRAPH_VERSION}/{creation_id}",
                params={"fields": "status_code,status", "access_token": token},
                timeout=15,
            )
            if not st_resp.ok:
                continue
            st_json = st_resp.json()
            code = str(st_json.get("status_code") or "").upper()
            last_status = f"{code}: {st_json.get('status') or ''}".strip(": ")
            if code == "FINISHED":
                finished = True
                break
            if code in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Instagram video processing failed ({last_status}).")

        if not finished:
            raise RuntimeError(f"Timed out waiting for Instagram video processing (last status: {last_status}).")

    # Step 3: Publish finished Reel container (tunnel is safely closed now)
    pub_resp = requests.post(
        f"{api_host}/{GRAPH_VERSION}/{ig_id}/media_publish",
        data={"creation_id": creation_id, "access_token": token},
        timeout=30,
    )
    if not pub_resp.ok:
        raise RuntimeError(f"Instagram publish failed: {pub_resp.text[:300]}")
    media_id = str(pub_resp.json().get("id") or "")
    if not media_id:
        raise RuntimeError(f"Instagram publish returned no media id: {pub_resp.text[:250]}")

    # Step 4: Retrieve live Reel permalink
    permalink = f"https://www.instagram.com/{username}/"
    try:
        link_resp = requests.get(
            f"{api_host}/{GRAPH_VERSION}/{media_id}",
            params={"fields": "id,permalink", "access_token": token},
            timeout=15,
        )
        if link_resp.ok and link_resp.json().get("permalink"):
            permalink = str(link_resp.json()["permalink"])
    except Exception:
        pass

    return {
        "media_id": media_id,
        "permalink": permalink,
        "username": username,
    }
