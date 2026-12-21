"""Automated 9:16 Short-Video (Instagram Reels / YouTube Shorts) Pipeline.

Modes:
  1. Script-to-Video (paste any script or ChatGPT scene breakdown -> extracts clean narration,
     plans dynamic cuts, sources visuals, creates studio-mastered voiceover, aligns crisp
     captions to your exact spelling, and exports an edited 9:16 Reel).
  2. Topic-to-Video (enter a topic -> AI writes the script + runs the full pipeline).

Visual Sources (automatic when clips/ is empty):
  - If clips/ contains .mp4 files: uses them (or lets you auto-create fresh visuals).
  - If PEXELS_API_KEY is set in .env: downloads matching 9:16 portrait stock videos.
  - Otherwise (free, no extra keys): combines Pollinations AI art + Wikimedia/Openverse
    high-res photography + Ken Burns motion, color grading, vignette & xfade transitions.
"""

from __future__ import annotations

import asyncio
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any


def _ensure_project_venv() -> None:
    """If run from global Python while a local .venv exists, transparently re-exec inside .venv."""
    if sys.prefix != sys.base_prefix or os.environ.get("AIVIDEO_VENV_REEXEC") == "1":
        return
    base_dir = Path(__file__).resolve().parent
    venv_python = base_dir / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if venv_python.is_file():
        env = os.environ.copy()
        env["AIVIDEO_VENV_REEXEC"] = "1"
        result = subprocess.run([str(venv_python), str(Path(__file__).resolve()), *sys.argv[1:]], env=env)
        sys.exit(result.returncode)


_ensure_project_venv()

try:
    import edge_tts
    import requests
    import torch
    import whisper
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
except ModuleNotFoundError as exc:
    print(f"\n[Error] Missing Python dependency: {exc.name}")
    print("Activate your virtual environment and install dependencies first:")
    print(r"    .\.venv\Scripts\Activate.ps1")
    print("    pip install -r requirements.txt")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Project Paths & Constants
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CLIPS_DIR = BASE_DIR / "clips"
TEMP_DIR = BASE_DIR / "temp"
OUTPUT_DIR = BASE_DIR / "output"

SCRIPT_PATH = TEMP_DIR / "script.txt"
VOICE_PATH = TEMP_DIR / "voice.mp3"
CAPTIONS_PATH = TEMP_DIR / "captions.srt"
FINAL_VIDEO_PATH = OUTPUT_DIR / "final_reel.mp4"

GEMINI_TEXT_MODELS = (
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-3.6-flash",
)
GEMINI_IMAGE_MODELS = ("gemini-2.5-flash-image", "gemini-3.1-flash-lite-image")

VOICE_OPTIONS = {
    "1": {
        "label": "Hindi / Hinglish - Male Indian (hi-IN-MadhurNeural, crisp +10%)",
        "voice": "hi-IN-MadhurNeural",
        "rate": "+10%",
        "language_hint": "Hindi or Hinglish matching the user's topic",
        "whisper_lang": None,
    },
    "2": {
        "label": "Hindi / Hinglish - Female Indian (hi-IN-SwaraNeural, crisp +8%)",
        "voice": "hi-IN-SwaraNeural",
        "rate": "+8%",
        "language_hint": "Hindi or Hinglish matching the user's topic",
        "whisper_lang": None,
    },
    "3": {
        "label": "Hinglish / Global - Male Creator (en-US-AndrewMultilingualNeural, +6%)",
        "voice": "en-US-AndrewMultilingualNeural",
        "rate": "+6%",
        "language_hint": "Hindi or Hinglish or English",
        "whisper_lang": None,
    },
    "4": {
        "label": "English - Female Expressive (en-IN-NeerjaExpressiveNeural, +8%)",
        "voice": "en-IN-NeerjaExpressiveNeural",
        "rate": "+8%",
        "language_hint": "English",
        "whisper_lang": "en",
    },
    "5": {
        "label": "English - Male Indian (en-IN-PrabhatNeural, +8%)",
        "voice": "en-IN-PrabhatNeural",
        "rate": "+8%",
        "language_hint": "English",
        "whisper_lang": "en",
    },
}

ELEVENLABS_DEFAULT_VOICE_ID = "TX3LPaxmHKxFdv7VOQHJ"  # Liam - Energetic Social Media Creator

TARGET_WIDTH = 1080
TARGET_HEIGHT = 1920
TARGET_FPS = 30
TRANSITION_SEC = 0.35
XFADE_TRANSITIONS = ("fade", "slideleft", "wipeleft", "smoothleft", "circleopen")
HTTP_HEADERS = {"User-Agent": "AIVideoReelPipeline/1.0 (contact@localhost)"}


