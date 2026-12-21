"""Live social media & YouTube viral topic scanner + Gemini Short-angle synthesizer."""

from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv
from googleapiclient.discovery import build

from app import db, research_ai, youtube_client

BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_PATH = BASE_DIR / "data" / "viral_topics.json"

HTTP_HEADERS = {
    "User-Agent": "CoderPavan-Shorts-ViralRadar/1.0 (+http://127.0.0.1:8000)",
    "Accept": "application/json, application/xml, text/xml;q=0.9",
}


def _fmt_views(num: int) -> str:
    if num >= 1_000_000:
        return f"{num / 1_000_000:.1f}M"
    if num >= 1_000:
        return f"{num / 1_000:.1f}K"
    return str(num)


def _fetch_youtube_viral_shorts(niche: str, query_hint: str = "") -> list[dict[str, Any]]:
    """Query real high-view YouTube Shorts via connected YouTube Data API v3."""
    signals: list[dict[str, Any]] = []
    try:
        creds = youtube_client._load_credentials()
        if not creds or not creds.valid:
            return signals
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        q = (query_hint or "").strip() or f"{niche} shorts explained coding ai security"
        search_resp = (
            yt.search()
            .list(
                part="snippet",
                q=q[:90],
                type="video",
                videoDuration="short",
                order="viewCount",
                maxResults=10,
                relevanceLanguage="en",
            )
            .execute()
        )
        video_ids = [
            it["id"]["videoId"]
            for it in (search_resp.get("items") or [])
            if it.get("id", {}).get("videoId")
        ]
        if not video_ids:
            return signals
        v_resp = yt.videos().list(part="snippet,statistics", id=",".join(video_ids)).execute()
        for item in v_resp.get("items") or []:
            sn = item.get("snippet", {})
            st = item.get("statistics", {})
            views = int(st.get("viewCount") or 0)
            likes = int(st.get("likeCount") or 0)
            vid = item.get("id", "")
            signals.append({
                "source": "YouTube Shorts",
                "title": sn.get("title", ""),
                "metric": f"{_fmt_views(views)} views · {_fmt_views(likes)} likes",
                "views": views,
                "url": f"https://www.youtube.com/shorts/{vid}" if vid else "",
            })
        signals.sort(key=lambda x: x["views"], reverse=True)
    except Exception:
        pass
    return signals[:8]


def _fetch_reddit_hot(query_hint: str = "") -> list[dict[str, Any]]:
    """Fetch trending tech/AI/coding posts from Reddit public JSON feeds."""
    signals: list[dict[str, Any]] = []
    subs = ["technology", "programming", "artificial", "cybersecurity", "webdev"]
    if query_hint.strip():
        try:
            r = requests.get(
                "https://www.reddit.com/search.json",
                params={"q": query_hint.strip(), "sort": "top", "t": "month", "limit": 8},
                headers=HTTP_HEADERS,
                timeout=6,
            )
            if r.ok:
                for ch in (r.json().get("data", {}).get("children") or []):
                    d = ch.get("data", {})
                    ups = int(d.get("ups") or 0)
                    signals.append({
                        "source": f"Reddit r/{d.get('subreddit', 'tech')}",
                        "title": str(d.get("title") or ""),
                        "metric": f"{_fmt_views(ups)} upvotes",
                        "views": ups * 120,
                        "url": f"https://reddit.com{d.get('permalink', '')}",
                    })
        except Exception:
            pass

    for sub in subs[:3]:
        try:
            r = requests.get(
                f"https://www.reddit.com/r/{sub}/top.json?t=week&limit=4",
                headers=HTTP_HEADERS,
                timeout=5,
            )
            if not r.ok:
                continue
            for ch in (r.json().get("data", {}).get("children") or []):
                d = ch.get("data", {})
                ups = int(d.get("ups") or 0)
                if ups < 50:
                    continue
                signals.append({
                    "source": f"Reddit r/{sub}",
                    "title": str(d.get("title") or ""),
                    "metric": f"{_fmt_views(ups)} upvotes",
                    "views": ups * 100,
                    "url": f"https://reddit.com{d.get('permalink', '')}",
                })
        except Exception:
            continue
    return signals[:8]


