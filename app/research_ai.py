"""AI Topic Researcher, Hinglish/Hindi/English Scriptwriter, and Storyboard Planner."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

from app.shorts_director import ROUTES
from google import genai
from google.genai import types

GEMINI_TEXT_MODELS = (
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
)

SCENE_TYPES = (
    "hook_headline",
    "photo_showcase",
    "browser_type",
    "ai_prompt_box",
    "website_build",
    "chat_edit",
    "deploy_publish",
    "terminal_live",
    "devtools_inspect",
    "database_table",
    "network_packet",
    "stat_counter",
    "split_vs",
    "cta_subscribe",
)


def _call_gemini_json(
    api_key: str,
    prompt: str,
    temperature: float = 0.8,
    image_paths: list[str] | None = None,
) -> dict[str, Any]:
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing in .env")
    client = genai.Client(api_key=api_key)
    last_exc: Exception | None = None

    contents: Any = prompt
    if image_paths:
        parts: list[Any] = []
        for p_str in image_paths[:4]:
            p = Path(p_str)
            if p.is_file():
                mime = "image/png" if p.suffix.lower() == ".png" else ("image/webp" if p.suffix.lower() == ".webp" else "image/jpeg")
                parts.append(types.Part.from_bytes(data=p.read_bytes(), mime_type=mime))
        parts.append(prompt)
        contents = parts

    for model_name in GEMINI_TEXT_MODELS:
        for attempt in range(3):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=temperature,
                    ),
                )
                raw = (resp.text or "").strip()
                if raw:
                    return json.loads(raw)
            except Exception as exc:
                last_exc = exc
                msg = str(exc)
                transient = any(k in msg for k in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "11001", "getaddrinfo", "timed out", "Connection"))
                if transient and attempt < 2:
                    time.sleep(3 * (attempt + 1))
                    continue
                break

    raise RuntimeError(f"Gemini request failed across models: {last_exc}")


def research_fresh_topic(
    niche: str,
    language: str,
    recent_topics: list[str],
    api_key: str,
    slot_pillar: str = "",
    live_signals: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Evaluate global Tech/AI/Business social signals, score view potential (APV 80%+, Shares/Saves), and return #1 winner."""
    avoid_block = "\n".join(f"- {t}" for t in recent_topics[:45]) or "- (none yet)"
    sig_lines = "\n".join(
        f"- [{s.get('source', 'Web')}] {s.get('title', '')} ({s.get('metric', '')})"
        for s in (live_signals or [])[:18]
    ) or "- (Use evergreen high-virality global Tech, AI & Business explainers)"
    pillar_hint = slot_pillar.strip() or "Tech Facts / Coding Mistakes / AI & Technology / Business Tech"

    prompt = f"""
You are an elite global YouTube Shorts & Instagram Reels growth strategist (targeting 80%+ Average Percentage Viewed, 70%+ Stayed-to-Watch, 2%+ Saves & Shares).

Parameters:
- Niche: {niche}
- Audience Language: {language}
- Current Time-Slot Pillar Focus: {pillar_hint}

LIVE WORLD SOCIAL MEDIA SIGNALS (Tech, AI, Business, Coding, Trends):
{sig_lines}

Already covered topics (DO NOT repeat or closely duplicate):
{avoid_block}

Task:
1. Brainstorm 3 MASS-APPEAL candidate topics tailored to "{pillar_hint}" that everyday Indian smartphone users, students, AND tech/coding audiences will immediately STOP scrolling for, SAVE, and SHARE with friends.
   - Prefer concrete, actionable, relatable hooks (e.g., hidden Android/Chrome setting, fake UPI/OTP/QR scam red flag, specific real free AI tool trick, how WhatsApp/YouTube/Wi-Fi works behind the scenes) OVER dry backend developer trivia unless the pillar specifically asks for security/coding bugs.
   - Never fabricate unverified news, fake pricing, or government scheme promises.
2. Score each candidate on View Potential (0-100) across:
   - 0-2s Hook Curiosity Gap (instant "Wait, really?!" reaction for mass viewers)
   - Single Clear Concept (explainable with concrete example/setting in 30-35 sec)
   - Save & Share Trigger (viewer wants to keep or send to a friend/family member)
3. Select the #1 highest-scoring winner and return ONLY valid JSON:
{{
  "topic": "Short clear winning topic title in English/Hinglish (max 10 words)",
  "angle": "1 sentence explaining the 0-2s hook and core visual takeaway",
  "view_score": 94,
  "why_views": "Concise explanation of why viewers watch till the end & share/save this",
  "social_refs": ["2-3 short reference signal sources or viral patterns used"]
}}
""".strip()

    data = _call_gemini_json(api_key, prompt, temperature=0.88)
    topic = str(data.get("topic") or "").strip()
    angle = str(data.get("angle") or "").strip()
    if not topic:
        raise RuntimeError("Gemini returned an empty topic during research.")
    return {
        "topic": topic,
        "angle": angle,
        "view_score": int(data.get("view_score") or 90),
        "why_views": str(data.get("why_views") or "").strip(),
        "social_refs": [str(x) for x in (data.get("social_refs") or [])[:4]],
    }


