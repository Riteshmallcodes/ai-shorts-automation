"""Autonomous Inside Out 9:16 video renderer with voice fallback (ElevenLabs -> Edge-TTS)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable

from app import gemini_tts, style_themes
from app.inside_out_template import AUTO_SHOTS_JS, EXTRA_KIT_JS

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
PROJECTS_DIR = BASE_DIR / "projects"

SKILL_DIR = Path.home() / ".gemini" / "config" / "skills" / "ai-antigravity-video-skill"
INSIDE_OUT_EXAMPLE = SKILL_DIR / "styles" / "inside-out" / "example"
SKILL_SCRIPTS_DIR = SKILL_DIR / "scripts"
FACELESS_VENV_PY = Path.home() / ".faceless-shorts" / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _find_windows_ffmpeg_bin() -> Path | None:
    if os.name != "nt":
        return None
    candidates: list[Path] = []
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    if local_app_data:
        winget_base = Path(local_app_data) / "Microsoft" / "WinGet"
        candidates.append(winget_base / "Links")
        pkg_dir = winget_base / "Packages"
        if pkg_dir.exists():
            for exe in pkg_dir.glob("Gyan.FFmpeg*/*/bin/ffmpeg.exe"):
                candidates.append(exe.parent)
    candidates.extend([Path(r"C:\ffmpeg\bin"), Path(r"C:\Program Files\ffmpeg\bin")])
    for folder in candidates:
        if (folder / "ffmpeg.exe").is_file() and (folder / "ffprobe.exe").is_file():
            return folder
    return None


def build_runtime_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    if shutil.which("ffmpeg") is None:
        ff = _find_windows_ffmpeg_bin()
        if ff is not None:
            env["PATH"] = f"{ff}{os.pathsep}{env.get('PATH', '')}"
    return env


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:36] or "short"


def _fallback_edge_voice(language: str) -> str:
    lang = language.lower().strip()
    if lang == "english":
        return "en-IN-PrabhatNeural"
    return "hi-IN-MadhurNeural"


def _run_cmd(cmd: list[str], cwd: Path, env: dict[str, str], label: str) -> str:
    res = subprocess.run(
        cmd,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        tail = "\n".join((res.stderr or res.stdout).strip().splitlines()[-15:])
        raise RuntimeError(f"{label} failed (exit {res.returncode}):\n{tail}")
    return res.stdout


def render_inside_out_video(
    video_id: int,
    topic: str,
    language: str,
    voice: str,
    voice_fallback: bool,
    script_payload: dict[str, Any],
    style: str = "inside-out",
    show_subtitles: bool = False,
    on_stage: Callable[[str, str], None] | None = None,
) -> dict[str, Any]:
    """Create project workspace, apply style theme, generate voice (with fallback), sync captions, mix, and render MP4."""
    if not INSIDE_OUT_EXAMPLE.is_dir():
        raise FileNotFoundError(f"Inside Out skill template missing at {INSIDE_OUT_EXAMPLE}")
    if not FACELESS_VENV_PY.is_file():
        raise FileNotFoundError(f"Skill Python venv missing at {FACELESS_VENV_PY}")

    env = build_runtime_env()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

    resolved_style = style_themes.resolve_style_for_video(style, video_id)
    theme = style_themes.get_theme(resolved_style)

    slug = _slugify(topic)
    proj_dir = PROJECTS_DIR / f"v{video_id}_{slug}"
    if proj_dir.exists():
        shutil.rmtree(proj_dir, ignore_errors=True)
    shutil.copytree(INSIDE_OUT_EXAMPLE, proj_dir)

    # 1. Write script.json + theme-styled lib.js, captions.js, storyboard.js, shots.js + extend kit.js
    voice_used = voice
    script_data = {
        "title": script_payload["title"],
        "voice": voice_used,
        "lang": "en" if language.lower().strip() == "english" else "hi",
        "speed": 1.06,
        "lead": 0.25,
        "outro": 0.85,
        "gap": 0.22,
        "music": theme["music"],
        "style": resolved_style,
        "sources": ["AI-researched autonomous tech short"],
        "lines": script_payload["lines"],
    }
    script_path = proj_dir / "script.json"
    script_path.write_text(json.dumps(script_data, indent=2, ensure_ascii=True), encoding="utf-8")

    lib_path = proj_dir / "src" / "core" / "lib.js"
    lib_path.write_text(style_themes.patch_lib_js_palette(lib_path.read_text(encoding="utf-8"), resolved_style), encoding="utf-8")

    cap_path = proj_dir / "src" / "core" / "captions.js"
    cap_text = cap_path.read_text(encoding="utf-8")
    cap_text = re.sub(r"export function drawCaption[\s\S]*$", style_themes.build_themed_draw_caption_js(resolved_style, enabled=show_subtitles), cap_text)
    cap_path.write_text(cap_text, encoding="utf-8")

    kit_path = proj_dir / "src" / "core" / "kit.js"
    kit_path.write_text(kit_path.read_text(encoding="utf-8") + "\n" + EXTRA_KIT_JS, encoding="utf-8")

    storyboard_path = proj_dir / "src" / "storyboard.js"
    storyboard_path.write_text(
        f"export const STORYBOARD = {json.dumps(script_payload['storyboard'], indent=2, ensure_ascii=False)};\n",
        encoding="utf-8",
    )

    shots_js = re.sub(
        r"function drawBg\(bg, t\) \{[\s\S]*?\n\}",
        style_themes.build_themed_draw_bg_js(resolved_style),
        AUTO_SHOTS_JS,
        count=1,
    )
    shots_path = proj_dir / "src" / "shots.js"
    shots_path.write_text(shots_js, encoding="utf-8")

    # 2. Voiceover generation (with retry + ElevenLabs -> Edge-TTS -> Offline Kokoro fallback)
    if on_stage:
        on_stage("voicing", f"Generating voiceover ({voice_used})...")

    def _run_voice_retry(label: str, attempts: int = 3) -> None:
        last_err: Exception | None = None
        for att in range(attempts):
            try:
                _run_cmd(
                    [str(FACELESS_VENV_PY), str(SKILL_SCRIPTS_DIR / "voice.py"), str(proj_dir)],
                    cwd=proj_dir,
                    env=env,
                    label=label,
                )
                return
            except Exception as err:
                last_err = err
                msg = str(err)
                transient = any(
                    k in msg
                    for k in ("getaddrinfo", "ClientConnector", "URLError", "timed out", "Temporary failure", "503", "502", "Connection")
                )
                if transient and att + 1 < attempts:
                    if on_stage:
                        on_stage("voicing", f"Network/DNS glitch during {label}; retrying in {2 * (att + 1)}s...")
                    time.sleep(2 * (att + 1))
                    continue
                raise
        if last_err:
            raise last_err

    try:
        if gemini_tts.is_gemini_voice(voice_used):
            gemini_tts.synthesize_gemini_project(
                proj_dir=proj_dir,
                lines=script_payload["lines"],
                voice_id=voice_used,
                language=language,
                speed=1.05,
            )
        else:
            _run_voice_retry("Voice generation", attempts=3)
    except Exception as exc:
        if not voice_fallback:
            raise

        gem_done = False
        if not gemini_tts.is_gemini_voice(voice_used):
            if on_stage:
                on_stage("voicing", f"Primary voice ({voice_used}) unavailable; switching to trending Gemini Charon voice...")
            try:
                voice_used = "gem_charon"
                gemini_tts.synthesize_gemini_project(
                    proj_dir=proj_dir,
                    lines=script_payload["lines"],
                    voice_id=voice_used,
                    language=language,
                    speed=1.05,
                )
                gem_done = True
            except Exception as gem_exc:
                exc = gem_exc

        edge_done = gem_done
        if not edge_done and voice_used not in ("en-US-AndrewMultilingualNeural", "en-US-BrianMultilingualNeural", "hi-IN-MadhurNeural", "hi-IN-SwaraNeural", "en-IN-PrabhatNeural", "en-IN-NeerjaExpressiveNeural"):
            fallback_voice = "en-IN-PrabhatNeural" if language.lower().strip() == "english" else "en-US-AndrewMultilingualNeural"
            if on_stage:
                on_stage("voicing", f"Switching to Edge-TTS creator voice ({fallback_voice})...")
            voice_used = fallback_voice
            script_data["voice"] = voice_used
            script_path.write_text(json.dumps(script_data, indent=2, ensure_ascii=True), encoding="utf-8")
            try:
                _run_voice_retry("Fallback Edge-TTS voice generation", attempts=3)
                edge_done = True
            except Exception as edge_exc:
                exc = edge_exc

        if not edge_done:
            kokoro_model = Path.home() / ".faceless-shorts" / "kokoro" / "kokoro-v1.0.onnx"
            if not kokoro_model.is_file():
                raise exc
            if on_stage:
                on_stage("voicing", "Online TTS unreachable (DNS/network offline); using local offline AI voice (am_michael)...")
            voice_used = "am_michael"
            script_data["voice"] = voice_used
            # Strip Devanagari 'tts' for offline Kokoro so Roman/English 'text' is spoken cleanly
            script_data["lines"] = [
                {k: v for k, v in ln.items() if k != "tts"}
                for ln in script_data["lines"]
            ]
            script_path.write_text(json.dumps(script_data, indent=2, ensure_ascii=True), encoding="utf-8")
            _run_voice_retry("Offline Kokoro fallback voice generation", attempts=1)

    # 3. Word timing alignment + check + cues + mix + video render
    if on_stage:
        on_stage("rendering", "Syncing captions, sound cues & rendering 1080x1920 MP4...")

    _run_cmd(
        [str(FACELESS_VENV_PY), str(SKILL_SCRIPTS_DIR / "words.py"), str(proj_dir)],
        cwd=proj_dir,
        env=env,
        label="Word timing alignment",
    )
    check_out = _run_cmd(["node", "tools/capture.mjs", "check"], cwd=proj_dir, env=env, label="Scene check")
    if "CHECK OK" not in check_out:
        raise RuntimeError(f"Scene check did not report CHECK OK:\n{check_out}")

    _run_cmd(["node", "tools/capture.mjs", "cues"], cwd=proj_dir, env=env, label="Sound cues extraction")
    _run_cmd([str(FACELESS_VENV_PY), "tools/mix.py", "."], cwd=proj_dir, env=env, label="Audio mastering & mix")

    local_render = proj_dir / "renders" / f"auto_{video_id}_{slug}.mp4"
    _run_cmd(
        ["node", "tools/capture.mjs", "video", str(local_render)],
        cwd=proj_dir,
        env=env,
        label="MP4 video render",
    )

    final_output = OUTPUT_DIR / f"auto_{video_id}_{slug}.mp4"
    shutil.copyfile(local_render, final_output)

    lines_meta = json.loads((proj_dir / "data" / "lines.json").read_text(encoding="utf-8"))
    return {
        "project_dir": str(proj_dir),
        "video_path": str(final_output),
        "voice_used": voice_used,
        "duration_sec": float(lines_meta.get("duration") or 0.0),
    }