# ---------------------------------------------------------------------------
# Setup & Validation Helpers
# ---------------------------------------------------------------------------
def ensure_directories() -> None:
    """Create required project folders if they do not exist."""
    for folder in (CLIPS_DIR, TEMP_DIR, OUTPUT_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def _find_windows_ffmpeg_bin() -> Path | None:
    """Search common Windows / WinGet install directories for ffmpeg.exe + ffprobe.exe."""
    if os.name != "nt":
        return None

    candidates: list[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        winget_base = Path(local_app_data) / "Microsoft" / "WinGet"
        candidates.append(winget_base / "Links")
        packages_dir = winget_base / "Packages"
        if packages_dir.exists():
            for exe in packages_dir.glob("Gyan.FFmpeg*/*/bin/ffmpeg.exe"):
                candidates.append(exe.parent)

    candidates.extend([
        Path(r"C:\ffmpeg\bin"),
        Path(r"C:\Program Files\ffmpeg\bin"),
    ])

    for folder in candidates:
        if (folder / "ffmpeg.exe").is_file() and (folder / "ffprobe.exe").is_file():
            return folder
    return None


def check_ffmpeg_installed() -> None:
    """Ensure ffmpeg and ffprobe are available on PATH, auto-detecting WinGet installs on Windows."""
    missing = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]
    if missing:
        found_bin = _find_windows_ffmpeg_bin()
        if found_bin is not None:
            os.environ["PATH"] = f"{found_bin}{os.pathsep}{os.environ.get('PATH', '')}"
            missing = [tool for tool in ("ffmpeg", "ffprobe") if shutil.which(tool) is None]

    if missing:
        print(f"\n[Error] Missing required tool(s): {', '.join(missing)}")
        print("FFmpeg is required to process video, probe audio duration, and burn subtitles.")
        print("\nInstall FFmpeg on Windows using winget:")
        print("    winget install Gyan.FFmpeg")
        print("\nAfter installation, close and reopen your terminal so PATH refreshes, then run again.")
        sys.exit(1)


def natural_sort_key(path: Path) -> list[int | str]:
    """Return a sort key that orders filenames naturally (e.g., 1.mp4, 2.mp4, 10.mp4)."""
    parts = re.split(r"(\d+)", path.name.lower())
    return [int(part) if part.isdigit() else part for part in parts]


def list_manual_clips(clips_dir: Path) -> list[Path]:
    """Return naturally sorted .mp4 files from clips/ (empty list if none)."""
    if not clips_dir.exists():
        return []
    clips = [
        p for p in clips_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".mp4"
    ]
    clips.sort(key=natural_sort_key)
    return clips


# ---------------------------------------------------------------------------
# User Input & Formatted Script Extraction
# ---------------------------------------------------------------------------
def _read_multiline_script() -> str:
    """Read a multi-line script from terminal until user types END or presses Enter twice."""
    print("\nPaste or type your script below.")
    print("When finished, type END on a new line (or press Enter twice):")
    lines: list[str] = []
    empty_streak = 0

    while True:
        try:
            line = input()
        except EOFError:
            if not lines:
                raise
            break

        stripped = line.strip()
        if stripped.upper() == "END":
            break
        if stripped == "":
            empty_streak += 1
            if lines and empty_streak >= 2:
                break
            if lines:
                lines.append("")
        else:
            empty_streak = 0
            lines.append(line)

    return "\n".join(lines).strip()


def extract_formatted_script(raw_text: str) -> tuple[str, list[str]]:
    """Extract clean spoken narration and any visual cues if user pasted a formatted AI script."""
    visual_cues = [
        m.group(1).strip()
        for m in re.finditer(r"(?im)^\s*Visual\s*:\s*(.+)$", raw_text)
        if m.group(1).strip()
    ]

    # Case 1: Pasted text explicitly includes a "Clean TTS Version" block
    clean_match = re.search(r"(?is)Clean\s+TTS\s+Version[^\n]*\n(.*)", raw_text)
    if clean_match:
        tail = clean_match.group(1).strip()
        # Drop any leading helper instruction line like "(Ismein koi stage direction...):"
        tail_lines = tail.splitlines()
        while tail_lines and (
            not tail_lines[0].strip()
            or tail_lines[0].strip().startswith("(")
            or tail_lines[0].strip().endswith(":")
        ):
            tail_lines.pop(0)
        extracted = "\n".join(tail_lines).strip()
        if extracted:
            return extracted, visual_cues

    # Case 2: Formatted Scene/Visual/Voiceover blocks without a Clean TTS section
    vo_blocks = re.findall(
        r"(?is)^\s*Voiceover\s*:\s*(.+?)(?=^\s*(?:Scene\s+\d+|Visual\s*:|Clean\s+TTS)|\Z)",
        raw_text,
        flags=re.MULTILINE,
    )
    if vo_blocks:
        joined = " ".join(block.strip().strip('"').strip("'") for block in vo_blocks if block.strip())
        if joined:
            return joined, visual_cues

    return raw_text.strip(), visual_cues


def get_user_inputs() -> dict[str, Any]:
    """Prompt user for input mode (own script vs topic), voice, and visual source choice."""
    print("=" * 64)
    print("  Automated 9:16 Short-Video Creator & Editor (Reels / Shorts)")
    print("=" * 64)

    print("\nHow would you like to start?")
    print("  [1] Paste my own script (AI creates & edits the full video) [default]")
    print("  [2] Enter a topic (AI writes script + creates & edits the video)")
    mode = input("Choose option (1 or 2) [default: 1]: ").strip() or "1"
    if mode not in ("1", "2"):
        mode = "1"

    user_script = ""
    topic = ""
    duration = 30

    if mode == "1":
        while not user_script:
            user_script = _read_multiline_script()
            if not user_script:
                print("Script cannot be empty. Please paste or type your script.")
        topic = "Custom User Script"
    else:
        while not topic:
            topic = input("\nEnter video topic (Hindi / Hinglish / English): ").strip()
            if not topic:
                print("Topic cannot be empty. Please enter a topic.")

        raw_duration = input("Enter target duration in seconds [default: 30]: ").strip()
        if raw_duration:
            try:
                duration = int(float(raw_duration))
                if duration <= 0:
                    raise ValueError
            except ValueError:
                print("Invalid duration entered. Using default: 30 seconds.")
                duration = 30

    print("\nSelect voiceover voice:")
    for key, option in VOICE_OPTIONS.items():
        default_tag = " [default]" if key == "1" else ""
        print(f"  [{key}] {option['label']}{default_tag}")

    voice_choice = input("Choose option (1-5) [default: 1]: ").strip() or "1"
    if voice_choice not in VOICE_OPTIONS:
        print("Invalid choice. Defaulting to option 1 (hi-IN-MadhurNeural).")
        voice_choice = "1"

    manual_clips = list_manual_clips(CLIPS_DIR)
    use_manual_clips = False
    if manual_clips:
        print(f"\nFound {len(manual_clips)} video clip(s) in clips/.")
        print("  [1] Use clips from clips/ [default]")
        print("  [2] Ignore clips/ and auto-create fresh visuals from script")
        clip_choice = input("Choose option (1 or 2) [default: 1]: ").strip() or "1"
        use_manual_clips = clip_choice != "2"

    return {
        "mode": mode,
        "topic": topic,
        "user_script": user_script,
        "duration": duration,
        "voice_cfg": VOICE_OPTIONS[voice_choice],
        "use_manual_clips": use_manual_clips,
        "manual_clips": manual_clips,
    }


# ---------------------------------------------------------------------------
# Step 1: Script Planning & Dynamic Cut Breakdown (Gemini 3.5)
# ---------------------------------------------------------------------------
def sanitize_tts_text(text: str) -> str:
    """Remove stage directions, quotes, brackets, markdown asterisks, emojis, and extra spaces."""
    cleaned = re.sub(r"\[[^\]]*\]", " ", text)
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    cleaned = re.sub(r"[*_#`~>\"“”]+", " ", cleaned)
    cleaned = re.sub(
        r"[\U0001F300-\U0001FAFF\U00002702-\U000027B0\U000024C2-\U0001F251]+",
        " ",
        cleaned,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _split_script_fallback(
    script_text: str,
    visual_hints: list[str] | None = None,
    target_scenes: int = 6,
) -> list[dict[str, Any]]:
    """Deterministic fallback to split a clean script into dynamic visual cuts."""
    clean = sanitize_tts_text(script_text)
    sentences = [s.strip() for s in re.split(r"(?<=[.?!।])\s+", clean) if s.strip()]
    if not sentences:
        sentences = [clean]

    chunk_size = max(1, (len(sentences) + target_scenes - 1) // target_scenes)
    scenes: list[dict[str, Any]] = []
    for idx in range(0, len(sentences), chunk_size):
        chunk = " ".join(sentences[idx : idx + chunk_size])
        hint = (
            visual_hints[len(scenes)]
            if visual_hints and len(scenes) < len(visual_hints)
            else ""
        )
        scenes.append({
            "scene_number": len(scenes) + 1,
            "visual_prompt": (
                hint
                or f"Cinematic 9:16 vertical photography illustrating: {chunk}. "
                "Dramatic moody lighting, ultra detailed, no text or watermarks."
            ),
            "stock_query": "smartphone technology neon network",
            "voiceover": chunk,
        })
    return scenes


def _call_gemini_json(client: genai.Client, prompt: str) -> dict[str, Any] | None:
    """Call Gemini with automatic model fallback and transient 503 retry, returning parsed JSON."""
    last_exc: Exception | None = None
    for model_name in GEMINI_TEXT_MODELS:
        for attempt in range(2):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.7,
                    ),
                )
                raw = (response.text or "").strip()
                if raw:
                    return json.loads(raw)
            except Exception as exc:
                last_exc = exc
                msg = str(exc)
                if ("503" in msg or "UNAVAILABLE" in msg) and attempt == 0:
                    print(f"  [Info] {model_name} busy (503); retrying...")
                    time.sleep(2)
                    continue
                print(f"  [Info] Switching from {model_name} ({msg.splitlines()[0][:80]})...")
                break
    if last_exc:
        print(f"[Warning] Gemini scene planning fallback ({last_exc}).")
    return None


def plan_script_and_scenes(
    mode: str,
    topic: str,
    user_script: str,
    duration_sec: int,
    language_hint: str,
    api_key: str,
    script_path: Path,
) -> tuple[str, list[dict[str, Any]]]:
    """Generate or segment a clean narration script into 6-8 dynamic visual scenes."""
    if not api_key:
        print("\n[Error] GEMINI_API_KEY is missing or empty in your .env file.")
        print("Add your key to .env as: GEMINI_API_KEY=your_api_key_here")
        sys.exit(1)

    extracted_script = ""
    visual_hints: list[str] = []

    if mode == "1":
        extracted_script, visual_hints = extract_formatted_script(user_script)
        clean_user_narration = sanitize_tts_text(extracted_script)
        if not clean_user_narration:
            print("\n[Error] Could not find spoken narration in the pasted script.")
            sys.exit(1)

        prompt = f"""
You are a top Instagram Reels / YouTube Shorts video editor.

A creator gave you their EXACT spoken narration script below.
Do NOT change, translate, or add words to the spoken script — split it into 6 to 8 fast-paced visual cuts (each 1-2 sentences) so the video stays dynamic and engaging.

Spoken Narration:
\"\"\"{clean_user_narration}\"\"\"

Creator Visual Hints (use if helpful): {json.dumps(visual_hints, ensure_ascii=False)}

Return ONLY valid JSON:
{{
  "scenes": [
    {{
      "scene_number": 1,
      "visual_prompt": "Vivid English 9:16 vertical cinematic photo/artwork prompt depicting this cut, dramatic lighting, high contrast, NO text/letters/watermarks",
      "stock_query": "2 to 3 clean English search words for stock photo/video (e.g. 'smartphone neon screen', 'delivery courier parcel', 'wifi router glowing', 'cybersecurity laptop dark')",
      "voiceover": "Exact slice of the spoken narration for this cut"
    }}
  ]
}}
""".strip()
    else:
        target_words = max(25, int(duration_sec * 2.5))
        prompt = f"""
You are a viral short-form video scriptwriter and editor for Instagram Reels and YouTube Shorts.

Write a punchy, high-retention voiceover script on the topic below and break it into 5 to 7 fast-paced visual cuts:
- Topic: {topic}
- Language / Style: {language_hint} (if Hinglish, write naturally in Roman script Hindi+English words as spoken in India; if English, write crisp conversational English).
- Target Duration: ~{duration_sec} seconds (around {target_words} spoken words total).
- Structure: Strong Hook -> Simple Analogy -> Real Example -> Twist & CTA.

Return ONLY valid JSON:
{{
  "scenes": [
    {{
      "scene_number": 1,
      "visual_prompt": "Vivid English 9:16 vertical cinematic photo/artwork prompt depicting this cut, dramatic lighting, NO text/letters/watermarks",
      "stock_query": "2 to 3 clean English search words for stock photo/video",
      "voiceover": "Spoken line for this cut"
    }}
  ],
  "tts_text": "All spoken voiceover lines joined together as one natural plain-text narration."
}}

Strict rules: NO emojis, NO asterisks, NO stage directions, NO scene labels in tts_text or voiceover.
""".strip()

    print(f"\n[1/5] Planning script & dynamic scenes ({GEMINI_TEXT_MODELS[0]})...")
    client = genai.Client(api_key=api_key)
    data = _call_gemini_json(client, prompt)

    scenes = (data or {}).get("scenes", [])
    tts_text = str((data or {}).get("tts_text", "")).strip()

    if mode == "1":
        clean_tts = sanitize_tts_text(extracted_script)
        if not scenes:
            scenes = _split_script_fallback(clean_tts, visual_hints=visual_hints, target_scenes=6)
    else:
        if not tts_text and scenes:
            tts_text = " ".join(str(s.get("voiceover", "")).strip() for s in scenes)
        clean_tts = sanitize_tts_text(tts_text)
        if not clean_tts:
            print("\n[Error] Failed to generate spoken narration from Gemini.")
            sys.exit(1)
        if not scenes:
            scenes = _split_script_fallback(clean_tts, target_scenes=5)

    normalized_scenes: list[dict[str, Any]] = []
    for idx, scene in enumerate(scenes, start=1):
        vo = sanitize_tts_text(str(scene.get("voiceover", "")))
        vp = str(scene.get("visual_prompt", "")).strip()
        sq = str(scene.get("stock_query") or scene.get("pexels_query") or "").strip() or "technology network glowing"
        if not vp:
            vp = (
                f"Cinematic 9:16 vertical scene illustrating: {vo or topic}. "
                "Dramatic lighting, crisp depth of field, no text or watermarks."
            )
        normalized_scenes.append({
            "scene_number": idx,
            "visual_prompt": vp,
            "stock_query": sq,
            "voiceover": vo,
        })

    lines = [
        f"MODE: {'User Script' if mode == '1' else 'AI Topic Script'}",
        f"TOPIC: {topic}",
        "=" * 55,
        "",
        "SCENE BREAKDOWN:",
    ]
    for sc in normalized_scenes:
        lines.extend([
            f"Scene {sc['scene_number']}:",
            f"  Visual Prompt: {sc['visual_prompt']}",
            f"  Stock Query:   {sc['stock_query']}",
            f"  Voiceover:     {sc['voiceover']}",
            "",
        ])
    lines.extend([
        "=" * 55,
        "CLEAN TTS SCRIPT:",
        clean_tts,
        "",
    ])
    script_path.write_text("\n".join(lines), encoding="utf-8")

    print(f"Planned {len(normalized_scenes)} visual cut(s) -> {script_path}")
    print("\n--- Clean TTS Script ---")
    print(clean_tts)
    print("------------------------")

    return clean_tts, normalized_scenes


# ---------------------------------------------------------------------------
# Step 2: Voiceover Generation (edge-tts default with rate, ElevenLabs fallback)
# ---------------------------------------------------------------------------
async def _run_edge_tts(text: str, voice: str, rate: str, output_path: Path) -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await communicate.save(str(output_path))


def _run_elevenlabs_tts(text: str, api_key: str, output_path: Path) -> None:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{ELEVENLABS_DEFAULT_VOICE_ID}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75,
        },
    }
    response = requests.post(url, json=payload, headers=headers, timeout=60)
    response.raise_for_status()
    output_path.write_bytes(response.content)