def analyze_uploaded_images(
    image_items: list[dict[str, Any]],
    language: str,
    niche: str,
    api_key: str,
    user_topic: str = "",
) -> dict[str, Any]:
    """Inspect 1-4 uploaded photos via Gemini Vision following coder-pavan-studio inventory & topic scoring rules."""
    img_paths = [str(it["path"]) for it in image_items if it.get("path")]
    if not img_paths:
        raise ValueError("No valid uploaded images found to inspect.")

    topic_instruction = (
        f'The creator requested this topic: "{user_topic}". Keep that topic and craft the strongest problem-to-proof / visual angle using the uploaded image(s).'
        if user_topic.strip()
        else (
            "No topic was provided. Propose 3 distinct tech/AI/coding/creator topics grounded strictly in what is visible in the uploaded image(s). "
            "Score each 0-2 on visible evidence, specific audience problem, demonstrable outcome, factual accuracy, and production feasibility, then pick the #1 winner."
        )
    )

    prompt = f"""
You are a senior Hindi/Hinglish tech video director following `coder-pavan-studio`.
You are looking at {len(img_paths)} uploaded image(s) in exact order (Image 0, Image 1, ...).

Rules:
- NEVER infer personal biography, relationship, occupation, or private details from a person's photo.
- Distinguish clearly between a "host_portrait" (person/creator photo), "ui_proof" (app/code/website screenshot), "device_photo" (phone/laptop/hardware photo), and "diagram_concept".
- {topic_instruction}
- Niche context: {niche}
- Target audience language: {language}

Return ONLY valid JSON:
{{
  "topic": "Short punchy Short/Reel title (max 10 words)",
  "angle": "1 sentence explaining the hook, visual story, and why viewers stay till the end",
  "view_score": 93,
  "why_views": "1 line rationale for the chosen topic/angle",
  "images": [
    {{
      "index": 0,
      "role": "host_portrait | ui_proof | device_photo | diagram_concept",
      "subject": "Objective 8-word description of what is visible",
      "focal_point": "top | center",
      "motion_note": "push_in | split_compare | detail_zoom | cutout_host"
    }}
  ]
}}
""".strip()

    data = _call_gemini_json(api_key, prompt, temperature=0.55, image_paths=img_paths)
    analyzed_imgs: list[dict[str, Any]] = []
    raw_imgs = data.get("images") or []
    for idx, item in enumerate(image_items):
        meta = next((x for x in raw_imgs if int(x.get("index", -1)) == idx), raw_imgs[idx] if idx < len(raw_imgs) else {})
        role = str((meta or {}).get("role") or ("host_portrait" if idx == 0 and item.get("aspect") == "portrait" else "ui_proof"))
        if role not in ("host_portrait", "ui_proof", "device_photo", "diagram_concept"):
            role = "ui_proof"
        analyzed_imgs.append({
            **item,
            "index": idx,
            "role": role,
            "subject": str((meta or {}).get("subject") or f"Uploaded visual #{idx + 1}"),
            "focal_point": str((meta or {}).get("focal_point") or ("top" if role == "host_portrait" else "center")),
            "motion_note": str((meta or {}).get("motion_note") or "push_in"),
        })

    return {
        "topic": str(data.get("topic") or user_topic or "Tech Concept Visual Breakdown").strip(),
        "angle": str(data.get("angle") or "Problem-to-proof visual breakdown using real uploaded media").strip(),
        "view_score": int(data.get("view_score") or 92),
        "why_views": str(data.get("why_views") or "Grounded visual evidence + tight Hinglish narration.").strip(),
        "images": analyzed_imgs,
    }


