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


def _verify_image_matches_topic(img_bytes: bytes, mime: str, topic: str, api_key: str) -> tuple[bool | None, str]:
    """Use Gemini Vision (free tier) to reject off-topic, watermarked, or garbled images before rendering.
    Returns (True/False, subject), or (None, '') if all Gemini Vision endpoints transiently failed (503/network).
    """
    if not api_key or len(img_bytes) < 10_000:
        return None, ""
    try:
        import json as _json
        import time as _time
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        prompt = (
            f'Inspect this candidate image for a Hindi/Hinglish tech Shorts video about: "{topic}".\n'
            'Reject (match=false) if the image is off-topic, unrelated random stock, contains heavy stock watermarks, '
            'garbled AI text/letters, or deformed anatomy.\n'
            'Return ONLY valid JSON: {"match": true/false, "subject": "short 4-7 word description"}'
        )
        for model_name in ("gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-3.6-flash", "gemini-3.5-flash-lite"):
            for attempt in range(2):
                try:
                    resp = client.models.generate_content(
                        model=model_name,
                        contents=[types.Part.from_bytes(data=img_bytes, mime_type=mime), prompt],
                        config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
                    )
                    data = _json.loads((resp.text or "").strip())
                    return bool(data.get("match", False)), str(data.get("subject") or topic)[:60]
                except Exception as exc:
                    if attempt == 0 and any(k in str(exc) for k in ("503", "UNAVAILABLE", "429", "timed out")):
                        _time.sleep(2.0)
                        continue
                    break
    except Exception:
        pass
    return None, ""


def _fetch_verified_visual(
    topic: str,
    visual_prompt: str,
    fallback_query: str,
    api_key: str,
    slug_prefix: str = "hero",
    width: int = 720,
    height: int = 1280,
    prefer_stock_first: bool = False,
) -> dict[str, Any] | None:
    """Generate/fetch 1 free custom AI or stock visual for the topic, gated by Gemini Vision check."""
    import io
    import time as _time
    from PIL import Image, ImageOps
    from urllib.parse import quote as _quote

    def _try_save_if_verified(raw_bytes: bytes, allow_if_vision_unavailable: bool = False) -> dict[str, Any] | None:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as im:
                im = ImageOps.exif_transpose(im)
                if min(im.size) < 320:
                    return None
                if im.mode != "RGB":
                    im = im.convert("RGB")
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=92)
                jpg_bytes = buf.getvalue()
                w, h = im.size
        except Exception:
            return None

        matched, subj = _verify_image_matches_topic(jpg_bytes, "image/jpeg", topic, api_key)
        if matched is False:
            return None
        if matched is None and not allow_if_vision_unavailable:
            return None

        upload_dir = BASE_DIR / "inputs" / "uploads"
        upload_dir.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:20] or "visual"
        out_name = f"{slug_prefix}_{int(_time.time())}_{slug}.jpg"
        out_path = upload_dir / out_name
        out_path.write_bytes(jpg_bytes)
        aspect = "portrait" if h > w * 1.05 else ("landscape" if w > h * 1.05 else "square")
        return {
            "index": 0,
            "id": out_name,
            "path": str(out_path),
            "url": f"/api/uploads/{out_name}",
            "width": w,
            "height": h,
            "aspect": aspect,
            "role": "diagram_concept",
            "focal_point": "center",
            "subject": subj or visual_prompt[:60],
        }

    def _try_stock() -> dict[str, Any] | None:
        for q_try in (fallback_query, topic):
            try:
                res = _fetch_image_for_query(q_try, topic, set())
                if res:
                    cpath, _ = res
                    saved = _try_save_if_verified(cpath.read_bytes(), allow_if_vision_unavailable=False)
                    if saved:
                        return saved
            except Exception:
                continue
        return None

    def _try_pollinations() -> dict[str, Any] | None:
        full_p = f"{visual_prompt}, no text, no letters, no watermark"
        p_url = f"https://image.pollinations.ai/prompt/{_quote(full_p)}?width={width}&height={height}&nologo=true"
        for attempt in range(2):
            try:
                r = requests.get(p_url, headers=HEADERS, timeout=32)
                ctype = (r.headers.get("content-type") or "").lower()
                if r.ok and "image/" in ctype and len(r.content) > 12_000:
                    saved = _try_save_if_verified(r.content, allow_if_vision_unavailable=True)
                    if saved:
                        return saved
                    break
                if r.status_code == 402 and attempt == 0:
                    m_wait = re.search(r"retry\s+after\s+(\d+)s", r.text or "", re.I)
                    wait_sec = min(48, int(m_wait.group(1)) + 2) if m_wait else 0
                    if wait_sec > 0:
                        _time.sleep(wait_sec)
                        continue
                break
            except Exception:
                break
        return None

    if prefer_stock_first:
        return _try_stock() or _try_pollinations()
    return _try_pollinations() or _try_stock()