def _fetch_devto_top() -> list[dict[str, Any]]:
    """Fetch trending developer stories from Dev.to API."""
    signals: list[dict[str, Any]] = []
    try:
        r = requests.get("https://dev.to/api/articles?top=7&per_page=8", headers=HTTP_HEADERS, timeout=5)
        if r.ok:
            for art in r.json():
                rx = int(art.get("public_reactions_count") or 0)
                signals.append({
                    "source": "Dev.to Trending",
                    "title": str(art.get("title") or ""),
                    "metric": f"{rx} reactions",
                    "views": rx * 250,
                    "url": str(art.get("url") or ""),
                })
    except Exception:
        pass
    return signals[:6]


def _fetch_hackernews_top() -> list[dict[str, Any]]:
    """Fetch top Hacker News tech headlines in parallel."""
    signals: list[dict[str, Any]] = []
    try:
        r = requests.get("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=4)
        if not r.ok:
            return signals
        ids = (r.json() or [])[:6]

        def _get_item(item_id: int) -> dict[str, Any] | None:
            try:
                ir = requests.get(f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json", timeout=3)
                if ir.ok:
                    it = ir.json() or {}
                    score = int(it.get("score") or 0)
                    if it.get("title"):
                        return {
                            "source": "Hacker News",
                            "title": str(it["title"]),
                            "metric": f"{score} pts",
                            "views": score * 300,
                            "url": str(it.get("url") or f"https://news.ycombinator.com/item?id={item_id}"),
                        }
            except Exception:
                return None
            return None

        with ThreadPoolExecutor(max_workers=6) as ex:
            for item in ex.map(_get_item, ids):
                if item:
                    signals.append(item)
    except Exception:
        pass
    return signals[:5]


def _fetch_google_trends_india() -> list[dict[str, Any]]:
    """Fetch live Google Trends India RSS topics."""
    signals: list[dict[str, Any]] = []
    try:
        r = requests.get("https://trends.google.com/trending/rss?geo=IN", headers=HTTP_HEADERS, timeout=5)
        if r.ok and r.text:
            root = ET.fromstring(r.text)
            for item in root.findall(".//item")[:6]:
                title_el = item.find("title")
                traffic_el = item.find("{https://trends.google.com/trending/rss}approx_traffic")
                t_txt = title_el.text.strip() if title_el is not None and title_el.text else ""
                tr_txt = traffic_el.text.strip() if traffic_el is not None and traffic_el.text else "Trending"
                if t_txt:
                    signals.append({
                        "source": "Google Trends IN",
                        "title": t_txt,
                        "metric": f"{tr_txt} searches",
                        "views": 500_000,
                        "url": "",
                    })
    except Exception:
        pass
    return signals[:5]


def _fetch_world_tech_business_news() -> list[dict[str, Any]]:
    """Fetch global Tech, AI & Business trending headlines via public Google News RSS."""
    signals: list[dict[str, Any]] = []
    feeds = [
        ("Global AI & Tech News", "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-IN&gl=IN&ceid=IN:en", 350_000),
        ("Global Tech Business", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-IN&gl=IN&ceid=IN:en", 280_000),
    ]
    for src_name, url, base_views in feeds:
        try:
            r = requests.get(url, headers=HTTP_HEADERS, timeout=5)
            if r.ok and r.text:
                root = ET.fromstring(r.text)
                for idx, item in enumerate(root.findall(".//item")[:5]):
                    t_el = item.find("title")
                    l_el = item.find("link")
                    t_txt = t_el.text.strip() if t_el is not None and t_el.text else ""
                    if t_txt:
                        signals.append({
                            "source": src_name,
                            "title": t_txt.rsplit(" - ", 1)[0],
                            "metric": "Global Top Story",
                            "views": max(50_000, base_views - idx * 35_000),
                            "url": l_el.text.strip() if l_el is not None and l_el.text else "",
                        })
        except Exception:
            pass
    return signals[:8]


def collect_live_world_signals(niche: str, query_hint: str = "") -> list[dict[str, Any]]:
    """Gather parallel trending signals from YouTube Shorts, Reddit, Dev.to, Hacker News, Google Trends & Global Tech/Business News."""
    all_signals: list[dict[str, Any]] = []
    ex = ThreadPoolExecutor(max_workers=6)
    try:
        futs = [
            ex.submit(_fetch_youtube_viral_shorts, niche, query_hint),
            ex.submit(_fetch_reddit_hot, query_hint),
            ex.submit(_fetch_devto_top),
            ex.submit(_fetch_hackernews_top),
            ex.submit(_fetch_google_trends_india),
            ex.submit(_fetch_world_tech_business_news),
        ]
        try:
            for fut in as_completed(futs, timeout=8):
                try:
                    all_signals.extend(fut.result() or [])
                except Exception:
                    pass
        except Exception:
            pass
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
    all_signals.sort(key=lambda x: int(x.get("views") or 0), reverse=True)
    return all_signals


def load_cached_viral_topics() -> dict[str, Any]:
    if CACHE_PATH.is_file():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"updated_at": "", "signals": [], "topics": []}


def discover_viral_topics(
    niche: str | None = None,
    language: str | None = None,
    query_hint: str = "",
    count: int = 8,
) -> dict[str, Any]:
    """Scan YouTube Shorts, Reddit, Dev.to, Hacker News & Google Trends IN, then craft viral Short angles."""
    load_dotenv(BASE_DIR / ".env", override=True)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing in .env")

    cfg = db.get_settings()
    eff_niche = (niche or "").strip() or str(cfg.get("niche") or "Coding, AI, Web Security & Practical Tech Explainers")
    eff_lang = (language or "").strip() or str(cfg.get("language") or "hinglish")
    recent_topics = db.list_recent_topics(limit=50)

    all_signals = collect_live_world_signals(eff_niche, query_hint=query_hint)
    signals_block = "\n".join(
        f"- [{s['source']}] {s['title']} ({s['metric']})"
        + (f" | {s['url']}" if s.get("url") else "")
        for s in all_signals[:25]
    ) or "- (No live feed results; rely on proven evergreen million-view tech/AI Shorts patterns.)"

    avoid_block = "\n".join(f"- {t}" for t in recent_topics[:30]) or "- (none)"
    target_count = max(4, min(10, int(count or 8)))

    prompt = f"""
You are a viral YouTube Shorts & Instagram Reels growth strategist specializing in million-view 9:16 tech/AI/coding explainers.

Creator Niche: {eff_niche}
Audience Language: {eff_lang}
Optional Focus Keyword: {query_hint or 'Any high-virality angle in this niche'}

LIVE SOCIAL MEDIA & YOUTUBE VIRAL SIGNALS COLLECTED RIGHT NOW:
{signals_block}

Already covered topics (DO NOT duplicate these):
{avoid_block}

Task:
Using the live social signals above AND proven million-view Shorts psychology (fear of loss, hidden hacker/security tricks, surprising myths, 10x AI productivity hacks, big brand architecture secrets), generate {target_count} ultra-clickable Short video topics.

Rules:
- Each topic MUST feel like a real 100K–5M+ view Short/Reel format.
- When inspired by one of the live signals above, reference that exact real platform & metric in "platform_signal" and include its "ref_url" if present; otherwise mark it clearly as "Proven Viral Pattern" with honest potential like "100K–1M+ Potential".
- Write hooks in crisp {eff_lang} style (Roman script if hinglish/hindi) that stop scrolling in 1-4 seconds!

Return ONLY valid JSON:
{{
  "topics": [
    {{
      "topic": "Short punchy topic title (max 10 words)",
      "hook": "1-4 second scroll-stopping opening spoken line",
      "why_viral": "1 concise sentence explaining why audience shares/watches till the end",
      "platform_signal": "e.g. YouTube Shorts · 1.8M views OR Reddit r/programming · 3.2K upvotes",
      "est_potential": "500K - 2M+ views",
      "viral_score": 95,
      "ref_url": ""
    }}
  ]
}}
""".strip()

    parsed = research_ai._call_gemini_json(api_key, prompt, temperature=0.85)
    raw_topics = parsed.get("topics") or []
    cleaned_topics: list[dict[str, Any]] = []
    for item in raw_topics[:target_count]:
        topic = str(item.get("topic") or "").strip()
        if not topic:
            continue
        cleaned_topics.append({
            "topic": topic,
            "hook": str(item.get("hook") or "").strip(),
            "why_viral": str(item.get("why_viral") or "").strip(),
            "platform_signal": str(item.get("platform_signal") or "Social Trend Radar").strip(),
            "est_potential": str(item.get("est_potential") or "100K - 1M+ views").strip(),
            "viral_score": int(item.get("viral_score") or 90),
            "ref_url": str(item.get("ref_url") or "").strip(),
        })

    result = {
        "updated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "signals": all_signals[:18],
        "topics": cleaned_topics,
    }
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    db.add_log(f"Viral Radar scanned {len(all_signals)} live social signals -> generated {len(cleaned_topics)} viral Short topics.")
    return result