def _sanitize_text(text: str) -> str:
    cleaned = re.sub(r"\[[^\]]*\]", " ", text)
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"[*_#`~>\"“”]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _verify_and_repair_technical_accuracy(api_key: str, data: dict[str, Any], topic: str) -> dict[str, Any]:
    """Second-pass automated technical fact-check & code consistency validator before rendering."""
    cuts = data.get("cuts") or []
    compact = [
        {
            "i": i,
            "text": c.get("text"),
            "tts": c.get("tts"),
            "scene_type": c.get("scene_type"),
            "big_word": c.get("big_word"),
            "card_title": c.get("card_title"),
            "card_lines": c.get("card_lines"),
            "left_label": c.get("left_label"),
            "right_label": c.get("right_label"),
            "danger": c.get("danger"),
        }
        for i, c in enumerate(cuts)
    ]
    check_prompt = f"""
You are a strict principal software engineer fact-checking a short tech video script on: "{topic}".

Review the JSON cuts below and FIX ANY errors in-place:
1. Factual DB/API/Security Accuracy:
   - Fix any false runtime/API claims (e.g. MongoDB `deleteOne()` returns `{{acknowledged: true, deletedCount: 0}}` when not found — it does NOT return `undefined` or auto-crash Node.js; `findOneAndDelete()` returns `null`; OTP guessing != phishing).
   - Remove unsupported fake statistics (e.g. "99.9% uptime", "hacking in 10 seconds" without clarifying a hypothetical test server).
2. Code & Visual Matching:
   - Ensure `card_lines` matches what `text` says.
   - For `"split_vs"`, ensure `card_lines[0]` and `card_lines[1]` are complete valid before/after snippets (NEVER broken fragments like `"try {{"` vs `"await deleteItem();"`).
   - Keep `card_lines` <= 28 chars each for crisp mobile readability.
   - Ensure `"text"` and `"tts"` use matching terminology and zero `/* ... */` comments.

If everything is already accurate, return `{{"changed": false}}`.
Otherwise return ONLY valid JSON:
{{"changed": true, "title": "...", "cuts": [ ...same full length array of cuts with fixes... ]}}

Input title: {json.dumps(data.get("title", ""))}
Input cuts: {json.dumps(compact, ensure_ascii=False)}
""".strip()
    try:
        review = _call_gemini_json(api_key, check_prompt, temperature=0.2)
        if review.get("changed") and isinstance(review.get("cuts"), list) and len(review["cuts"]) == len(cuts):
            if review.get("title"):
                data["title"] = str(review["title"]).strip()
            for orig, fixed in zip(cuts, review["cuts"]):
                if isinstance(fixed, dict):
                    for k in ("text", "tts", "scene_type", "big_word", "card_title", "card_lines", "left_label", "right_label", "danger"):
                        if fixed.get(k) is not None:
                            orig[k] = fixed[k]
    except Exception:
        pass
    return data