def generate_voiceover(
    tts_text: str,
    voice: str,
    rate: str,
    output_path: Path,
    elevenlabs_api_key: str,
) -> None:
    """Generate MP3 voiceover using free edge-tts first, falling back to ElevenLabs if configured."""
    print(f"\n[2/5] Generating voiceover with edge-tts ({voice}, rate {rate})...")
    try:
        asyncio.run(_run_edge_tts(tts_text, voice, rate, output_path))
        if not output_path.exists() or output_path.stat().st_size == 0:
            raise RuntimeError("edge-tts produced an empty audio file.")
        print(f"Saved voiceover audio to: {output_path}")
        return
    except Exception as edge_exc:
        print(f"[Warning] edge-tts failed: {edge_exc}")

    if elevenlabs_api_key:
        print("Falling back to ElevenLabs API...")
        try:
            _run_elevenlabs_tts(tts_text, elevenlabs_api_key, output_path)
            if not output_path.exists() or output_path.stat().st_size == 0:
                raise RuntimeError("ElevenLabs produced an empty audio file.")
            print(f"Saved fallback voiceover audio to: {output_path}")
            return
        except Exception as el_exc:
            print(f"\n[Error] ElevenLabs fallback also failed: {el_exc}")
            sys.exit(1)

    print("\n[Error] Voiceover generation failed and ELEVENLABS_API_KEY is not set in .env.")
    sys.exit(1)