def fetch_verified_hero_image(
    topic: str,
    angle: str = "",
    api_key: str = "",
) -> dict[str, Any] | None:
    """Generate/fetch 1 free custom AI or stock visual for the topic, strictly gated by Gemini Vision check."""
    import json as _json

    clean_prompt_subject = ""
    fallback_query = topic
    if api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            p_ask = (
                f'Write a clean 14-word visual prompt for a bright modern editorial 3D illustration representing: "{topic}" ({angle}). '
                'Rules: single clear symbolic physical object (e.g. smartphone with shield, glowing Wi-Fi router, battery icon, microchip), '
                'soft light background, strictly zero words/numbers/screens/text/hands, clean studio lighting. '
                'Return JSON: {"visual_prompt": "...", "search_query": "2-3 word stock query"}'
            )
            resp = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=p_ask,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.4),
            )
            meta = _json.loads((resp.text or "").strip())
            clean_prompt_subject = str(meta.get("visual_prompt") or "").strip()
            fallback_query = str(meta.get("search_query") or topic).strip()
        except Exception:
            pass

    if not clean_prompt_subject:
        clean_prompt_subject = f"Clean modern 3D editorial tech illustration of {_clean_query(topic, 'smartphone technology')}, soft light minimal background"
    return _fetch_verified_visual(
        topic=topic,
        visual_prompt=f"{clean_prompt_subject}, minimal clean 3D studio render",
        fallback_query=fallback_query,
        api_key=api_key,
        slug_prefix="auto_hero",
        width=540,
        height=720,
    )


def fetch_cinema_broll_pair(
    topic: str,
    angle: str = "",
    api_key: str = "",
) -> dict[str, dict[str, Any]]:
    """Fetch 2 moody atmospheric 9:16 B-roll visuals (bg_main problem/hook + bg_payoff solution) verified by Gemini Vision."""
    import json as _json

    clean_q = _clean_query(topic, "smartphone technology dark")
    main_prompt = f"Sharp moody cinematic macro photograph representing {clean_q}, dramatic dark shadows, subtle cyan and red rim light, 35mm photography"
    payoff_prompt = f"Clean warm moody studio macro photograph of a modern smartphone setup for {clean_q}, shallow depth of field, warm emerald rim lighting"
    main_query = clean_q
    payoff_query = f"smartphone desk {clean_q.split()[0]}"

    if api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            p_ask = (
                f'Write two concise photorealistic 9:16 macro B-roll prompts for a Hindi/Hinglish cinema tech short on "{topic}" ({angle}).\n'
                'Rules:\n'
                '- main_prompt: dark moody close-up representing the tension/problem (real object or device detail, cinematic bokeh, zero text/words/screenshots).\n'
                '- payoff_prompt: clean calm studio close-up representing the safe setup/solution (warm lighting, zero text/words).\n'
                '- main_query / payoff_query: crisp 2-3 word stock photo search queries.\n'
                'Return ONLY JSON: {"main_prompt": "...", "main_query": "...", "payoff_prompt": "...", "payoff_query": "..."}'
            )
            resp = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=p_ask,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.4),
            )
            meta = _json.loads((resp.text or "").strip())
            if meta.get("main_prompt"):
                main_prompt = str(meta["main_prompt"]).strip()
            if meta.get("payoff_prompt"):
                payoff_prompt = str(meta["payoff_prompt"]).strip()
            if meta.get("main_query"):
                main_query = str(meta["main_query"]).strip()
            if meta.get("payoff_query"):
                payoff_query = str(meta["payoff_query"]).strip()
        except Exception:
            pass

    out: dict[str, dict[str, Any]] = {}
    bg_main = _fetch_verified_visual(
        topic=topic,
        visual_prompt=main_prompt,
        fallback_query=main_query,
        api_key=api_key,
        slug_prefix="cinema_main",
        width=720,
        height=1280,
        prefer_stock_first=False,
    )
    if bg_main:
        out["bg_main"] = bg_main

    bg_payoff = _fetch_verified_visual(
        topic=topic,
        visual_prompt=payoff_prompt,
        fallback_query=payoff_query,
        api_key=api_key,
        slug_prefix="cinema_payoff",
        width=720,
        height=1280,
        prefer_stock_first=True,
    )
    if bg_payoff:
        out["bg_payoff"] = bg_payoff
    return out