def _critique_and_polish_script(
    api_key: str,
    data: dict[str, Any],
    topic: str,
    slot_pillar: str = "",
) -> dict[str, Any]:
    """Rate the draft script (0-2s Hook, Clarity, Retention 80%+, Shareability) and refine weak cuts before TTS."""
    cuts = data.get("cuts") or []
    if not cuts:
        return data

    compact = [
        {
            "i": i,
            "text": c.get("text"),
            "tts": c.get("tts"),
            "caps": c.get("caps"),
            "card_title": c.get("card_title"),
            "card_lines": c.get("card_lines"),
        }
        for i, c in enumerate(cuts)
    ]
    prompt = f"""
You are a tough Chief Viral Video Editor reviewing a short-form Hinglish/English tech Short/Reel before voiceover & rendering.
Topic: {topic}
Slot Pillar: {slot_pillar or 'Tech/AI/Coding Explainer'}

Draft Cuts:
{json.dumps(compact, ensure_ascii=False)}

Rate this draft rigorously on 1-10 scale:
- "hook": Does Cut 0 stop scrolling in the first 0-2 seconds with immediate curiosity/tension? (NO generic "Aaj hum baat karenge...")
- "clarity": Is ONE single concept explained simply so anyone can explain it back after 1 watch?
- "retention": Tight pacing, zero fluff, crisp cause-and-effect toward 80%+ APV?
- "share_save": Practical value or mind-blowing fact worth saving/sharing?

If ANY cut (especially Cut 0 hook or a wordy middle cut) can be sharper, output upgraded replacements in "improved_cuts" (only indices that improved, keeping final Subscribe CTA in last cut and keeping technical accuracy intact!).

Return ONLY valid JSON:
{{
  "rating": {{
    "hook": 9.4,
    "clarity": 9.5,
    "retention": 9.2,
    "share_save": 9.1,
    "overall": 9.3,
    "summary": "1 concise sentence summarizing what works and what was tightened"
  }},
  "improved_cuts": [
    {{ "i": 0, "text": "...", "tts": "...", "caps": "..." }}
  ]
}}
""".strip()

    try:
        review = _call_gemini_json(api_key, prompt, temperature=0.35)
        rating = review.get("rating") or {}
        for upd in review.get("improved_cuts") or []:
            idx = upd.get("i")
            if isinstance(idx, int) and 0 <= idx < len(cuts) - 1:
                for k in ("text", "tts", "caps", "card_title", "card_lines"):
                    if upd.get(k):
                        cuts[idx][k] = upd[k]
        scores={key: float(rating[key]) for key in ("overall","hook","clarity","retention","share_save")}
        if not all(1<=x<=10 for x in scores.values()):
            raise ValueError("Invalid rating")
        data["script_rating"]={**scores,"summary":str(rating.get("summary") or "Draft assessment only")}
    except Exception:
        data["script_rating"]={"summary":"Draft review unavailable. Render unverified."}
    return data