# ---------------------------------------------------------------------------
# Step 3: Auto Captions (Whisper timing + exact script spelling alignment)
# ---------------------------------------------------------------------------
def format_srt_timestamp(seconds: float) -> str:
    """Format seconds into SRT timestamp HH:MM:SS,mmm."""
    total_ms = max(0, int(round(seconds * 1000)))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, ms = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def _norm_token(word: str) -> str:
    return re.sub(r"[^a-z0-9\u0900-\u097f]+", "", word.lower())


def align_whisper_to_script(
    segments: list[dict[str, Any]],
    script_text: str,
) -> list[dict[str, Any]]:
    """Map Whisper's real speech timestamps onto the exact cleanly spelled script words."""
    whisper_words: list[dict[str, Any]] = []
    for seg in segments:
        for w in seg.get("words") or []:
            txt = str(w.get("word", "")).strip()
            if txt:
                whisper_words.append({
                    "word": txt,
                    "start": float(w["start"]),
                    "end": float(w["end"]),
                })

    script_words = script_text.split()
    if not whisper_words or not script_words:
        return whisper_words

    # Align via SequenceMatcher when Whisper word count is reasonably close to script
    ratio = len(whisper_words) / max(1, len(script_words))
    if not (0.55 <= ratio <= 1.65):
        return whisper_words

    w_keys = [_norm_token(w["word"]) for w in whisper_words]
    s_keys = [_norm_token(w) for w in script_words]
    matcher = difflib.SequenceMatcher(None, s_keys, w_keys, autojunk=False)

    aligned: list[dict[str, Any]] = []
    total_start = whisper_words[0]["start"]
    total_end = whisper_words[-1]["end"]

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if i1 == i2:
            continue
        if tag == "equal":
            for si, wi in zip(range(i1, i2), range(j1, j2)):
                aligned.append({
                    "word": script_words[si],
                    "start": whisper_words[wi]["start"],
                    "end": whisper_words[wi]["end"],
                })
        else:
            # Interpolate across the Whisper time span for substituted/inserted script words
            if j1 < j2:
                span_start = whisper_words[j1]["start"]
                span_end = whisper_words[j2 - 1]["end"]
            else:
                prev_end = aligned[-1]["end"] if aligned else total_start
                next_start = whisper_words[j1]["start"] if j1 < len(whisper_words) else total_end
                span_start = prev_end
                span_end = max(prev_end + 0.15 * (i2 - i1), next_start)

            count = i2 - i1
            step = max(0.08, (span_end - span_start) / count)
            for offset, si in enumerate(range(i1, i2)):
                st = span_start + offset * step
                en = st + step
                aligned.append({"word": script_words[si], "start": st, "end": en})

    return aligned


