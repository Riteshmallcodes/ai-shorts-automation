"""Scene planning and Genuine Cinema Studio 9:16 HyperFrames director (synthesized from 14 open-source video repos)."""

import html
import json
import math
import os
import re
import wave
from pathlib import Path

ROUTES = {
    "guide": (
        "Open on a real-world atmospheric hook, uncover hidden evidence with a highlighted doc card, demonstrate the exact setting in a zooming phone UI, and close with crisp numbered safety rules.",
        "opener evidence openscreen split rules closer",
    ),
    "contrast": (
        "Open on a bold relatable trap, contrast Threat vs Safe split photography, show evidence + interactive UI fix, and end cleanly.",
        "opener split evidence openscreen rules closer",
    ),
    "journey": (
        "Follow data/action end-to-end: atmospheric opener, live phone/browser camera zoom, highlighted mechanism card, real-world contrast, and clear takeaway.",
        "opener openscreen evidence split rules closer",
    ),
    "checklist": (
        "Expose the common mistake right away, inspect the hidden risk on a document highlight, zoom into the real setting fix, and deliver 3 clean rules.",
        "opener evidence split openscreen rules closer",
    ),
    "editorial": (
        "Start with raw kinetic cinema typography over dark B-roll, unpack real evidence, contrast unsafe vs safe behavior, zoom onto action, and close cleanly.",
        "opener evidence split rules openscreen closer",
    ),
    "evidence": (
        "Start on red field-check warning, prove the hidden cause with glowing marker highlight, contrast risk vs safe route, and show exact UI step.",
        "opener evidence openscreen split rules closer",
    ),
}

_WORLD_ALIASES = {
    "stamp": "opener",
    "type": "evidence",
    "compare": "split",
    "phone": "openscreen",
    "steps": "rules",
    "flow": "rules",
    "photo": "photo",
    "end": "closer",
    "opener": "opener",
    "evidence": "evidence",
    "split": "split",
    "openscreen": "openscreen",
    "rules": "rules",
    "closer": "closer",
}


def choose(topic, video_id, recent=(), mode=None):
    mode = (mode or os.getenv("CP_FORMAT", "auto")).lower().strip()
    if mode == "legacy" or mode in ROUTES:
        return mode
    if mode != "auto":
        raise ValueError("CP_FORMAT must be auto, legacy or " + ", ".join(ROUTES))
    t = topic.lower()
    preferred = next(
        (
            k
            for k, terms in [
                ("contrast", r"\b(vs|versus|difference|compare|better|old|new)\b"),
                ("guide", r"\b(settings?|app|website|login|portal|enable|disable|tutorial|download|save|phone|browser|usb|wifi|wi-fi)\b"),
                ("journey", r"\b(cloud|network|dns|packet|server|internet|upi|battery)\b"),
                ("checklist", r"\b(tips|steps|checklist|habits|tricks|tools|websites|rules)\b"),
                ("evidence", r"\b(error|failed|bug|slow|stuck|hack|scam|otp|leak|fraud|danger)\b"),
            ]
            if re.search(terms, t)
        ),
        "editorial",
    )
    keys = list(ROUTES)
    start = int(video_id) % len(keys)
    return next(k for k in [preferred] + keys[start:] + keys[:start] if k not in list(recent)[:3])


def recent_formats(rows):
    return [
        s[0]["cp_format"]
        for row in rows
        if (s := row.get("storyboard")) and isinstance(s, list) and isinstance(s[0], dict) and s[0].get("cp_format") in ROUTES
    ][:3]


def assign(board, fmt):
    if fmt == "legacy":
        return
    seq = ROUTES[fmt][1].split()
    seen = []
    for i, s in enumerate(board):
        suggested = _WORLD_ALIASES.get(str(s.get("world") or s.get("layout") or "").strip().lower(), "")
        kind = seq[i % len(seq)]
        if i == 0:
            kind = "opener"
        elif i == len(board) - 1:
            kind = "closer"
        elif s.get("photo_ref"):
            kind = "photo"
        else:
            if suggested in ("evidence", "split", "openscreen", "rules") and suggested not in seen[-2:]:
                kind = suggested
            if kind in seen[-2:]:
                kind = next((k for k in ("evidence", "openscreen", "split", "rules") if k not in seen[-2:]), kind)
        rows = s.get("card_lines") or []
        if kind == "split" and len(rows) < 2:
            kind = next((x for x in ("evidence", "openscreen", "rules") if x not in seen[-2:]), "evidence")
        s.update(cp_format=fmt, cp_layout=kind, world=kind)
        seen.append(kind)