def generate_script_and_storyboard(
    topic: str,
    angle: str,
    niche: str,
    language: str,
    cta_handle: str,
    target_duration: int,
    api_key: str,
    slot_pillar: str = "",
    social_refs: list[str] | None = None,
    uploaded_images: list[dict[str, Any]] | None = None,
    direction: str = "legacy",
) -> dict[str, Any]:
    """Generate YouTube/IG metadata + 9-11 fast-paced cuts + self-rated script + Inside Out storyboard."""
    num_cuts = 6
    if direction in ROUTES:
        num_cuts = max(5, min(7, round(target_duration / {"guide": 4.8, "editorial": 5.0, "contrast": 4.8, "checklist": 4.6, "evidence": 4.8, "journey": 5.0}[direction])))
    word_budget = f"{round(target_duration * 1.9)}-{round(target_duration * 2.2)}"
    brief = ROUTES.get(direction, ("Use the Genuine Cinema Studio multi-world flow.", ""))[0]
    lang_norm = language.lower().strip()
    if lang_norm == "english":
        lang_rules = (
            '- "text": Crisp conversational English for display.\n'
            '- "tts": Exact spoken English words only (expand numbers and acronyms: "four digit O T P", "ten thousand"). Zero labels or stage directions.'
        )
    elif lang_norm == "hindi":
        lang_rules = (
            '- "text": Clear Hindi/Hinglish in Roman or crisp Devanagari for display.\n'
            '- "tts": Same exact words written for the ear in Devanagari Hindi (expand numbers/acronyms like "एक सौ अट्ठाईस जी बी", "O T P", "A P I") for natural Indian pronunciation.'
        )
    else:
        lang_rules = (
            '- "text": Natural conversational Hinglish in Roman script (e.g., "128 GB ke phone mein 1000 movies kaise chalti hain?").\n'
            '- "tts": Same exact spoken words written for the ear in Devanagari Hindi + spaced acronyms (e.g., "एक सौ अट्ठाईस जी बी के phone में हज़ार movies कैसे चलती हैं?") — use natural spoken punctuation (commas, "...", "—", "!", "?") so the male creator voice carries real human warmth, curiosity and emotion instead of flat reading!'
        )

    handle_clean = cta_handle.strip() or "Coder Pavan"
    handle_spoken = handle_clean.lstrip("@").replace("_", " ")
    if handle_spoken.lower() == "coder pavan" and lang_norm != "english":
        handle_spoken = "कोडर पवन"

    prompt = f"""
You are an elite YouTube Shorts / Instagram Reels scriptwriter and visual director following the `hyperframes-hindi-reels` method ("make one concept easy to explain back after a single viewing").

Create a complete short-video package:
- Topic: {topic}
- Angle: {angle or topic}
- Slot Pillar: {slot_pillar or 'Tech Facts / Coding / AI & Business'}
- Social References Used: {', '.join(social_refs or []) or 'Global Tech/AI/Business Viral Trends'}
- Niche: {niche}
- Target Duration: ~{target_duration} seconds
- Total Spoken Word Budget: {word_budget} spoken words across all cuts combined
- Visual direction: {brief}
- Visual World Selection ("world" + "layout" per cut — mix ALL 4 Genuine Cinema Studio worlds, NEVER repeat plain rectangular bullet cards back-to-back!):
  - Cut 0 MUST use "world": "opener" — set "big_word" to a raw punchy 3-4 word cinema headline (e.g. "FREE CABLE ZERO SAFETY", "1 CLICK DATA LEAK"), "badge" = 2-word field stamp ("FIELD CHECK"), "sub_badge" = bold urgent category ("PUBLIC USB WARNING").
  - Evidence beats ("world": "evidence"): Documentary sheet cutout — "card_title" is the mechanism header, "card_lines[0]" is the neutral context/fact, "card_lines[1]" MUST be the single critical hidden trigger highlighted by a yellow marker sweep.
  - Contrast beats ("world": "split"): Real-world top/bottom Threat vs Safe split — provide "left_label" ("RISK ZONE" or "OLD WAY"), "right_label" ("SAFE ROUTE" or "PRO TIP"), and EXACTLY 2 TRUE OPPOSITES in "card_lines" ([short danger/mistake under 28 chars, short SAFE fix under 28 chars]). Never put two dangers in a split!
  - Interactive UI beats ("world": "openscreen"): Realistic Phone/App Settings screen zoomed smoothly onto the 3rd option — "sub_badge" = app/setting category ("USB PREFERENCES"), "card_title" = menu title ("Use USB for"), "card_lines" = 3 crisp UI options where "card_lines[2]" is the highlighted target action (tapped cleanly by cursor!).
  - Action/Rule beats ("world": "rules"): Crisp 01 / 02 / 03 numbered translucent bars over atmospheric payoff photo — "card_title" <= 22 chars, "card_lines" = 2-3 super crisp actionable steps (ASCII/Roman Hinglish, zero broken emoji).
  - Final cut MUST use "world": "closer" — CTA closer pointing to {handle_clean}.
- Exact Cut Count: {num_cuts} cuts
- Closer CTA Channel Name: {handle_clean}

Narration, Content Accuracy & Ear-First Rules:
{lang_rules}
- Content Accuracy (CRITICAL): Verify every technical, database & cybersecurity claim against official documentation. NEVER invent false return values or misleading crash claims (for example: MongoDB `deleteOne()` returns `{{ acknowledged: true, deletedCount: 0 }}`, NOT `undefined`, and does NOT auto-crash the server; OTP guessing requires rate-limit absence and differs from phishing; NEVER invent fake metrics like "99.9% uptime" without real data).
- Code & Comparison Integrity: Every line in `card_lines` must be syntactically valid and directly match the narration. For `"split_vs"`, `card_lines[0]` (UNSAFE) and `card_lines[1]` (SAFE) MUST be two complete, valid, meaningful statements (NEVER a broken half-fragment like `"try {{"` vs `"await deleteItem();"`).
- Display & Audio Consistency: Keep English technical terms consistent between `"text"` and `"tts"` (e.g. if `"text"` says `"delete"`, `"tts"` also says `"delete"`, not `"deletion"`).
- Cut 1 MUST open IMMEDIATELY with an accurate, curiosity-driven 1-4 second scroll-stop hook phrased like a relatable friend calling out a habit (e.g., "Abhi bhi public Wi-Fi pe auto-connect ON rakha hai?", "Kya aap bhi PDF banane mein 1 ghanta waste karte ho?"). SKIP all introductions, greetings ("Hello guys"), and channel logos before the hook.
- Follow ONE familiar concrete example throughout all cuts using brisk action verbs ("Settings kholo", "Tap karo", "Bas ek click!") — sound like an energetic creator showing a friend a live trick on their phone, NOT a boring textbook or robot!
- Cut {num_cuts} MUST end by telling viewers to SUBSCRIBE to {handle_clean} (for Hinglish: "Aise hi kaam ke tech hacks ke liye {handle_clean} ko subscribe zaroor karein!", and in "tts": "ऐसे ही काम के tech hacks के लिए {handle_spoken} को subscribe ज़रूर करें!").
- Keep each cut crisp (about {max(4,round(target_duration*2.1/num_cuts))} spoken words) so dynamic captions stay bold and punchy (2-5 words per chunk).
- NEVER put "Voice Direction:", "Scene:", speaker names, or stage directions in "text" or "tts".
- "caps": Uppercase 1-3 short chunks separated by " | ", with EXACTLY ONE word per chunk prefixed with "*" for highlight (e.g. "*RUKO! | *ABHI BHI? | *YEH KARO!"). Keep caption words in Roman/English letters only.

Storyboard Rules (1 storyboard item per cut, matching index 0..{num_cuts - 1}):
CRITICAL: Every single cut MUST visually show the EXACT action, tool, screen, code, UI, or concept spoken in that cut's "text"! Choose the best matching "scene_type" from:
- "hook_headline": Bold scroll-stop opening with big metric/word ("60 SEC!", "HACKED!", "FREE!") + mini screen preview. Use for Cut 0.
- "browser_type": Realistic Chrome browser bar typing a URL/search ("v0.dev", "google.com", "my-site.vercel.app") + page title preview.
- "ai_prompt_box": AI chat/prompt input box visibly typing the exact prompt ("portfolio website for designer") + glowing Generate button click!
- "website_build": Live modern multi-section website UI (Navbar, Hero banner, CTA button, Feature cards) assembling smoothly on screen!
- "chat_edit": Interactive AI chat messages ("User: Make dark mode" -> "AI: Updated cleanly!") with live toggle!
- "deploy_publish": Cloud dashboard where mouse cursor clicks glowing "PUBLISH" button -> live URL + "FREE HOSTING / ₹0" pops up!
- "terminal_live": Dark code editor / VS Code / Terminal typing real commands/code lines from "card_lines" (use red danger alert if error/hack).
- "devtools_inspect": Browser split-view with DevTools Console/Network highlighting an exposed API key or bug.
- "database_table": Real rows & columns database grid (`users | email | secret`) showing open leak vs protected shield.
- "network_packet": Animated Client <-> Server / DNS / HTTPS packet transfer diagram.
- "stat_counter": Big animated hero stat/price/timer ("₹0", "60s", "90%") with supporting labels.
- "split_vs": Left vs Right comparison ("OLD WAY" vs "AI WAY", "HTTP" vs "HTTPS", "BEFORE" vs "AFTER").
- "photo_showcase": Feature a real uploaded photo/screenshot smoothly in a crisp framed showcase / spotlight motion (ONLY when uploaded images are provided).
- "cta_subscribe": Closer scene with presenter + channel name "{handle_clean}" + Subscribe button click! MUST be last cut.

{('UPLOADED REAL PHOTOS AVAILABLE (Mode A - incorporate EVERY uploaded image cleanly with smooth motion, NEVER fake speaking lips on portraits):' + chr(10) + chr(10).join(f'- photo_{im["index"]} ({im.get("role", "ui_proof")}, aspect={im.get("aspect", "portrait")}): {im.get("subject", "")}' for im in uploaded_images) + chr(10) + '- Set "photo_ref": "photo_0" or "photo_1" on 2 to 4 cuts (especially opening proof / example / outcome) and use "photo_showcase" or "hook_headline" so the real uploaded images star in the video alongside animated SVG diagrams!') if uploaded_images else ''}

Strict Rules:
- Cut 0 MUST use "hook_headline".
- Last cut MUST use "cta_subscribe".
- "card_title": Punchy 2-4 word headline matching spoken words (max 22 chars, e.g. "ABHI BHI BROWSER?", "01 WI-FI SETTINGS", "AUTO-CONNECT OFF").
- "card_lines": 2 to 3 EXACT short action rows shown inside the phone/card/flow (each max 24 chars, realistic & specific to what narrator is saying!).
- "badge" (max 18 chars) & "sub_badge" (max 22 chars): crisp contextual eyebrow pills (e.g. "HIDDEN SETTING", "STEP 01", "SAVE TIME").
- "big_word" (max 14 chars): punchy headline number/word ("60 SEC", "₹0 FREE", "LIVE!", "HACKED!").
- "left_label" & "right_label" (max 16 chars): used in "split_vs" / "network_packet".
- "danger": true if showing a threat/warning/mistake, false otherwise.

Return ONLY valid JSON:
{{
  "title": "Catchy YouTube Shorts title under 75 chars (no hashtags needed)",
  "description": "2 engaging lines summarizing the video + Subscribe to {handle_clean} + #shorts",
  "tags": ["6", "to", "10", "relevant", "tags"],
  "cuts": [
    {{
      "text": "Spoken Roman/English line",
      "tts": "Spoken TTS text",
      "caps": "CHUNK *ONE | CHUNK *TWO",
      "scene_type": "hook_headline",
      "world": "opener",
      "layout": "opener",
      "bg": "xray",
      "badge": "FIELD CHECK",
      "sub_badge": "60 SEC WEBSITE",
      "big_word": "1 CLICK LIVE SITE!",
      "card_title": "https://v0.dev",
      "card_lines": ["Build portfolio site", "Auto React + Tailwind", "Deploy in 1 click"],
      "left_label": "RISK ZONE",
      "right_label": "SAFE ROUTE",
      "danger": false
    }}
  ]
}}
""".strip()

    data = _call_gemini_json(api_key, prompt, temperature=0.75)
    data = _verify_and_repair_technical_accuracy(api_key, data, topic)
    data = _critique_and_polish_script(api_key, data, topic, slot_pillar=slot_pillar)
    cuts = data.get("cuts") or []
    if len(cuts) < 4:
        raise RuntimeError("Gemini generated too few cuts for the storyboard.")

    clean_lines: list[dict[str, str]] = []
    storyboard: list[dict[str, Any]] = []

    for idx, c in enumerate(cuts):
        text = _sanitize_text(str(c.get("text") or ""))
        tts = _sanitize_text(str(c.get("tts") or text))
        caps = str(c.get("caps") or "").strip().upper()
        if not text:
            continue
        if not caps:
            words = [w for w in text.upper().split() if w][:6]
            caps = " ".join(f"*{w}" if i == 0 else w for i, w in enumerate(words))

        clean_lines.append({"text": text, "tts": tts, "caps": caps})

        st = str(c.get("scene_type") or "terminal_live")
        if st not in SCENE_TYPES:
            st = "terminal_live"
        if idx == 0 and st not in ("hook_headline", "stat_counter"):
            st = "hook_headline"
        if idx == len(cuts) - 1:
            st = "cta_subscribe"

        bg = str(c.get("bg") or ("xray" if idx == 0 else "bg"))
        if bg not in ("room", "xray", "bg"):
            bg = "bg"

        raw_lines = c.get("card_lines") or []
        card_lines = [str(x)[:36] for x in raw_lines[:3] if str(x).strip()]
        if not card_lines:
            card_lines = [text[:30]]

        storyboard.append({
            "world": str(c.get("world") or c.get("layout") or ""),
            "layout": str(c.get("layout") or c.get("world") or ""),
            "scene_type": st,
            "bg": bg,
            "badge": str(c.get("badge") or "")[:24],
            "sub_badge": str(c.get("sub_badge") or "")[:26],
            "big_word": str(c.get("big_word") or "")[:28],
            "card_title": str(c.get("card_title") or "SYSTEM")[:30],
            "card_lines": card_lines,
            "left_label": str(c.get("left_label") or "RISK ZONE")[:18],
            "right_label": str(c.get("right_label") or "SAFE ROUTE")[:18],
            "danger": bool(c.get("danger", False)),
            "photo_ref": str(c.get("photo_ref") or ""),
            "handle": handle_clean,
        })

    refs=list(dict.fromkeys(f"photo_{im['index']}" for im in uploaded_images or []))
    used=set()
    for n,sc in enumerate(storyboard):
        ref=sc.get("photo_ref")
        if n==len(storyboard)-1 or ref not in refs or ref in used:
            sc["photo_ref"]=""
            if sc["scene_type"]=="photo_showcase":sc["scene_type"]="hook_headline" if not n else "terminal_live"
        else:
            used.add(ref)
    free=[i for i,sc in enumerate(storyboard[:-1]) if not sc["photo_ref"]]
    busy=[i for i,sc in enumerate(storyboard[:-1]) if sc["photo_ref"]]
    missing=[r for r in refs if r not in used]
    if len(missing)>len(free):raise ValueError("More photos than proof slots. Split this reel.")
    for k,ref in enumerate(missing):
        target=(k+.5)*(len(storyboard)-1)/len(missing)
        slot=min(free,key=lambda i:(any(abs(i-j)==1 for j in busy),abs(i-target),i))
        free.remove(slot)
        busy.append(slot)
        storyboard[slot].update(photo_ref=ref,scene_type="photo_showcase")
    if len(clean_lines)<4 or len(clean_lines)!=len(cuts):raise ValueError("Missing speech in draft. Regenerate before synthesis.")
    if not clean_lines:
        raise RuntimeError("No valid script lines remained after sanitization.")

    title = str(data.get("title") or topic).strip()[:92]
    description = str(data.get("description") or f"{topic}\n\nFollow {handle_clean} #shorts").strip()
    if "#shorts" not in description.lower():
        description = f"{description}\n\n#shorts"
    tags = [str(t).lstrip("#").strip() for t in (data.get("tags") or []) if str(t).strip()]
    if "Shorts" not in tags:
        tags.append("Shorts")

    return {
        "title": title,
        "description": description,
        "tags": tags[:12],
        "lines": clean_lines,
        "storyboard": storyboard,
        "script_rating": data.get("script_rating") or {},
    }