def build_short_phrase_cues(
    aligned_words: list[dict[str, Any]],
    max_words: int = 3,
    max_chars: int = 22,
    max_duration: float = 1.6,
) -> list[tuple[float, float, str]]:
    """Group word timestamps into punchy 1-3 word captions for vertical video."""
    cues: list[tuple[float, float, str]] = []
    chunk_words: list[str] = []
    chunk_start: float | None = None
    chunk_end = 0.0

    for word_info in aligned_words:
        word_text = str(word_info.get("word", "")).strip()
        if not word_text:
            continue

        w_start = float(word_info.get("start", chunk_end))
        w_end = float(word_info.get("end", w_start + 0.25))

        if chunk_start is None:
            chunk_start = w_start

        candidate_text = " ".join([*chunk_words, word_text])
        would_exceed = (
            len(chunk_words) >= max_words
            or len(candidate_text) > max_chars
            or (w_end - chunk_start) > max_duration
        )

        if chunk_words and would_exceed:
            cues.append((chunk_start, max(chunk_end, chunk_start + 0.1), " ".join(chunk_words)))
            chunk_words = [word_text]
            chunk_start = w_start
            chunk_end = w_end
        else:
            chunk_words.append(word_text)
            chunk_end = max(w_end, chunk_start + 0.1)

        if word_text[-1] in ".?!।,;":
            cues.append((chunk_start, max(chunk_end, chunk_start + 0.1), " ".join(chunk_words)))
            chunk_words = []
            chunk_start = None

    if chunk_words and chunk_start is not None:
        cues.append((chunk_start, max(chunk_end, chunk_start + 0.1), " ".join(chunk_words)))

    normalized_cues: list[tuple[float, float, str]] = []
    prev_end = 0.0
    for start, end, text in cues:
        clean = text.strip()
        if not clean:
            continue
        adj_start = max(start, prev_end)
        adj_end = max(end, adj_start + 0.15)
        normalized_cues.append((adj_start, adj_end, clean))
        prev_end = adj_end

    return normalized_cues


def generate_captions(
    audio_path: Path,
    srt_path: Path,
    tts_text: str,
    language: str | None = None,
) -> None:
    """Transcribe voiceover MP3 with Whisper (base), align spelling to script, and write temp/captions.srt."""
    print("\n[3/5] Transcribing & syncing captions with Whisper (base)...")
    try:
        model = whisper.load_model("base")
        transcribe_kwargs: dict[str, Any] = {
            "word_timestamps": True,
            "fp16": torch.cuda.is_available(),
            "initial_prompt": tts_text[:450],
        }
        if language:
            transcribe_kwargs["language"] = language

        result = model.transcribe(str(audio_path), **transcribe_kwargs)
    except Exception as exc:
        print(f"\n[Error] Whisper transcription failed: {exc}")
        sys.exit(1)

    segments = result.get("segments") or []
    aligned_words = align_whisper_to_script(segments, tts_text)
    cues = build_short_phrase_cues(aligned_words)

    srt_blocks = [
        f"{idx}\n{format_srt_timestamp(start)} --> {format_srt_timestamp(end)}\n{text}\n"
        for idx, (start, end, text) in enumerate(cues, start=1)
    ]
    srt_path.write_text("\n".join(srt_blocks), encoding="utf-8")
    print(f"Saved {len(cues)} synced caption cues to: {srt_path}")


# ---------------------------------------------------------------------------
# Step 4: Auto Visual Creation (Pexels / Pollinations / Openverse / Wikimedia)
# ---------------------------------------------------------------------------
def compute_scene_durations(scenes: list[dict[str, Any]], total_duration: float) -> list[float]:
    """Allocate each scene a duration proportional to its spoken word count."""
    word_counts = [max(1, len(sc.get("voiceover", "").split())) for sc in scenes]
    total_words = sum(word_counts)
    durations = [max(1.2, (wc / total_words) * total_duration) for wc in word_counts]
    scale = total_duration / sum(durations)
    return [d * scale for d in durations]


def _download_pexels_clip(query: str, api_key: str, dest_path: Path, used_ids: set[int]) -> bool:
    """Search Pexels for a portrait HD video matching query and download it."""
    headers = {"Authorization": api_key}
    params = {"query": query, "orientation": "portrait", "per_page": 6}
    try:
        resp = requests.get(
            "https://api.pexels.com/videos/search",
            headers=headers,
            params=params,
            timeout=20,
        )
        resp.raise_for_status()
        for video in resp.json().get("videos", []):
            vid_id = video.get("id")
            if vid_id in used_ids:
                continue
            mp4_files = [
                f for f in video.get("video_files", [])
                if f.get("file_type") == "video/mp4" and f.get("link")
            ]
            if not mp4_files:
                continue
            mp4_files.sort(key=lambda f: abs((f.get("width") or 720) - TARGET_WIDTH))
            with requests.get(mp4_files[0]["link"], stream=True, timeout=60) as r:
                r.raise_for_status()
                with dest_path.open("wb") as fp:
                    for chunk in r.iter_content(chunk_size=8192):
                        fp.write(chunk)
            if dest_path.exists() and dest_path.stat().st_size > 0:
                if isinstance(vid_id, int):
                    used_ids.add(vid_id)
                return True
    except Exception as exc:
        print(f"  [Warning] Pexels lookup failed for '{query}': {exc}")
    return False


def _try_gemini_scene_image(
    client: genai.Client,
    prompt: str,
    dest_path: Path,
    state: dict[str, bool],
) -> bool:
    """Try Gemini Image API once; disable further calls for this run if free-tier limit is 0."""
    if state.get("gemini_img_disabled"):
        return False

    full_prompt = (
        f"{prompt}. Vertical 9:16 composition, rich cinematic lighting. "
        "Strictly NO text, NO captions, NO letters, NO watermarks."
    )
    for model_name in GEMINI_IMAGE_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=full_prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE"],
                    image_config=types.ImageConfig(aspect_ratio="9:16"),
                ),
            )
            for cand in response.candidates or []:
                for part in getattr(cand.content, "parts", None) or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and inline.data:
                        dest_path.write_bytes(inline.data)
                        return True
        except Exception as exc:
            msg = str(exc)
            if "RESOURCE_EXHAUSTED" in msg and "limit: 0" in msg:
                state["gemini_img_disabled"] = True
                return False
    return False


