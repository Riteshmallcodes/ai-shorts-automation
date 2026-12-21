"""Free, fast visual-proof image fetcher (Openverse + Wikipedia + optional Pexels) for video scenes."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = BASE_DIR / "data" / "image_cache"
HEADERS = {"User-Agent": "CoderPavan-Shorts/1.0 (https://127.0.0.1:8000)"}
_URL_LOCK = threading.Lock()


def _clean_query(q: str, fallback: str) -> str:
    txt = re.sub(r"[^a-zA-Z0-9\s\-]", " ", q or "").strip()
    words = [w for w in txt.split() if len(w) > 1][:5]
    if len(words) < 2 and fallback:
        fb_words = re.sub(r"[^a-zA-Z0-9\s\-]", " ", fallback).split()[:4]
        words = (words + fb_words)[:5]
    return " ".join(words) or "technology computer code"


def _search_pexels(query: str) -> list[str]:
    load_dotenv(BASE_DIR / ".env", override=False)
    key = os.getenv("PEXELS_API_KEY", "").strip()
    if not key:
        return []
    try:
        r = requests.get(
            "https://api.pexels.com/v1/search",
            params={"query": query, "per_page": 6, "orientation": "portrait"},
            headers={"Authorization": key},
            timeout=5,
        )
        if r.ok:
            return [
                str(p["src"].get("large") or p["src"].get("medium"))
                for p in (r.json().get("photos") or [])
                if p.get("src")
            ]
    except Exception:
        pass
    return []


def _search_openverse(query: str) -> list[str]:
    urls: list[str] = []
    try:
        r = requests.get(
            "https://api.openverse.org/v1/images/",
            params={"q": query, "category": "photograph", "page_size": 10},
            headers=HEADERS,
            timeout=5,
        )
        if r.ok:
            for it in (r.json().get("results") or []):
                w = int(it.get("width") or 0)
                h = int(it.get("height") or 0)
                if w and h and (w < 400 or h < 300):
                    continue
                u = it.get("thumbnail") or it.get("url")
                if u and str(u).startswith("http"):
                    urls.append(str(u))
    except Exception:
        pass
    return urls


def _search_wikipedia_image(query: str) -> list[str]:
    urls: list[str] = []
    try:
        r = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": 2,
                "format": "json",
            },
            headers=HEADERS,
            timeout=4,
        )
        if not r.ok:
            return urls
        hits = r.json().get("query", {}).get("search") or []
        for hit in hits[:2]:
            title = str(hit.get("title") or "").strip()
            if not title:
                continue
            sr = requests.get(
                f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(title.replace(' ', '_'))}",
                headers=HEADERS,
                timeout=4,
            )
            if sr.ok:
                sj = sr.json()
                for key in ("originalimage", "thumbnail"):
                    src = (sj.get(key) or {}).get("source")
                    if src and str(src).startswith("http") and not str(src).lower().endswith(".svg"):
                        urls.append(str(src))
    except Exception:
        pass
    return urls


def _detect_ext(data: bytes, ctype: str) -> str | None:
    if len(data) < 4000:
        return None
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    ct = (ctype or "").lower()
    if "jpeg" in ct or "jpg" in ct:
        return ".jpg"
    if "png" in ct:
        return ".png"
    return None


def _download_one(url: str) -> tuple[bytes, str] | None:
    try:
        r = requests.get(url, headers=HEADERS, timeout=6)
        if not r.ok:
            return None
        ext = _detect_ext(r.content, r.headers.get("content-type", ""))
        if not ext:
            return None
        return r.content, ext
    except Exception:
        return None


def _fetch_image_for_query(query: str, fallback: str, used_urls: set[str]) -> tuple[Path, str] | None:
    clean_q = _clean_query(query, fallback)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    q_hash = hashlib.sha1(clean_q.encode("utf-8")).hexdigest()[:12]

    # Reuse cached image only if distinct query file exists
    for ext in (".jpg", ".png", ".webp"):
        cached = CACHE_DIR / f"{q_hash}{ext}"
        with _URL_LOCK:
            if cached.is_file() and cached.stat().st_size > 4000 and str(cached) not in used_urls:
                used_urls.add(str(cached))
                return cached, ext

    candidates = _search_pexels(clean_q) + _search_openverse(clean_q) + _search_wikipedia_image(clean_q)
    if not candidates and fallback:
        fb_q = _clean_query(fallback, "technology code security")
        candidates = _search_openverse(fb_q) + _search_wikipedia_image(fb_q)

    for url in candidates:
        with _URL_LOCK:
            if url in used_urls:
                continue
            used_urls.add(url)
        res = _download_one(url)
        if res:
            raw, ext = res
            dest = CACHE_DIR / f"{q_hash}{ext}"
            dest.write_bytes(raw)
            return dest, ext
    return None


def populate_storyboard_images(
    proj_dir: Path,
    topic: str,
    storyboard: list[dict[str, Any]],
    on_log: Callable[[str], None] | None = None,
) -> int:
    """Fetch real images for storyboard cuts into proj_dir/assets/ and set sc['image_file']."""
    assets_dir = proj_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    target_indices = [
        i for i, sc in enumerate(storyboard)
        if sc.get("scene_type") != "cta_hero"
    ]
    if not target_indices:
        return 0

    if on_log:
        on_log(f"Fetching real visual proof images for {len(target_indices)} scenes...")

    # Pre-seed candidate pools for topic + unique cut queries in parallel so each cut gets a fast, distinct image
    used_urls: set[str] = set()
    saved_files: list[str] = []

    def _worker(idx: int) -> tuple[int, str] | None:
        sc = storyboard[idx]
        q = str(sc.get("image_query") or topic)
        found = _fetch_image_for_query(q, topic, used_urls)
        if not found:
            return None
        cached_path, ext = found
        out_name = f"cut_{idx}{ext}"
        shutil.copyfile(cached_path, assets_dir / out_name)
        return idx, f"assets/{out_name}"

    ex = ThreadPoolExecutor(max_workers=5)
    try:
        futs = [ex.submit(_worker, i) for i in target_indices]
        try:
            for fut in as_completed(futs, timeout=22):
                try:
                    res = fut.result()
                    if res:
                        idx, rel = res
                        storyboard[idx]["image_file"] = rel
                        saved_files.append(rel)
                except Exception:
                    pass
        except Exception:
            pass
    finally:
        ex.shutdown(wait=False, cancel_futures=True)

    # Backfill any cut that missed with an existing downloaded topic image so no proof cut is empty
    if saved_files:
        for k, idx in enumerate(target_indices):
            if not storyboard[idx].get("image_file"):
                storyboard[idx]["image_file"] = saved_files[k % len(saved_files)]

    if on_log:
        on_log(f"Attached {len(saved_files)} visual proof image(s) to storyboard.")
    return len(saved_files)