def windows(board, lines, duration, wav):
    if not lines or len(lines) != len(board):
        raise ValueError("Speech and storyboard counts differ")
    with wave.open(str(wav), "rb") as f:
        if abs(f.getnframes() / f.getframerate() - duration) > 0.35:
            raise ValueError("Narration duration mismatch")
        if f.getsampwidth() != 2:
            raise ValueError("Expected PCM16 narration")
        import array

        samples = array.array("h", f.readframes(f.getnframes()))
        if max(map(abs, samples), default=0) < 64:
            raise ValueError("Narration is silent")
    times = [0.0] + [float(l["start"]) - 0.05 for l in lines[1:]] + [duration]
    if not all(math.isfinite(t) for t in times) or any(b - a < 0.5 for a, b in zip(times, times[1:])):
        raise ValueError("Invalid or overlapping cuts")
    return [(a, b, bool(s.get("danger"))) for a, b, s in zip(times, times[1:], board)]


def chunks(line, start, end):
    out = []
    for p in line.get("phrases") or [line]:
        words = str(p.get("text") or "").split()
        if not words:
            continue
        a = max(start, float(p.get("start", start)), out[-1][1] if out else start)
        b = min(end, float(p.get("end", end)))
        if b <= a:
            continue
        parts = []
        for w in words:
            if not parts or len(parts[-1]) >= 4 or len(" ".join(parts[-1] + [w])) > 28:
                parts.append([])
            parts[-1].append(w)
        if len(parts) >= 2 and len(parts[-1]) == 1:
            both = parts[-2] + parts[-1]
            mid = (len(both) + 1) // 2
            parts[-2], parts[-1] = both[:mid], both[mid:]
        for j, part in enumerate(parts):
            out.append((a + (b - a) * j / len(parts), a + (b - a) * (j + 1) / len(parts), " ".join(part)))
    return out


def esc(s):
    return html.escape(str(s), quote=True)


def _bg_layer(rel: str, cls_extra: str = "") -> str:
    if rel:
        return f'<img class="bg-photo {cls_extra}" data-layout-allow-overflow src="{esc(rel)}" alt="" />'
    return (
        f'<div class="bg-photo {cls_extra}" data-layout-allow-overflow '
        f'style="background:radial-gradient(circle at 50% 35%, #1e293b 0%, #07080d 78%);"></div>'
    )