def _try_pollinations_image(prompt: str, seed: int, dest_path: Path, state: dict[str, bool]) -> bool:
    """Fetch free AI-generated 9:16 artwork via Pollinations when available."""
    if state.get("pollinations_cooldown"):
        return False
    encoded = urllib.parse.quote(f"{prompt}, vertical 9:16, cinematic lighting, no text")
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=576&height=1024&nologo=true&seed={seed}"
    try:
        resp = requests.get(url, headers=HTTP_HEADERS, timeout=30)
        if resp.status_code == 200 and resp.headers.get("content-type", "").startswith("image/") and len(resp.content) > 5000:
            dest_path.write_bytes(resp.content)
            return True
        if resp.status_code in (402, 429):
            state["pollinations_cooldown"] = True
    except Exception:
        pass
    return False


def _download_image_file(url: str, dest_path: Path) -> bool:
    """Download an image URL safely and verify it is a valid image payload."""
    try:
        resp = requests.get(url, headers=HTTP_HEADERS, timeout=25)
        ctype = resp.headers.get("content-type", "").lower()
        if resp.status_code == 200 and ("image/" in ctype or url.lower().endswith((".jpg", ".jpeg", ".png", ".webp"))) and len(resp.content) > 8000:
            dest_path.write_bytes(resp.content)
            return True
    except Exception:
        pass
    return False


def _try_openverse_image(query: str, dest_path: Path, used_urls: set[str]) -> bool:
    """Search Openverse Creative Commons high-res photos (no API key required)."""
    try:
        resp = requests.get(
            "https://api.openverse.org/v1/images/",
            params={"q": query, "page_size": 8},
            headers=HTTP_HEADERS,
            timeout=15,
        )
        if resp.status_code != 200:
            return False
        for item in resp.json().get("results", []):
            url = item.get("url")
            width = item.get("width") or 0
            height = item.get("height") or 0
            if not url or url in used_urls or min(width, height) < 400:
                continue
            if _download_image_file(url, dest_path):
                used_urls.add(url)
                return True
    except Exception:
        pass
    return False


def _try_wikimedia_image(query: str, dest_path: Path, used_urls: set[str]) -> bool:
    """Search Wikimedia Commons high-res photography (no API key required)."""
    try:
        resp = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": f"{query} filetype:bitmap",
                "gsrnamespace": 6,
                "gsrlimit": 8,
                "prop": "imageinfo",
                "iiprop": "url|mime|size",
                "iiurlwidth": 1080,
                "format": "json",
            },
            headers=HTTP_HEADERS,
            timeout=15,
        )
        if resp.status_code != 200:
            return False
        pages = resp.json().get("query", {}).get("pages", {}).values()
        for page in pages:
            info = (page.get("imageinfo") or [{}])[0]
            mime = info.get("mime", "")
            width = info.get("width") or 0
            height = info.get("height") or 0
            url = info.get("thumburl") or info.get("url")
            if not url or url in used_urls or mime not in ("image/jpeg", "image/png") or min(width, height) < 450:
                continue
            if _download_image_file(url, dest_path):
                used_urls.add(url)
                return True
    except Exception:
        pass
    return False


def _render_ken_burns_clip(
    image_path: Path,
    duration_sec: float,
    motion_idx: int,
    output_mp4: Path,
) -> None:
    """Animate an image into a polished 1080x1920@30fps clip with Ken Burns motion & vignette."""
    frames = max(30, int(round(duration_sec * TARGET_FPS)) + 4)

    motion_variant = motion_idx % 4
    if motion_variant == 0:
        zoom_expr = "min(zoom+0.0014,1.22)"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion_variant == 1:
        zoom_expr = "if(lte(zoom,1.0),1.22,max(1.0,zoom-0.0014))"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif motion_variant == 2:
        zoom_expr = "1.16"
        x_expr = f"(iw-iw/zoom)*on/{frames}"
        y_expr = "ih/2-(ih/zoom/2)"
    else:
        zoom_expr = "1.16"
        x_expr = f"(iw-iw/zoom)*(1-on/{frames})"
        y_expr = "ih/2-(ih/zoom/2)"

    vf = (
        f"scale={TARGET_WIDTH * 2}:{TARGET_HEIGHT * 2}:force_original_aspect_ratio=increase,"
        f"crop={TARGET_WIDTH * 2}:{TARGET_HEIGHT * 2},"
        f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s={TARGET_WIDTH}x{TARGET_HEIGHT}:fps={TARGET_FPS},"
        "eq=contrast=1.06:brightness=-0.04:saturation=1.10,"
        "vignette=PI/4.5,"
        "setsar=1,settb=AVTB,format=yuv420p"
    )
    run_subprocess(
        [
            "ffmpeg", "-y",
            "-i", str(image_path),
            "-vf", vf,
            "-t", f"{duration_sec:.3f}",
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            str(output_mp4),
        ],
        f"Animating scene {motion_idx + 1}",
    )


def _render_fallback_motion_clip(duration_sec: float, scene_idx: int, output_mp4: Path) -> None:
    """Create an animated dark gradient cyber backdrop if all online visual sources fail."""
    palette = ("#0f172a", "#1e1b4b", "#172554", "#18181b")
    color = palette[scene_idx % len(palette)]
    vf = (
        "geq=r='clip(r(X,Y)+18*sin(2*PI*(X/W+T*0.18)),0,255)':"
        "g='clip(g(X,Y)+14*cos(2*PI*(Y/H-T*0.14)),0,255)':"
        "b='clip(b(X,Y)+28*sin(2*PI*((X+Y)/(W+H)+T*0.12)),0,255)',"
        "vignette=PI/4.2,setsar=1,settb=AVTB,format=yuv420p"
    )
    run_subprocess(
        [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", f"color=c={color}:s={TARGET_WIDTH}x{TARGET_HEIGHT}:r={TARGET_FPS}:d={duration_sec:.3f}",
            "-vf", vf,
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            str(output_mp4),
        ],
        f"Generating animated backdrop {scene_idx + 1}",
    )


# ---------------------------------------------------------------------------
# Step 5: FFmpeg Video Assembly, Audio Mastering, Transitions & Export
# ---------------------------------------------------------------------------
def run_subprocess(cmd: list[str], step_label: str) -> subprocess.CompletedProcess[str]:
    """Run an external command cleanly and exit gracefully with details on failure."""
    try:
        return subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except subprocess.CalledProcessError as exc:
        print(f"\n[Error] {step_label} failed (exit code {exc.returncode}).")
        if exc.stderr:
            tail = "\n".join(exc.stderr.strip().splitlines()[-15:])
            print(f"FFmpeg stderr:\n{tail}")
        sys.exit(1)


def get_media_duration(media_path: Path) -> float:
    """Return duration in seconds of an audio/video file via ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(media_path),
    ]
    res = run_subprocess(cmd, f"Probing duration for {media_path.name}")
    try:
        duration = float(res.stdout.strip())
        if duration <= 0:
            raise ValueError
        return duration
    except ValueError:
        print(f"\n[Error] Could not read valid duration from {media_path}.")
        sys.exit(1)


def escape_ffmpeg_filter_path(path: Path) -> str:
    """Escape a Windows/POSIX path for FFmpeg's subtitles filtergraph option."""
    resolved = str(path.resolve())
    escaped = resolved.replace("\\", "/")
    escaped = escaped.replace(":", "\\:")
    escaped = escaped.replace("'", "\\\\\\'")
    return escaped


def escape_concat_demuxer_path(path: Path) -> str:
    """Escape a file path for FFmpeg's concat demuxer list file."""
    posix_path = str(path.resolve()).replace("\\", "/")
    return posix_path.replace("'", "'\\''")


def _normalize_video_clip(src_clip: Path, dest_clip: Path, duration_limit: float | None = None) -> None:
    """Resize/center-crop a video clip to 1080x1920@30fps, strip audio, and optionally loop/trim."""
    vf = (
        f"scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={TARGET_WIDTH}:{TARGET_HEIGHT},"
        "eq=contrast=1.05:brightness=-0.03:saturation=1.08,"
        "vignette=PI/4.8,"
        f"setsar=1,fps={TARGET_FPS},settb=AVTB,format=yuv420p"
    )
    cmd = ["ffmpeg", "-y"]
    if duration_limit is not None:
        cmd.extend(["-stream_loop", "-1"])
    cmd.extend(["-i", str(src_clip), "-vf", vf])
    if duration_limit is not None:
        cmd.extend(["-t", f"{duration_limit:.3f}"])
    cmd.extend([
        "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        str(dest_clip),
    ])
    run_subprocess(cmd, f"Normalizing {src_clip.name}")


def _join_clips_with_xfade(
    clip_paths: list[Path],
    raw_durations: list[float],
    transition_sec: float,
    output_video: Path,
) -> None:
    """Edit clips together using smooth FFmpeg xfade transitions."""
    if len(clip_paths) == 1:
        shutil.copyfile(clip_paths[0], output_video)
        return

    cmd = ["ffmpeg", "-y"]
    for p in clip_paths:
        cmd.extend(["-i", str(p)])

    filter_parts: list[str] = []
    prev_label = "[0:v]"
    cumulative_offset = 0.0

    for idx in range(1, len(clip_paths)):
        cumulative_offset += raw_durations[idx - 1]
        transition = XFADE_TRANSITIONS[(idx - 1) % len(XFADE_TRANSITIONS)]
        out_label = "[vout]" if idx == len(clip_paths) - 1 else f"[vx{idx}]"
        filter_parts.append(
            f"{prev_label}[{idx}:v]xfade=transition={transition}:"
            f"duration={transition_sec:.2f}:offset={cumulative_offset:.3f}{out_label}"
        )
        prev_label = out_label

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        str(output_video),
    ])
    run_subprocess(cmd, "Applying scene transitions (xfade)")