def _opener_headline_html(sc: dict, fallback_title: str) -> str:
    raw = str(sc.get("big_word") or sc.get("card_title") or fallback_title or "WAKE UP!").strip()
    words = [w for w in raw.split() if w]
    if len(words) >= 2:
        split_at = max(1, len(words) // 2)
        top = esc(" ".join(words[:split_at]).upper())
        bot = esc(" ".join(words[split_at:]).upper())
        return f"{top}.<br/><span>{bot}</span>"
    line2 = esc(str(sc.get("sub_badge") or "CHECK NOW").upper())
    return f"{esc(raw.upper())}<br/><span>{line2}</span>"


def render(dest, idx, sc, spoken_line, dur, theme, font_css, t_start, phrases, show_subtitles, photo_assets, total_dur=None):
    raw_kind = str(sc.get("world") or sc.get("cp_layout") or "evidence").strip().lower()
    kind = _WORLD_ALIASES.get(raw_kind, "evidence")
    cid = f"scene_{idx:02d}"
    root = f"cp{idx}"

    assets = photo_assets or {}
    bg_main = (assets.get("bg_main") or {}).get("rel") or ""
    bg_payoff = (assets.get("bg_payoff") or {}).get("rel") or bg_main
    uploaded_photo = assets.get(sc.get("photo_ref") or "")
    if kind == "photo" and not uploaded_photo:
        kind = "evidence"

    title = esc(sc.get("card_title") or sc.get("big_word") or "Quick Check")
    raw_lines = [str(x).strip() for x in (sc.get("card_lines") or [spoken_line]) if str(x).strip()]
    while len(raw_lines) < 2:
        raw_lines.append(str(sc.get("sub_badge") or "Verify Before Trusting"))
    lines = [esc(x) for x in raw_lines[:3]]

    danger = bool(sc.get("danger"))
    accent = "#ef4444" if danger else "#10b981"
    tag = esc((sc.get("badge") or ("WARNING" if danger else "TECH CHECK")).upper()[:22])
    sub_tag = esc((sc.get("sub_badge") or f"BEAT {idx + 1:02d}").upper()[:22])
    handle = esc(sc.get("handle") or "@abcd_coder")

    cursor_svg = (
        '<svg class="os-cursor" viewBox="0 0 64 64">'
        '<path d="M16 10 L50 30 L34 35 L42 52 L34 56 L26 38 L16 48 Z" '
        'fill="#ffffff" stroke="#0f172a" stroke-width="4" stroke-linejoin="round"/></svg>'
    )

    if kind == "opener":
        pill_cls = "k-pill" if danger else "k-pill safe"
        pill_bg = "#ef4444" if danger else "#fde047"
        headline_html = _opener_headline_html(sc, title)
        k_size = 86 if len(raw_lines[0]) < 24 else 72
        inner = (
            f"{_bg_layer(bg_main)}"
            '<div class="vignette"></div><div class="grain"></div>'
            f'<div class="top-mark"><span class="rec-dot"><i></i> {tag}</span><span>00:00</span></div>'
            f'<div class="opener-wrap">'
            f'<div class="{pill_cls}" style="background:{pill_bg};">{sub_tag}</div>'
            f'<div class="k-big" style="font-size:{k_size}px;">{headline_html}</div>'
            f"</div>"
        )
        motion_js = (
            f'tl.fromTo("#{root} .bg-photo",{{scale:1.0}},{{scale:1.12,duration:{dur:.3f},ease:"none"}},0);'
            f'tl.fromTo("#{root} .k-pill",{{y:-28,opacity:0}},{{y:0,opacity:1,duration:0.28,ease:"power3.out"}},0.05);'
            f'tl.fromTo("#{root} .k-big",{{y:44,opacity:0}},{{y:0,opacity:1,duration:0.36,ease:"power3.out"}},0.14);'
        )

    elif kind == "evidence":
        neutral_rows = "".join(f'<div class="doc-row">{row}</div>' for row in lines[:-1])
        highlight_row = lines[-1]
        inner = (
            f"{_bg_layer(bg_main)}"
            '<div class="vignette" style="background:rgba(7,8,13,0.78);"></div><div class="grain"></div>'
            f'<div class="top-mark"><span>{tag}</span><span>{sub_tag}</span></div>'
            f'<div class="doc-card">'
            f'<div class="doc-kicker">{sub_tag}</div>'
            f'<div class="doc-title">{title}</div>'
            f'<div class="doc-list">{neutral_rows}'
            f'<div class="hl-wrap"><div class="hl-bar"></div><span>{highlight_row}</span></div>'
            f"</div></div>"
        )
        motion_js = (
            f'tl.fromTo("#{root} .bg-photo",{{scale:1.08}},{{scale:1.0,duration:{dur:.3f},ease:"none"}},0);'
            f'tl.fromTo("#{root} .doc-card",{{rotation:-2.4,y:44,opacity:0}},{{rotation:-1.0,y:0,opacity:1,duration:0.38,ease:"power3.out"}},0);'
            f'tl.fromTo("#{root} .hl-bar",{{scaleX:0}},{{scaleX:1,duration:0.52,ease:"power2.out"}},0.40);'
        )

    elif kind == "split":
        lbl_bad = esc((sc.get("left_label") or "RISK ZONE").upper())
        lbl_good = esc((sc.get("right_label") or "SAFE ROUTE").upper())
        inner = (
            '<div class="split-wrap">'
            '<div class="split-half">'
            f'{_bg_layer(bg_main, "sp-bg1")}<div class="split-tint-bad"></div>'
            f'<div class="sp-top"><span class="sp-badge bad">{lbl_bad}</span><div class="sp-text">{lines[0]}</div></div>'
            "</div>"
            '<div class="sp-div"></div>'
            '<div class="split-half">'
            f'{_bg_layer(bg_payoff, "sp-bg2")}<div class="split-tint-good"></div>'
            f'<div class="sp-bot"><span class="sp-badge good">{lbl_good}</span><div class="sp-text">{lines[1]}</div></div>'
            "</div></div>"
            '<div class="grain"></div>'
        )
        motion_js = (
            f'tl.fromTo("#{root} .sp-bg1",{{scale:1.0}},{{scale:1.10,duration:{dur:.3f},ease:"none"}},0);'
            f'tl.fromTo("#{root} .sp-bg2",{{scale:1.09}},{{scale:1.0,duration:{dur:.3f},ease:"none"}},0);'
            f'tl.fromTo("#{root} .sp-top",{{x:-46,opacity:0}},{{x:0,opacity:1,duration:0.34,ease:"power2.out"}},0.04);'
            f'tl.fromTo("#{root} .sp-bot",{{x:46,opacity:0}},{{x:0,opacity:1,duration:0.34,ease:"power2.out"}},0.24);'
            f'tl.fromTo("#{root} .sp-div",{{scaleX:0}},{{scaleX:1,duration:0.38,ease:"power2.out"}},0.12);'
        )

    elif kind == "openscreen":
        opt1 = lines[0]
        opt2 = lines[1] if len(lines) > 2 else "Auto Check"
        target_opt = lines[-1]
        active_cls = "os-opt danger-active" if danger else "os-opt active"
        inner = (
            f"{_bg_layer(bg_main)}"
            '<div class="vignette" style="background:rgba(7,8,13,0.82);"></div><div class="grain"></div>'
            f'<div class="top-mark"><span>{tag}</span><span>{sub_tag}</span></div>'
            '<div class="os-viewport"><div class="os-stage"><div class="os-device">'
            '<div class="os-notch"></div>'
            f'<div class="os-eyebrow">{sub_tag}</div>'
            f'<div class="os-title">{title}</div>'
            '<div class="os-opts">'
            f'<div class="os-opt"><span>{opt1}</span><span>○</span></div>'
            f'<div class="os-opt"><span>{opt2}</span><span>○</span></div>'
            f'<div class="{active_cls}"><span>{target_opt}</span><span>●</span><div class="tap-ring"></div></div>'
            "</div></div>"
            f"{cursor_svg}"
            "</div></div>"
        )
        tap_at = round(min(dur * 0.50, max(0.75, dur * 0.45)), 3)
        motion_js = (
            f'tl.fromTo("#{root} .bg-photo",{{scale:1.0}},{{scale:1.08,duration:{dur:.3f},ease:"none"}},0);'
            f'tl.fromTo("#{root} .os-stage",{{scale:0.94,y:24,opacity:0}},{{scale:1.0,y:0,opacity:1,duration:0.34,ease:"power2.out"}},0);'
            f'tl.to("#{root} .os-stage",{{scale:1.15,y:-24,duration:0.82,ease:"power3.inOut"}},0.42);'
            f'tl.fromTo("#{root} .os-cursor",{{x:96,y:96,opacity:0}},{{x:0,y:0,opacity:1,duration:0.38,ease:"power2.out"}},0.34);'
            f'tl.fromTo("#{root} .tap-ring",{{scale:0.3,opacity:1}},{{scale:1.65,opacity:0,duration:0.52}},{tap_at:.3f});'
        )

    elif kind == "rules":
        borders = ("#34d399", "#22d3ee", "#fde047")
        rule_html = "".join(
            f'<div class="rule-p" style="border-left:10px solid {borders[j % 3]};">'
            f'<b style="color:{borders[j % 3]};">{j + 1:02d}</b><span>{row}</span></div>'
            for j, row in enumerate(lines[:3])
        )
        inner = (
            f"{_bg_layer(bg_payoff)}"
            '<div class="vignette" style="background:rgba(7,8,13,0.68);"></div><div class="grain"></div>'
            f'<div class="top-mark"><span>{tag}</span><span>{sub_tag}</span></div>'
            f'<div class="rules-wrap"><div class="rules-title">{title}</div>{rule_html}</div>'
        )
        motion_js = (
            f'tl.fromTo("#{root} .bg-photo",{{scale:1.02}},{{scale:1.10,duration:{dur:.3f},ease:"none"}},0);'
            f'tl.fromTo("#{root} .rule-p",{{x:-42,opacity:0}},{{x:0,opacity:1,duration:0.32,stagger:0.16,ease:"power2.out"}},0.08);'
        )

    elif kind == "photo":
        inner = (
            f"{_bg_layer(bg_main)}"
            '<div class="vignette" style="background:rgba(7,8,13,0.78);"></div><div class="grain"></div>'
            f'<div class="top-mark"><span>{tag}</span><span>{sub_tag}</span></div>'
            f'<div class="photo-stage"><img src="{esc(uploaded_photo["rel"])}" alt="" /></div>'
        )
        motion_js = (
            f'tl.fromTo("#{root} .bg-photo",{{scale:1.0}},{{scale:1.08,duration:{dur:.3f},ease:"none"}},0);'
            f'tl.fromTo("#{root} .photo-stage",{{scale:0.93,opacity:0}},{{scale:1.0,opacity:1,duration:0.36,ease:"power2.out"}},0);'
            f'tl.to("#{root} .photo-stage img",{{scale:1.05,duration:{dur * 0.78:.3f},ease:"sine.inOut"}},0.25);'
        )

    else:
        # closer (YouTube Subscribe Coder Pavan OR Instagram Follow @abcd_coder)
        cta_btn = str(sc.get("cta_label") or ("FOLLOW NOW" if "@" in str(sc.get("handle") or "") else "SUBSCRIBE NOW"))
        if "SUBSCRIBE" in tag or "FOLLOW" in tag:
            cta_btn = tag if "NOW" in tag else f"{tag} NOW"
        eyebrow = esc(sc.get("cta_eyebrow") or "SAVE THIS REEL")
        inner = (
            f"{_bg_layer(bg_payoff)}"
            '<div class="vignette" style="background:radial-gradient(circle at 50% 48%, rgba(15,23,42,0.72) 0%, rgba(4,6,12,0.95) 85%);"></div>'
            '<div class="grain"></div>'
            f'<div class="outro-box">'
            '<div class="outro-check">✓</div>'
            f'<div class="outro-eyebrow">{eyebrow}</div>'
            f'<div class="outro-handle">{handle}</div>'
            f'<div class="outro-btn">{esc(cta_btn)}</div>'
            f"</div>"
        )
        motion_js = (
            f'tl.fromTo("#{root} .bg-photo",{{scale:1.0}},{{scale:1.08,duration:{dur:.3f},ease:"none"}},0);'
            f'tl.fromTo("#{root} .outro-box",{{scale:0.90,opacity:0}},{{scale:1.0,opacity:1,duration:0.38,ease:"back.out(1.4)"}},0);'
        )

    cues = chunks({"text": spoken_line, "phrases": phrases}, t_start, t_start + dur) if show_subtitles else []
    caps_html = []
    caps_js = []
    for j, (a, b, txt) in enumerate(cues):
        words = txt.split()
        hit = next((q for q, w in enumerate(words) if len(w) > 3), 0)
        styled = " ".join(f"<em>{esc(w)}</em>" if q == hit else esc(w) for q, w in enumerate(words))
        cap_id = f"{root}c{j}"
        caps_html.append(f'<div class="cap" id="{cap_id}">{styled}</div>')
        dt_a = max(0.0, a - t_start)
        dt_b = max(dt_a + 0.12, b - t_start)
        caps_js.append(
            f'tl.fromTo("#{cap_id}",{{opacity:0,scale:0.93}},{{opacity:1,scale:1,duration:0.12,ease:"power2.out"}},{dt_a:.4f})'
            f'.set("#{cap_id}",{{opacity:0}},{dt_b:.4f});'
        )

    span = float(total_dur) if total_dur and total_dur > dur else (t_start + dur)
    if idx > 0 and t_start == 0.0 and span > dur:
        tr_a = max(0.0, 1.0 - dur / max(0.1, span))
        tr_b = 1.0
    else:
        tr_a = max(0.0, min(1.0, t_start / max(0.1, span)))
        tr_b = max(tr_a, min(1.0, (t_start + dur) / max(0.1, span)))
    css = Path(__file__).with_name("shorts_director.css").read_text(encoding="utf8").replace(".FRAME", "#" + root)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(
        f"""<template><style>{font_css}{css}</style>
  <div data-composition-id="{cid}" data-width="1080" data-height="1920" id="{root}" style="--accent:{accent}">
    {inner}
    {''.join(caps_html)}
    <div class="track"></div>
  </div>
  <script>
    const tl=gsap.timeline({{paused:true}});
    {motion_js}
    {''.join(caps_js)}
    tl.fromTo("#{root} .track",{{scaleX:{tr_a:.4f}}},{{scaleX:{tr_b:.4f},duration:{dur:.3f},ease:"none"}},0);
    window.__timelines["{cid}"]=tl;
  </script>
</template>""",
        encoding="utf8",
    )


def check_export(path, expected, env):
    import subprocess

    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        env=env,
    )
    meta = json.loads(raw)
    streams = {s["codec_type"]: s for s in meta["streams"]}
    video = streams.get("video", {})
    audio = streams.get("audio", {})
    if not audio or not video:
        raise ValueError("Expected both video and audio")
    if (video["width"], video["height"]) != (1080, 1920):
        raise ValueError("Expected portrait 1080x1920")
    for stream in [meta["format"], video, audio]:
        if abs(float(stream.get("duration", 0)) - expected) > 0.4:
            raise ValueError("Export duration disagrees with timeline")
    return {
        "seconds": float(meta["format"]["duration"]),
        "vcodec": video["codec_name"],
        "acodec": audio["codec_name"],
        "hz": audio["sample_rate"],
    }