def assemble_and_edit_video(
    user_cfg: dict[str, Any],
    scenes: list[dict[str, Any]],
    gemini_api_key: str,
    pexels_api_key: str,
    voice_path: Path,
    srt_path: Path,
    temp_dir: Path,
    output_path: Path,
) -> None:
    """Source/generate visuals, edit with transitions, master audio, burn captions, and export."""
    voice_duration = get_media_duration(voice_path)
    temp_artifacts: list[Path] = []
    use_xfade = False
    raw_scene_durations: list[float] = []
    clip_paths: list[Path] = []

    try:
        if user_cfg["use_manual_clips"]:
            manual_clips: list[Path] = user_cfg["manual_clips"]
            print(f"\n[4/5] Using {len(manual_clips)} manual clip(s) from clips/...")
            for idx, clip in enumerate(manual_clips):
                norm_path = temp_dir / f"_norm_{idx:03d}.mp4"
                temp_artifacts.append(norm_path)
                clip_paths.append(norm_path)
                print(f"  Normalizing clip {idx + 1}/{len(manual_clips)}: {clip.name}")
                _normalize_video_clip(clip, norm_path)
        else:
            raw_scene_durations = compute_scene_durations(scenes, voice_duration)
            can_xfade = len(scenes) > 1 and all(d > (TRANSITION_SEC * 2.5) for d in raw_scene_durations)
            t_pad = TRANSITION_SEC if can_xfade else 0.0
            use_xfade = can_xfade

            mode_label = "Pexels Stock + Free Visuals" if pexels_api_key else "Free AI + Stock Visuals + Ken Burns"
            print(f"\n[4/5] Auto-creating & editing {len(scenes)} scenes ({mode_label})...")

            gemini_client = genai.Client(api_key=gemini_api_key)
            api_state: dict[str, bool] = {}
            used_pexels_ids: set[int] = set()
            used_img_urls: set[str] = set()

            for idx, (scene, raw_dur) in enumerate(zip(scenes, raw_scene_durations)):
                clip_dur = raw_dur + (t_pad if idx < len(scenes) - 1 else 0.35)
                scene_mp4 = temp_dir / f"_scene_{idx:03d}.mp4"
                temp_artifacts.append(scene_mp4)
                clip_paths.append(scene_mp4)

                # 1. Optional Pexels HD portrait stock video
                if pexels_api_key:
                    stock_raw = temp_dir / f"_stock_{idx:03d}.mp4"
                    temp_artifacts.append(stock_raw)
                    print(f"  Scene {idx + 1}/{len(scenes)}: Pexels stock ({scene['stock_query']})...")
                    if _download_pexels_clip(scene["stock_query"], pexels_api_key, stock_raw, used_pexels_ids):
                        _normalize_video_clip(stock_raw, scene_mp4, duration_limit=clip_dur)
                        continue

                # 2. Image-based Ken Burns cut (Gemini -> Pollinations -> Openverse -> Wikimedia)
                img_path = temp_dir / f"scene_{idx + 1:02d}.jpg"
                got_img = _try_gemini_scene_image(gemini_client, scene["visual_prompt"], img_path, api_state)
                src_used = "Gemini AI"

                if not got_img:
                    got_img = _try_pollinations_image(scene["visual_prompt"], 100 + idx, img_path, api_state)
                    src_used = "Pollinations AI"

                if not got_img:
                    got_img = _try_openverse_image(scene["stock_query"], img_path, used_img_urls)
                    src_used = "Openverse photo"

                if not got_img:
                    got_img = _try_wikimedia_image(scene["stock_query"], img_path, used_img_urls)
                    src_used = "Wikimedia photo"

                if got_img:
                    print(f"  Scene {idx + 1}/{len(scenes)}: {src_used} + Ken Burns ({raw_dur:.1f}s)...")
                    _render_ken_burns_clip(img_path, clip_dur, idx, scene_mp4)
                else:
                    print(f"  Scene {idx + 1}/{len(scenes)}: Animated backdrop ({raw_dur:.1f}s)...")
                    _render_fallback_motion_clip(clip_dur, idx, scene_mp4)

        if len(clip_paths) == 1:
            combined_video = clip_paths[0]
        elif use_xfade:
            combined_video = temp_dir / "_combined.mp4"
            temp_artifacts.append(combined_video)
            print("  Adding smooth transitions between scenes...")
            _join_clips_with_xfade(clip_paths, raw_scene_durations, TRANSITION_SEC, combined_video)
        else:
            concat_list_path = temp_dir / "_concat_list.txt"
            combined_video = temp_dir / "_combined.mp4"
            temp_artifacts.extend([concat_list_path, combined_video])

            concat_lines = [f"file '{escape_concat_demuxer_path(p)}'" for p in clip_paths]
            concat_list_path.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
            print("  Concatenating clips...")
            run_subprocess(
                [
                    "ffmpeg", "-y",
                    "-f", "concat", "-safe", "0",
                    "-i", str(concat_list_path),
                    "-c", "copy",
                    str(combined_video),
                ],
                "Concatenating video clips",
            )

        print(f"\n[5/5] Mastering audio, burning captions & exporting ({voice_duration:.2f}s)...")
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1",
            "-i", str(combined_video),
            "-i", str(voice_path),
        ]

        has_captions = srt_path.exists() and bool(srt_path.read_text(encoding="utf-8").strip())
        if has_captions:
            escaped_srt = escape_ffmpeg_filter_path(srt_path)
            force_style = (
                "FontName=Segoe UI,"
                "FontSize=16,"
                "Bold=1,"
                "PrimaryColour=&H00FFFFFF,"
                "OutlineColour=&H00000000,"
                "BackColour=&H99000000,"
                "BorderStyle=1,"
                "Outline=2.5,"
                "Shadow=1.5,"
                "Alignment=2,"
                "MarginL=18,"
                "MarginR=18,"
                "MarginV=72"
            )
            cmd.extend(["-vf", f"subtitles='{escaped_srt}':force_style='{force_style}'"])

        # Studio voice mastering: remove rumble, add vocal clarity, compress & normalize to -14 LUFS
        voice_af = (
            "highpass=f=85,"
            "equalizer=f=3200:t=q:w=1.2:g=2,"
            "acompressor=threshold=-18dB:ratio=3:attack=5:release=60,"
            "loudnorm=I=-14:TP=-1.5:LRA=7"
        )

        cmd.extend([
            "-af", voice_af,
            "-t", f"{voice_duration:.3f}",
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            str(output_path),
        ])

        run_subprocess(cmd, "Final video export")

    finally:
        for artifact in temp_artifacts:
            if artifact.exists():
                try:
                    artifact.unlink()
                except OSError:
                    pass

    print(f"\n[Done] Final edited 9:16 Reel exported to: {output_path}")


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
def main() -> None:
    load_dotenv(BASE_DIR / ".env")
    ensure_directories()
    check_ffmpeg_installed()

    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
    elevenlabs_api_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    pexels_api_key = os.getenv("PEXELS_API_KEY", "").strip()

    user_cfg = get_user_inputs()

    tts_text, scenes = plan_script_and_scenes(
        mode=user_cfg["mode"],
        topic=user_cfg["topic"],
        user_script=user_cfg["user_script"],
        duration_sec=user_cfg["duration"],
        language_hint=user_cfg["voice_cfg"]["language_hint"],
        api_key=gemini_api_key,
        script_path=SCRIPT_PATH,
    )

    generate_voiceover(
        tts_text=tts_text,
        voice=user_cfg["voice_cfg"]["voice"],
        rate=user_cfg["voice_cfg"]["rate"],
        output_path=VOICE_PATH,
        elevenlabs_api_key=elevenlabs_api_key,
    )

    generate_captions(
        audio_path=VOICE_PATH,
        srt_path=CAPTIONS_PATH,
        tts_text=tts_text,
        language=user_cfg["voice_cfg"]["whisper_lang"],
    )

    assemble_and_edit_video(
        user_cfg=user_cfg,
        scenes=scenes,
        gemini_api_key=gemini_api_key,
        pexels_api_key=pexels_api_key,
        voice_path=VOICE_PATH,
        srt_path=CAPTIONS_PATH,
        temp_dir=TEMP_DIR,
        output_path=FINAL_VIDEO_PATH,
    )


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled by user.")
        sys.exit(130)
