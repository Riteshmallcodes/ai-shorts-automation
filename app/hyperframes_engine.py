"""HyperFrames 9:16 animated Shorts renderer powered by the installed HyperFrames CLI + Gemini 3.8 TTS."""

from __future__ import annotations

import html
import json
import math
import os
import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any, Callable

import numpy as np

from app import shorts_director, db, gemini_tts, media_prep, style_themes, video_engine

BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
PROJECTS_DIR = BASE_DIR / "projects"

HYPERFRAMES_CLI_JS = BASE_DIR / ".agents" / "skills" / "hyperframes" / "scripts" / "plugin-cli.mjs"
SFX_SOURCE_DIR = BASE_DIR / ".agents" / "skills" / "media-use" / "audio" / "assets" / "sfx"
FONTS_SOURCE_DIR = BASE_DIR / ".agents" / "skills" / "hyperframes" / "assets" / "frame-presets" / "code-editorial" / "fonts"
POPPINS_BOLD_FONT = BASE_DIR / "data" / "fonts" / "Poppins-Bold.ttf"
WINDOWS_NIRMALA_FONT = Path(r"C:\Windows\Fonts\Nirmala.ttc")

HF_STYLE_VARS: dict[str, dict[str, str]] = {
    "neon-cyber": {
        "ground": "#070b14",
        "surface": "#0f172a",
        "surface2": "#162238",
        "ink": "#f8fafc",
        "muted": "#94a3b8",
        "accent": "#a3e635",
        "accent2": "#22d3ee",
        "hero_accent": "#a3e635",
        "hero_accent2": "#22d3ee",
        "danger": "#ff3366",
        "border": "#22d3ee",
        "grid": "rgba(34, 211, 238, 0.11)",
        "card_shadow": "0 20px 50px rgba(0, 0, 0, 0.55)",
        "font": "'InterLocal', 'NirmalaLocal', sans-serif",
    },
    "pastel-studio": {
        "ground": "#ede9fe",
        "surface": "#ffffff",
        "surface2": "#fef9c3",
        "ink": "#18181b",
        "muted": "#52525b",
        "accent": "#fcee54",
        "accent2": "#8b5cf6",
        "hero_accent": "#4c1d95",
        "hero_accent2": "#0f766e",
        "danger": "#dc2626",
        "border": "#18181b",
        "grid": "rgba(24, 24, 27, 0.06)",
        "card_shadow": "8px 10px 0 #18181b",
        "font": "'InterLocal', 'NirmalaLocal', sans-serif",
    },
    "noir-dossier": {
        "ground": "#111115",
        "surface": "#1c1c24",
        "surface2": "#272732",
        "ink": "#fafafa",
        "muted": "#a1a1aa",
        "accent": "#fde047",
        "accent2": "#e11d48",
        "hero_accent": "#fde047",
        "hero_accent2": "#fb7185",
        "danger": "#e11d48",
        "border": "#f4f4f5",
        "grid": "rgba(255, 255, 255, 0.06)",
        "card_shadow": "0 22px 55px rgba(0, 0, 0, 0.65)",
        "font": "'InterLocal', 'NirmalaLocal', sans-serif",
    },
    "paper-atlas": {
        "ground": "#f3e8ce",
        "surface": "#fffdf7",
        "surface2": "#f7ebd0",
        "ink": "#2b2118",
        "muted": "#6b5744",
        "accent": "#e9c46a",
        "accent2": "#2a9d8f",
        "hero_accent": "#9a3412",
        "hero_accent2": "#0f766e",
        "danger": "#b91c1c",
        "border": "#2b2118",
        "grid": "rgba(139, 94, 52, 0.14)",
        "card_shadow": "8px 10px 0 #2b2118",
        "font": "'InterLocal', 'NirmalaLocal', serif",
    },
    "chalk-sketch": {
        "ground": "#11241d",
        "surface": "#183329",
        "surface2": "#1f4235",
        "ink": "#f8fafc",
        "muted": "#99f6e4",
        "accent": "#facc15",
        "accent2": "#38bdf8",
        "hero_accent": "#facc15",
        "hero_accent2": "#38bdf8",
        "danger": "#f87171",
        "border": "#f8fafc",
        "grid": "rgba(255, 255, 255, 0.09)",
        "card_shadow": "0 18px 42px rgba(0, 0, 0, 0.45)",
        "font": "'InterLocal', 'NirmalaLocal', sans-serif",
    },
    "inside-out": {
        "ground": "#150f35",
        "surface": "#1e1650",
        "surface2": "#281f66",
        "ink": "#ffffff",
        "muted": "#bae6fd",
        "accent": "#ffe066",
        "accent2": "#22d3ee",
        "hero_accent": "#ffe066",
        "hero_accent2": "#22d3ee",
        "danger": "#ff3366",
        "border": "#22d3ee",
        "grid": "rgba(34, 211, 238, 0.12)",
        "card_shadow": "0 20px 50px rgba(0, 0, 0, 0.55)",
        "font": "'InterLocal', 'NirmalaLocal', sans-serif",
    },
}


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:32] or "short"


def _esc(val: Any) -> str:
    # Strip CSS/JS block comments so HyperFrames lint never sees /* ... */ inside HTML text nodes
    s = re.sub(r"/\*+\s*(.*?)\s*\*+/", r"// \1", str(val or ""))
    s = s.replace("/*", "//").replace("*/", "")
    return html.escape(s, quote=True)


def _run_hf_cli(args: list[str], cwd: Path, env: dict[str, str], label: str, timeout_sec: int = 480) -> str:
    cmd = ["node", str(HYPERFRAMES_CLI_JS), *args]
    try:
        res = subprocess.run(
            cmd,
            cwd=str(cwd),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_sec,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"HyperFrames {label} timed out after {timeout_sec}s.") from exc
    if res.returncode != 0:
        tail = "\n".join((res.stderr or res.stdout).strip().splitlines()[-18:])
        raise RuntimeError(f"HyperFrames {label} failed (exit {res.returncode}):\n{tail}")
    return res.stdout


def _generate_emotional_bgm_wav(
    dest: Path,
    duration_sec: float,
    cut_windows: list[tuple[float, float, bool]],
) -> None:
    """Create a 48kHz Stereo BGM track with 5-stage emotional progression synced to the story arc."""
    sr = 48000
    n_samples = max(sr, int((duration_sec + 0.5) * sr))
    t = np.arange(n_samples, dtype=np.float64) / sr

    # Determine exact story arc boundaries from storyboard
    n_cuts = len(cut_windows)
    t_hook_end = cut_windows[0][1] if n_cuts >= 1 else min(4.0, duration_sec * 0.14)
    danger_idxs = [i for i, (_, _, d) in enumerate(cut_windows) if d and i > 0 and i < n_cuts - 1]
    t_danger_start = cut_windows[danger_idxs[0]][0] if danger_idxs else duration_sec * 0.45
    t_danger_end = cut_windows[danger_idxs[-1]][1] if danger_idxs else duration_sec * 0.68
    t_cta_start = cut_windows[-1][0] if n_cuts >= 2 else max(duration_sec - 4.0, duration_sec * 0.88)

    # 1. Hook (Suspense D minor drone + soft sub)
    hook_pad = (
        0.45 * np.sin(2 * math.pi * 146.83 * t)
        + 0.30 * np.sin(2 * math.pi * 220.00 * t)
        + 0.25 * np.sin(2 * math.pi * 174.61 * t)
    ) * (0.65 + 0.35 * np.sin(2 * math.pi * 1.5 * t))

    # 2. Tech Explanation (Clean 116 BPM plucky arpeggio + warm pad)
    arp_freqs = np.array([220.0, 261.63, 329.63, 392.0, 329.63, 261.63, 293.66, 349.23])
    step_idx = (t * 3.867).astype(int) % len(arp_freqs)
    step_phase = (t * 3.867) % 1.0
    pluck_env = np.exp(-5.5 * step_phase)
    tech_sig = (
        0.40 * np.sin(2 * math.pi * 164.81 * t)
        + 0.32 * np.sin(2 * math.pi * arp_freqs[step_idx] * t) * pluck_env
        + 0.16 * np.sin(2 * math.pi * 246.94 * t)
    )

    # 3. Danger (Tension build-up minor 2nd shimmer + tighter 8th pulse)
    tension_pulse = 0.50 + 0.50 * np.sin(2 * math.pi * 3.2 * t)
    danger_sig = (
        0.42 * np.sin(2 * math.pi * 146.83 * t)
        + 0.30 * np.sin(2 * math.pi * 155.56 * t)
        + 0.25 * np.sin(2 * math.pi * 293.66 * t)
    ) * tension_pulse

    # 4. Solution (Bright positive Major 9th uplift: F - G - C shimmer)
    sol_sig = (
        0.38 * np.sin(2 * math.pi * 174.61 * t)
        + 0.32 * np.sin(2 * math.pi * 261.63 * t)
        + 0.28 * np.sin(2 * math.pi * 329.63 * t)
        + 0.22 * np.sin(2 * math.pi * 392.00 * t) * (0.60 + 0.40 * np.sin(2 * math.pi * 2.0 * t))
    )

    # 5. Ending Branded Resolve (Warm C major resolve chord + soft chime tail)
    end_sig = (
        0.42 * np.sin(2 * math.pi * 196.00 * t)
        + 0.35 * np.sin(2 * math.pi * 261.63 * t)
        + 0.28 * np.sin(2 * math.pi * 392.00 * t)
        + 0.18 * np.sin(2 * math.pi * 523.25 * t)
    )

    def _smooth_mask(a: float, b: float, xfade: float = 0.65) -> np.ndarray:
        up = np.clip((t - (a - xfade * 0.5)) / xfade, 0.0, 1.0)
        dn = np.clip(((b + xfade * 0.5) - t) / xfade, 0.0, 1.0)
        return up * dn

    w_hook = np.clip(((t_hook_end + 0.35) - t) / 0.7, 0.0, 1.0)
    w_danger = _smooth_mask(t_danger_start, t_danger_end) if danger_idxs else np.zeros_like(t)
    w_end = np.clip((t - (t_cta_start - 0.35)) / 0.7, 0.0, 1.0)
    w_sol = _smooth_mask(t_danger_end, t_cta_start)
    w_tech = np.clip(1.0 - np.maximum.reduce([w_hook, w_danger, w_sol, w_end]), 0.0, 1.0)

    w_sum = w_hook + w_tech + w_danger + w_sol + w_end + 1e-9
    mono = (w_hook * hook_pad + w_tech * tech_sig + w_danger * danger_sig + w_sol * sol_sig + w_end * end_sig) / w_sum

    # Gentle stereo chorus spread (creates rich headphone width while collapsing cleanly on phone speaker)
    detune = 0.10 * np.sin(2 * math.pi * 0.35 * t)
    left = mono + detune * np.sin(2 * math.pi * 261.63 * t) * 0.18
    right = mono - detune * np.sin(2 * math.pi * 261.63 * t) * 0.18

    fade_in = min(int(0.45 * sr), n_samples)
    fade_out = min(int(1.1 * sr), n_samples)
    env_curve = np.ones(n_samples, dtype=np.float64)
    env_curve[:fade_in] *= np.linspace(0.0, 1.0, fade_in)
    env_curve[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)

    left = left * env_curve
    right = right * env_curve
    peak = max(float(np.abs(left).max()), float(np.abs(right).max()), 1e-9)
    left = left / peak * 0.42
    right = right / peak * 0.42

    stereo = np.stack([left, right], axis=1)
    dest.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(dest), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _synthesize_voice(
    proj_dir: Path,
    topic: str,
    language: str,
    voice: str,
    voice_fallback: bool,
    script_payload: dict[str, Any],
    on_stage: Callable[[str, str], None] | None = None,
) -> tuple[str, float, list[dict[str, Any]]]:
    """Synthesize trending voice narration -> proj_dir/assets/narration.wav + lines timings."""
    voice_used = voice
    lines = script_payload["lines"]

    # Always write script.json first so fallback voice.py works too
    script_data = {
        "title": script_payload["title"],
        "voice": voice_used,
        "lang": "en" if language.lower().strip() == "english" else "hi",
        "speed": 1.05,
        "lead": 0.25,
        "outro": 0.75,
        "gap": 0.16,
        "music": "bed",
        "lines": lines,
    }
    script_path = proj_dir / "script.json"
    script_path.write_text(json.dumps(script_data, indent=2, ensure_ascii=True), encoding="utf-8")

    if on_stage:
        on_stage("voicing", f"Generating trending voiceover ({voice_used})...")

    used_gemini = False
    try:
        if gemini_tts.is_gemini_voice(voice_used):
            gemini_tts.synthesize_gemini_project(
                proj_dir=proj_dir,
                lines=lines,
                voice_id=voice_used,
                language=language,
                speed=1.00,
            )
            used_gemini = True
        else:
            has_skill_voice = video_engine.FACELESS_VENV_PY.is_file() and (video_engine.SKILL_SCRIPTS_DIR / "voice.py").is_file()
            if has_skill_voice:
                video_engine._run_cmd(
                    [str(video_engine.FACELESS_VENV_PY), str(video_engine.SKILL_SCRIPTS_DIR / "voice.py"), str(proj_dir)],
                    cwd=proj_dir,
                    env=video_engine.build_runtime_env(),
                    label="Voice generation",
                )
            else:
                gemini_tts.synthesize_edge_tts_project(
                    proj_dir=proj_dir,
                    lines=lines,
                    voice_name=voice_used,
                    language=language,
                    speed=1.05,
                )
    except Exception as exc:
        if not voice_fallback:
            raise
        if not gemini_tts.is_gemini_voice(voice_used):
            if on_stage:
                on_stage("voicing", f"Primary voice ({voice_used}) failed; switching to trending Gemini Charon...")
            try:
                voice_used = "gem_charon"
                gemini_tts.synthesize_gemini_project(
                    proj_dir=proj_dir,
                    lines=lines,
                    voice_id=voice_used,
                    language=language,
                    speed=1.00,
                )
                used_gemini = True
            except Exception as gem_exc:
                exc = gem_exc

        if not used_gemini:
            fallback_edge = "en-IN-PrabhatNeural" if language.lower().strip() == "english" else os.getenv("CP_HINDI_VOICE","hi-IN-MadhurNeural")
            if on_stage:
                on_stage("voicing", f"Switching to Edge-TTS creator voice ({fallback_edge})...")
            voice_used = fallback_edge
            script_data["voice"] = voice_used
            script_path.write_text(json.dumps(script_data, indent=2, ensure_ascii=True), encoding="utf-8")
            has_skill_voice = video_engine.FACELESS_VENV_PY.is_file() and (video_engine.SKILL_SCRIPTS_DIR / "voice.py").is_file()
            if has_skill_voice:
                video_engine._run_cmd(
                    [str(video_engine.FACELESS_VENV_PY), str(video_engine.SKILL_SCRIPTS_DIR / "voice.py"), str(proj_dir)],
                    cwd=proj_dir,
                    env=video_engine.build_runtime_env(),
                    label="Edge-TTS creator voiceover",
                )
            else:
                gemini_tts.synthesize_edge_tts_project(
                    proj_dir=proj_dir,
                    lines=lines,
                    voice_name=voice_used,
                    language=language,
                    speed=1.05,
                )

    script_data["voice"]=voice_used
    script_path.write_text(json.dumps(script_data,indent=2,ensure_ascii=False),encoding="utf-8")
    src_wav = proj_dir / "data" / "narration.wav"
    dst_wav = proj_dir / "assets" / "narration.wav"
    dst_wav.parent.mkdir(parents=True, exist_ok=True)
    # Resample cleanly to 48000 Hz mono stem before stereo dual-bus mastering
    env = video_engine.build_runtime_env()
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(src_wav), "-ar", "48000", "-ac", "1", str(dst_wav)],
        env=env,
        check=True,
    )

    meta = json.loads((proj_dir / "data" / "lines.json").read_text(encoding="utf-8"))
    return voice_used, float(meta["duration"]), list(meta["lines"])


def _copy_project_fonts(proj_dir: Path) -> str:
    """Package local woff2 + Windows Nirmala Devanagari font inside assets/fonts/ (zero network calls)."""
    fdir = proj_dir / "assets" / "fonts"
    fdir.mkdir(parents=True, exist_ok=True)
    rules: list[str] = []
    if FONTS_SOURCE_DIR.is_dir():
        for fname, family, weight in (
            ("Inter-400.woff2", "InterLocal", "400"),
            ("Inter-700.woff2", "InterLocal", "700"),
            ("JetBrainsMono-400.woff2", "JetBrainsMonoLocal", "400"),
            ("JetBrainsMono-700.woff2", "JetBrainsMonoLocal", "700"),
        ):
            src = FONTS_SOURCE_DIR / fname
            if src.is_file():
                shutil.copyfile(src, fdir / fname)
                rules.append(
                    f"@font-face {{ font-family: '{family}'; src: url('assets/fonts/{fname}') format('woff2'); font-weight: {weight}; font-style: normal; }}"
                )
    if POPPINS_BOLD_FONT.is_file():
        shutil.copyfile(POPPINS_BOLD_FONT, fdir / "Poppins-Bold.ttf")
        rules.append(
            "@font-face { font-family: 'PoppinsLocal'; src: url('assets/fonts/Poppins-Bold.ttf') format('truetype'); font-weight: 700 900; font-style: normal; }"
        )
    devanagari_candidates = [
        WINDOWS_NIRMALA_FONT,
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansDevanagari-Regular.ttf"),
        Path("/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf"),
        Path("/usr/share/fonts/truetype/freefont/FreeSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for font_src in devanagari_candidates:
        if font_src.is_file():
            dst_name = "Nirmala.ttc" if font_src.suffix.lower() == ".ttc" else font_src.name
            shutil.copyfile(font_src, fdir / dst_name)
            rules.append(
                f"@font-face {{ font-family: 'NirmalaLocal'; src: url('assets/fonts/{dst_name}') format('truetype'); font-weight: 100 900; font-style: normal; }}"
            )
            break
    return "\n      ".join(rules)


def _extract_jaw_keyframes(wav_path: Path, t_start: float, dur: float, step: float = 0.12) -> list[tuple[float, float]]:
    """Compute smoothed voice-energy jaw-opening levels (0.18 closed in pauses .. 1.0 open) for lip sync."""
    if not wav_path.is_file():
        return [(0.0, 0.2), (max(0.2, dur * 0.5), 0.7), (max(0.3, dur - 0.1), 0.2)]
    try:
        with wave.open(str(wav_path), "rb") as w:
            sr = w.getframerate()
            raw = w.readframes(w.getnframes())
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    except Exception:
        return [(0.0, 0.2), (max(0.2, dur * 0.5), 0.7), (max(0.3, dur - 0.1), 0.2)]

    i0 = max(0, int(t_start * sr))
    i1 = min(len(arr), int((t_start + dur) * sr))
    seg = arr[i0:i1]
    if len(seg) < int(0.05 * sr):
        return [(0.0, 0.18)]

    hop = max(1, int(step * sr))
    peak = max(0.04, float(np.percentile(np.abs(arr), 98)))
    frames: list[tuple[float, float]] = []
    for k in range(0, len(seg), hop):
        win = seg[k : k + hop]
        rms = float(np.sqrt(np.mean(win ** 2))) if len(win) else 0.0
        norm = min(1.0, rms / (peak * 0.38))
        jaw = 0.18 if norm < 0.18 else round(0.22 + 0.78 * norm, 2)
        frames.append((round(k / sr, 3), jaw))
    if len(frames) >= 2 and (dur - 0.06 - frames[-2][0]) < 0.11:
        frames.pop()
    if frames:
        frames[-1] = (round(max(0.0, dur - 0.06), 3), 0.18)
    return frames


def _build_presenter_svg(
    idx: int,
    theme: dict[str, str],
    emotion: str = "explain",
    pose: str = "point",
    closeup: bool = False,
) -> str:
    """Connected, mobile-readable presenter rig: shoulder-elbow-wrist-hand parented, 7 expressions, breathing & RMS lip sync."""
    hoodie = "#6366f1" if theme["ground"] == "#150f35" else theme["accent2"]
    sleeve_map = {
        "#6366f1": "#4f46e5",
        "#22d3ee": "#0891b2",
        "#8b5cf6": "#7c3aed",
        "#e11d48": "#be123c",
        "#2a9d8f": "#1e7e72",
        "#38bdf8": "#0284c7",
    }
    hoodie_hi = sleeve_map.get(hoodie, hoodie)
    skin = "#e6ac7e"
    danger = emotion in ("serious", "worried")
    accent = theme["danger"] if danger else theme["accent"]
    cyan = theme["accent2"]

    # Left arm ALWAYS connected deep inside left torso shoulder (104, 248) -> elbow -> wrist -> hand (ZERO floating circles)
    if pose == "phone":
        left_arm = (
            f'<g id="char_larm_{idx}">'
            f'<path d="M104 248 L60 260 L48 208" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<rect x="18" y="138" width="54" height="92" rx="12" fill="#0f172a" stroke="{cyan}" stroke-width="4.5"/>'
            f'<circle cx="45" cy="160" r="6" fill="#334155"/><circle cx="45" cy="178" r="5" fill="#475569"/>'
            f'<circle cx="48" cy="206" r="15" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'</g>'
        )
    elif pose == "think":
        left_arm = (
            f'<g id="char_larm_{idx}">'
            f'<path d="M104 248 L64 256 L84 188" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<circle cx="88" cy="182" r="16" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'</g>'
        )
    elif pose == "hands_up":
        left_arm = (
            f'<g id="char_larm_{idx}">'
            f'<path d="M104 248 L56 226 L48 156" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<circle cx="48" cy="148" r="17" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'<rect x="31" y="122" width="7" height="22" rx="3.5" fill="{skin}" stroke="#1e1b4b" stroke-width="1.5"/>'
            f'<rect x="40" y="118" width="7" height="24" rx="3.5" fill="{skin}" stroke="#1e1b4b" stroke-width="1.5"/>'
            f'<rect x="49" y="119" width="7" height="23" rx="3.5" fill="{skin}" stroke="#1e1b4b" stroke-width="1.5"/>'
            f'<rect x="58" y="124" width="7" height="19" rx="3.5" fill="{skin}" stroke="#1e1b4b" stroke-width="1.5"/>'
            f'</g>'
        )
    elif pose == "facepalm":
        left_arm = (
            f'<g id="char_larm_{idx}">'
            f'<path d="M104 248 L74 274 L94 290" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<circle cx="96" cy="291" r="15" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'</g>'
        )
    elif pose == "shield_pose":
        left_arm = (
            f'<g id="char_larm_{idx}">'
            f'<path d="M104 248 L62 252 L54 202" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<path d="M48 156 L78 168 V192 C78 212 64 226 48 232 C32 226 18 212 18 192 V168 Z" fill="#0891b2" stroke="{theme["border"]}" stroke-width="3.5"/>'
            f'<path d="M37 194 L45 202 L61 182" stroke="#ffffff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<circle cx="54" cy="200" r="14" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'</g>'
        )
    else:
        left_arm = (
            f'<g id="char_larm_{idx}">'
            f'<path d="M104 248 L74 274 L94 290" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<circle cx="96" cy="291" r="15" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'</g>'
        )

    # Right arm ALWAYS anchored & rotating via GSAP svgOrigin (216 248) deep inside right shoulder
    fg_arm = ""
    if pose == "thumbs_up" or pose == "shield_pose":
        right_arm = (
            f'<g id="char_arm_{idx}">'
            f'<path d="M216 248 L258 228 L266 160" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<rect x="251" y="138" width="30" height="26" rx="10" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'<rect x="258" y="114" width="12" height="28" rx="6" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'</g>'
        )
    elif pose == "facepalm":
        right_arm = (
            f'<g id="char_arm_{idx}">'
            f'<path d="M216 248 L256 218 L244 176" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'</g>'
        )
        fg_arm = (
            f'<g id="char_fgarm_{idx}">'
            f'<path d="M244 176 L210 120" stroke="{hoodie_hi}" stroke-width="26" stroke-linecap="round" fill="none"/>'
            f'<ellipse cx="204" cy="112" rx="18" ry="14" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'</g>'
        )
    elif pose in ("stop_palm", "wave", "shocked", "hands_up"):
        right_arm = (
            f'<g id="char_arm_{idx}">'
            f'<path d="M216 248 L262 222 L268 152" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<circle cx="268" cy="144" r="18" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'<rect x="251" y="116" width="7" height="23" rx="3.5" fill="{skin}" stroke="#1e1b4b" stroke-width="1.5"/>'
            f'<rect x="260" y="112" width="7" height="26" rx="3.5" fill="{skin}" stroke="#1e1b4b" stroke-width="1.5"/>'
            f'<rect x="269" y="113" width="7" height="25" rx="3.5" fill="{skin}" stroke="#1e1b4b" stroke-width="1.5"/>'
            f'<rect x="278" y="118" width="7" height="21" rx="3.5" fill="{skin}" stroke="#1e1b4b" stroke-width="1.5"/>'
            f'</g>'
        )
    elif pose == "point":
        right_arm = (
            f'<g id="char_arm_{idx}">'
            f'<path d="M216 248 L260 220 L262 144" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<circle cx="262" cy="136" r="16" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'<rect x="256" y="102" width="12" height="30" rx="6" fill="{skin}" stroke="#1e1b4b" stroke-width="2"/>'
            f'</g>'
        )
    else:
        right_arm = (
            f'<g id="char_arm_{idx}">'
            f'<path d="M216 248 L256 232 L264 178" stroke="{hoodie_hi}" stroke-width="32" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
            f'<ellipse cx="266" cy="170" rx="17" ry="13" fill="{skin}" stroke="#1e1b4b" stroke-width="2.5"/>'
            f'</g>'
        )

    # Emotion-driven brows & mouth resting shape
    if emotion == "shocked":
        brow_svg = '<path d="M114 88 Q130 74 144 88" stroke="#18181b" stroke-width="6" stroke-linecap="round"/><path d="M176 88 Q190 74 206 88" stroke="#18181b" stroke-width="6" stroke-linecap="round"/>'
        mouth_svg = '<ellipse cx="160" cy="158" rx="14" ry="14" fill="#500724" stroke="#18181b" stroke-width="2.5"/><ellipse cx="160" cy="164" rx="8" ry="4" fill="#fb7185"/>'
    elif emotion == "worried":
        brow_svg = '<path d="M114 100 Q130 88 144 90" stroke="#18181b" stroke-width="6" stroke-linecap="round"/><path d="M206 100 Q190 88 176 90" stroke="#18181b" stroke-width="6" stroke-linecap="round"/>'
        mouth_svg = '<path d="M140 164 Q160 148 180 164" stroke="#18181b" stroke-width="5.5" stroke-linecap="round" fill="none"/>'
    elif emotion == "confused":
        brow_svg = '<path d="M114 96 Q130 82 144 94" stroke="#18181b" stroke-width="6" stroke-linecap="round"/><path d="M176 102 Q190 100 206 98" stroke="#18181b" stroke-width="6" stroke-linecap="round"/>'
        mouth_svg = '<rect x="142" y="150" width="36" height="18" rx="9" fill="#500724" stroke="#18181b" stroke-width="2.5"/><rect x="148" y="152" width="24" height="4.5" rx="2" fill="#ffffff"/>'
    elif emotion == "serious":
        brow_svg = '<path d="M114 92 L144 103" stroke="#18181b" stroke-width="6.5" stroke-linecap="round"/><path d="M206 92 L176 103" stroke="#18181b" stroke-width="6.5" stroke-linecap="round"/>'
        mouth_svg = '<rect x="142" y="150" width="36" height="16" rx="8" fill="#500724" stroke="#18181b" stroke-width="2.5"/>'
    elif emotion == "eyebrow":
        brow_svg = '<path d="M114 88 Q130 76 144 88" stroke="#18181b" stroke-width="6" stroke-linecap="round"/><path d="M176 100 Q190 98 206 100" stroke="#18181b" stroke-width="6" stroke-linecap="round"/>'
        mouth_svg = '<rect x="142" y="148" width="36" height="20" rx="10" fill="#500724" stroke="#18181b" stroke-width="2.5"/><rect x="148" y="150" width="24" height="5" rx="2.5" fill="#ffffff"/>'
    else:
        # Happy / friendly smile
        brow_svg = '<path d="M114 95 Q130 84 144 95" stroke="#18181b" stroke-width="6" stroke-linecap="round"/><path d="M176 95 Q190 84 206 95" stroke="#18181b" stroke-width="6" stroke-linecap="round"/>'
        mouth_svg = '<path d="M138 148 Q160 174 182 148 Z" fill="#500724" stroke="#18181b" stroke-width="2.5"/><rect x="146" y="149" width="28" height="5" rx="2.5" fill="#ffffff"/><ellipse cx="160" cy="161" rx="9" ry="3.5" fill="#fb7185"/>'

    rig_cls = "presenter-rig closeup" if closeup else "presenter-rig"
    return f"""
    <div id="presenter_{idx}" class="{rig_cls}" data-layout-ignore aria-hidden="true">
      <svg width="410" height="390" viewBox="0 0 320 305" fill="none">
        <g id="char_body_{idx}" style="transform-box:fill-box;transform-origin:center bottom">
          {left_arm}
          {right_arm}
          <!-- Broad Shouldered Hoodie Torso (anchors sleeves cleanly inside shoulders) -->
          <path d="M62 304 C66 244 88 220 126 218 L194 218 C232 220 254 244 258 304 Z" fill="{hoodie}" stroke="#1e1b4b" stroke-width="4.5"/>
          <path d="M118 224 C138 246 182 246 202 224" stroke="#312e81" stroke-width="7" fill="none" stroke-linecap="round"/>
          <line x1="136" y1="240" x2="132" y2="278" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
          <line x1="184" y1="240" x2="188" y2="278" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
          <text x="160" y="286" text-anchor="middle" fill="{accent}" font-family="JetBrainsMonoLocal, monospace" font-size="24" font-weight="900">&lt;/&gt;</text>
          <!-- Articulated Head Group -->
          <g id="char_head_{idx}">
            <rect x="142" y="180" width="36" height="38" rx="14" fill="#d99b6c"/>
            <circle cx="102" cy="126" r="14" fill="#d99b6c" stroke="#1e1b4b" stroke-width="3"/>
            <circle cx="218" cy="126" r="14" fill="#d99b6c" stroke="#1e1b4b" stroke-width="3"/>
            <ellipse cx="160" cy="122" rx="58" ry="62" fill="#e6ac7e" stroke="#1e1b4b" stroke-width="3.5"/>
            <path d="M96 112 C92 50 228 44 224 112 C212 82 186 74 158 80 C130 74 106 90 96 112 Z" fill="#18181b"/>
            <path d="M120 62 C146 32 198 40 214 72 C188 60 156 56 120 62 Z" fill="#27272a"/>
            <g id="char_brows_{idx}">{brow_svg}</g>
            <rect x="110" y="106" width="44" height="36" rx="10" fill="#ffffff" stroke="#18181b" stroke-width="5"/>
            <rect x="166" y="106" width="44" height="36" rx="10" fill="#ffffff" stroke="#18181b" stroke-width="5"/>
            <line x1="154" y1="123" x2="166" y2="123" stroke="#18181b" stroke-width="5"/>
            <g id="char_pupils_{idx}">
              <circle cx="132" cy="124" r="10" fill="#111827"/>
              <circle cx="188" cy="124" r="10" fill="#111827"/>
              <circle cx="135" cy="120" r="3.4" fill="#ffffff"/>
              <circle cx="191" cy="120" r="3.4" fill="#ffffff"/>
            </g>
            <g id="char_lids_{idx}">
              <rect x="114" y="110" width="36" height="28" rx="8" fill="#e6ac7e" opacity="0"/>
              <rect x="170" y="110" width="36" height="28" rx="8" fill="#e6ac7e" opacity="0"/>
            </g>
            <g id="char_mouth_{idx}" style="transform-box:fill-box;transform-origin:center center">{mouth_svg}</g>
          </g>
          {fg_arm}
        </g>
      </svg>
    </div>
    """


def _generate_clean_sfx_library(sfx_dir: Path, avail_sfx: dict[str, Path]) -> None:
    """Synthesize pure, distortion-free 48kHz WAV SFX (no harsh scratching or static glitches)."""
    sr = 48000

    def _save_wav(name: str, sig: np.ndarray) -> None:
        p = sfx_dir / name
        sig = sig / (float(np.abs(sig).max()) + 1e-9) * 0.65
        pcm = np.clip(sig * 32767.0, -32768, 32767).astype(np.int16)
        with wave.open(str(p), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm.tobytes())
        avail_sfx[name] = p

    # 1. Warm controlled opening sub impact (softer -2.5dB punch, zero boom distortion)
    t1 = np.arange(int(0.26 * sr)) / sr
    freq1 = 92.0 * np.exp(-6.5 * t1) + 46.0
    _save_wav("sfx_sub_hit.wav", np.sin(2 * math.pi * np.cumsum(freq1) / sr) * np.exp(-10.0 * t1) * 0.75)

    # 2. Clean two-tone soft warning sonar (ZERO harsh electronic scratching!)
    t2 = np.arange(int(0.24 * sr)) / sr
    tone2 = np.where(t2 < 0.11, np.sin(2 * math.pi * 466.16 * t2), np.sin(2 * math.pi * 349.23 * t2))
    env2 = np.exp(-10.0 * (t2 % 0.12)) * np.minimum(1.0, t2 / 0.01)
    _save_wav("sfx_warning_sonar.wav", tone2 * env2 * 0.60)

    # 3. Soft 3-tick counting chime for number reveals
    t3 = np.arange(int(0.32 * sr)) / sr
    sig3 = np.zeros_like(t3)
    for k, freq in enumerate((784.0, 987.77, 1174.66)):
        t_off = t3 - k * 0.09
        m = (t_off >= 0) & (t_off < 0.12)
        sig3[m] += np.sin(2 * math.pi * freq * t_off[m]) * np.exp(-26.0 * t_off[m])
    _save_wav("sfx_count_tick.wav", sig3 * 0.65)

    # 4. Shield activation lock click + warm harmonic chime
    t4 = np.arange(int(0.38 * sr)) / sr
    sig4 = (
        0.5 * np.sin(2 * math.pi * 523.25 * t4)
        + 0.35 * np.sin(2 * math.pi * 783.99 * t4)
        + 0.25 * np.sin(2 * math.pi * 1046.5 * t4)
    ) * np.exp(-8.5 * t4) * np.minimum(1.0, t4 / 0.008)
    _save_wav("sfx_shield_lock.wav", sig4 * 0.70)

    # 5. Short crisp branded 3-note ending chime (clean decay, never overly long)
    t5 = np.arange(int(0.62 * sr)) / sr
    sig5 = np.zeros_like(t5)
    for k, freq in enumerate((523.25, 659.25, 783.99)):
        t_off = t5 - k * 0.10
        m = t_off >= 0
        sig5[m] += np.sin(2 * math.pi * freq * t_off[m]) * np.exp(-6.5 * t_off[m]) * np.minimum(1.0, t_off[m] / 0.01)
    _save_wav("sfx_brand_chime.wav", sig5 * 0.72)

    # 6. Soft tactile delete/pop click (for database/document deletion cues)
    t6 = np.arange(int(0.14 * sr)) / sr
    freq6 = 620.0 * np.exp(-22.0 * t6) + 180.0
    _save_wav("sfx_delete_click.wav", np.sin(2 * math.pi * np.cumsum(freq6) / sr) * np.exp(-24.0 * t6) * 0.65)

    # 7. Crisp digital shutdown drop (for offline/server-down beats - zero harsh static!)
    t7 = np.arange(int(0.42 * sr)) / sr
    freq7 = 520.0 * np.exp(-5.2 * t7) + 95.0
    sig7 = np.sin(2 * math.pi * np.cumsum(freq7) / sr) * np.exp(-5.8 * t7) * np.minimum(1.0, t7 / 0.015)
    _save_wav("sfx_shutdown.wav", sig7 * 0.68)

    # 8. Clean airy digital swipe (for smooth explanation transitions)
    t8 = np.arange(int(0.20 * sr)) / sr
    freq8 = 320.0 + 900.0 * (t8 / 0.20)
    sig8 = np.sin(2 * math.pi * np.cumsum(freq8) / sr) * np.sin(math.pi * t8 / 0.20) ** 1.5
    _save_wav("sfx_swipe.wav", sig8 * 0.45)


def _select_scene_sfx(
    storyboard: list[dict[str, Any]],
    cut_windows: list[tuple[float, float, bool]],
    avail_sfx: dict[str, Path],
) -> tuple[list[tuple[float, Path, float]], list[str]]:
    """Select varied, clean, non-scratching SFX matched to visual actions with zero consecutive repeats."""
    n = min(len(storyboard), len(cut_windows))
    events: list[tuple[float, Path, float]] = []
    labels: list[str] = [""] * n
    used_counts: dict[str, int] = {}
    last_sfx = ""
    first_sol_idx = -1

    danger_seen = False
    for i in range(1, n - 1):
        if storyboard[i].get("danger"):
            danger_seen = True
        elif danger_seen and first_sol_idx == -1:
            first_sol_idx = i

    def _pick(candidates: list[str]) -> str:
        for name in candidates:
            if name not in avail_sfx or name == last_sfx:
                continue
            if used_counts.get(name, 0) >= 2:
                continue
            return name
        return ""

    for i in range(n):
        sc = storyboard[i]
        stype = str(sc.get("scene_type") or "")
        danger = bool(sc.get("danger", False))
        t_start = cut_windows[i][0]
        dur = cut_windows[i][1] - cut_windows[i][0]
        chosen = ""

        layout_kind = str(sc.get("world") or sc.get("cp_layout") or "").strip().lower()
        if layout_kind in ("opener", "stamp"):
            chosen = _pick(["sfx_sub_hit.wav", "impact-bass-1.mp3"])
            if chosen:
                events.append((round(t_start + 0.06, 3), avail_sfx[chosen], 0.40))
        elif layout_kind in ("openscreen", "phone"):
            chosen = _pick(["click-soft.mp3", "sfx_delete_click.wav"])
            if chosen:
                events.append((round(t_start + dur * 0.46, 3), avail_sfx[chosen], 0.44))
        elif layout_kind in ("evidence", "type"):
            chosen = _pick(["pop.mp3", "sparkle.mp3"])
            if chosen:
                events.append((round(t_start + 0.36, 3), avail_sfx[chosen], 0.34))
        elif layout_kind in ("split", "compare"):
            chosen = _pick(["whoosh-short.mp3", "sfx_swipe.wav"])
            if chosen:
                events.append((round(t_start + 0.06, 3), avail_sfx[chosen], 0.38))
        elif layout_kind in ("rules", "steps", "flow"):
            chosen = _pick(["chime.mp3", "sfx_shield_lock.wav"])
            if chosen:
                events.append((round(t_start + 0.25, 3), avail_sfx[chosen], 0.36))
        elif layout_kind in ("closer", "end") or i == n - 1:
            # Short crisp CTA click + short branded chime
            c_btn = "click-soft.mp3" if "click-soft.mp3" in avail_sfx else ("click.mp3" if "click.mp3" in avail_sfx else "sfx_delete_click.wav")
            c_end = "sfx_brand_chime.wav" if "sfx_brand_chime.wav" in avail_sfx else ("notification.mp3" if "notification.mp3" in avail_sfx else "")
            if c_btn and c_btn in avail_sfx:
                events.append((round(t_start + 0.22, 3), avail_sfx[c_btn], 0.40))
            if c_end:
                events.append((round(t_start + 0.38, 3), avail_sfx[c_end], 0.44))
            chosen = f"{c_btn}+{c_end}".strip("+")
        elif first_sol_idx > 1 and i == first_sol_idx - 1 and "riser.mp3" in avail_sfx:
            chosen = "riser.mp3"
            events.append((round(max(t_start, cut_windows[i][1] - 1.05), 3), avail_sfx[chosen], 0.34))
        elif i == first_sol_idx or stype in ("deploy_publish", "website_build"):
            chosen = _pick(["sfx_shield_lock.wav", "chime.mp3", "sparkle.mp3"])
            if chosen:
                events.append((round(t_start + 0.05, 3), avail_sfx[chosen], 0.44))
        elif stype in ("browser_type", "ai_prompt_box"):
            chosen = _pick(["typing.mp3", "key-press.mp3", "click-soft.mp3"])
            if chosen:
                events.append((round(t_start + 0.06, 3), avail_sfx[chosen], 0.38))
        elif stype == "database_table":
            chosen = _pick(["sfx_delete_click.wav", "sfx_swipe.wav", "click-soft.mp3"])
            if chosen:
                events.append((round(t_start + 0.05, 3), avail_sfx[chosen], 0.38))
        elif stype == "stat_counter":
            chosen = _pick(["sfx_count_tick.wav", "ping.mp3", "pop.mp3"])
            if chosen:
                events.append((round(t_start + 0.05, 3), avail_sfx[chosen], 0.42))
        elif danger and stype == "network_packet":
            # Offline/server-down digital shutdown drop (NEVER positive ping!)
            chosen = _pick(["sfx_shutdown.wav", "sfx_warning_sonar.wav"])
            if chosen:
                events.append((round(t_start + 0.05, 3), avail_sfx[chosen], 0.38))
        elif danger:
            # Clean sonar alert ONLY (NEVER positive ping.mp3 or harsh glitches!)
            chosen = _pick(["sfx_warning_sonar.wav", "sfx_shutdown.wav", "whoosh-short.mp3"])
            if chosen:
                events.append((round(t_start + 0.05, 3), avail_sfx[chosen], 0.36))
        elif i % 2 == 1 and dur >= 1.6:
            chosen = _pick(["sfx_swipe.wav", "whoosh-short.mp3", "pop.mp3", "click-soft.mp3"])
            if chosen:
                events.append((round(t_start + 0.04, 3), avail_sfx[chosen], 0.34))

        if chosen and "+" not in chosen:
            used_counts[chosen] = used_counts.get(chosen, 0) + 1
            last_sfx = chosen
        labels[i] = chosen or "none"

    return events, labels


def _build_audio_mix_wav(
    proj_dir: Path,
    dur: float,
    sfx_events: list[tuple[float, Path, float]],
    env: dict[str, str],
) -> Path:
    """Mix narration + speech-ducked BGM + speech-ducked SFX (-8 to -12 dB under voice) -> -14 LUFS 48kHz Stereo."""
    nar = proj_dir / "assets" / "narration.wav"
    bgm = proj_dir / "assets" / "bgm.wav"
    mix_raw = proj_dir / "audio" / "mix_pre.wav"
    mix_out = proj_dir / "audio" / "mix.wav"
    mix_out.parent.mkdir(parents=True, exist_ok=True)

    inputs = ["-i", str(nar), "-i", str(bgm)]
    # Natural dynamic breathing between speech pauses + gentle BGM rise during tension/solution
    fc_parts = [
        "[0:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asplit=3[vo_main][vo_sc_bgm][vo_sc_sfx]",
        f"[1:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume=0.28,afade=t=in:st=0:d=0.4,afade=t=out:st={max(0.2, dur - 0.8):.3f}:d=0.8,atrim=0:{dur:.3f},apad=whole_dur={dur:.3f}[bgm_pad]",
        "[bgm_pad][vo_sc_bgm]sidechaincompress=threshold=0.025:ratio=4.8:attack=15:release=220[bgm_duck]",
    ]

    if sfx_events:
        sfx_labels = []
        for idx, (t_sec, sfx_path, vol) in enumerate(sfx_events, start=2):
            inputs.extend(["-i", str(sfx_path)])
            delay_ms = max(0, int(round(t_sec * 1000)))
            lbl = f"[s_{idx}]"
            fc_parts.append(
                f"[{idx}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"lowpass=f=6000,volume={vol:.2f},adelay={delay_ms}|{delay_ms}{lbl}"
            )
            sfx_labels.append(lbl)
        fc_parts.append(
            f"{''.join(sfx_labels)}amix=inputs={len(sfx_labels)}:duration=longest:normalize=0,atrim=0:{dur:.3f},apad=whole_dur={dur:.3f}[sfx_bus]"
        )
        fc_parts.append(
            "[sfx_bus][vo_sc_sfx]sidechaincompress=threshold=0.02:ratio=6.0:attack=6:release=140[sfx_duck]"
        )
        fc_parts.append(
            "[vo_main][bgm_duck][sfx_duck]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.90:attack=5:release=50[out]"
        )
    else:
        fc_parts.append("[vo_sc_sfx]anullsink")
        fc_parts.append(
            "[vo_main][bgm_duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.90:attack=5:release=50[out]"
        )

    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y",
            *inputs,
            "-filter_complex", ";".join(fc_parts),
            "-map", "[out]",
            "-ar", "48000", "-ac", "2", "-t", f"{dur:.3f}",
            str(mix_raw),
        ],
        env=env,
        check=True,
    )

    # Two-pass loudnorm to exact -14.0 LUFS, TP <= -1.5 dBTP, LRA ~6.0 LU (48kHz Stereo)
    p1 = subprocess.run(
        [
            "ffmpeg", "-v", "info", "-i", str(mix_raw),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=6.0:print_format=json",
            "-f", "null", "-",
        ],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr or "", re.S)
    if m:
        stats = json.loads(m.group(0))
        ln_filter = (
            f"loudnorm=I=-14:TP=-1.5:LRA=6.0:measured_I={stats['input_i']}:"
            f"measured_TP={stats['input_tp']}:measured_LRA={stats['input_lra']}:"
            f"measured_thresh={stats['input_thresh']}:offset={stats['target_offset']}:linear=true"
        )
    else:
        ln_filter = "loudnorm=I=-14:TP=-1.5:LRA=6.0"

    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-y", "-i", str(mix_raw),
            "-af", ln_filter,
            "-ar", "48000", "-ac", "2", "-t", f"{dur:.3f}",
            str(mix_out),
        ],
        env=env,
        check=True,
    )
    mix_raw.unlink(missing_ok=True)
    return mix_out


def _format_srt_ts(sec: float) -> str:
    ms = max(0, int(round(sec * 1000)))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, rem_ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{rem_ms:03d}"


def _format_highlighted_caption(spoken_line: str, caps: str, accent_cyan: str, accent_gold: str) -> str:
    """Highlight key terms & numbers in cyan/gold inside crisp 2-line captions (Cloud-Computing-Hindi style)."""
    kw_set: set[str] = set()
    for tok in re.findall(r"\*([A-Za-z0-9_-]+)", caps or ""):
        if len(tok) >= 2:
            kw_set.add(tok.lower())

    words = spoken_line.strip().split()
    out: list[str] = []
    for i, w in enumerate(words):
        clean_w = re.sub(r"[^a-zA-Z0-9]", "", w).lower()
        is_num = bool(re.search(r"\d", w))
        is_kw = clean_w in kw_set or is_num or (i == len(words) - 1 and "?" in w)
        if is_kw:
            col = accent_gold if is_num else accent_cyan
            out.append(f'<span style="color:{col}">{_esc(w)}</span>')
        else:
            out.append(_esc(w))
    return " ".join(out)


def _pick_emotion_and_pose(idx: int, stype: str, danger: bool, spoken_line: str, is_last: bool) -> tuple[str, str, bool]:
    """Select context-aware emotion expression, connected arm pose, and close-up/medium framing per scene."""
    if is_last or stype == "cta_subscribe":
        return "smile", "wave", True
    if idx == 0:
        return "shocked", "phone", True
    if danger and stype == "network_packet":
        return "worried", "facepalm", False
    if danger and stype in ("devtools_inspect", "terminal_live"):
        return "confused", "hands_up", False
    if danger:
        return "serious", "stop_palm", False
    if "?" in spoken_line:
        return "confused", "think", False
    if stype in ("deploy_publish", "website_build"):
        return "smile", "shield_pose", False
    if stype == "split_vs":
        return "smile", "thumbs_up", False
    if stype == "stat_counter":
        return "eyebrow", "thumbs_up", False
    if stype == "database_table":
        return "eyebrow", "point", False
    if stype == "chat_edit":
        return "explain", "explain", True
    return "explain", ("point" if idx % 2 == 1 else "explain"), False


def _build_scene_body_and_anim(
    idx: int,
    sc: dict[str, Any],
    spoken_line: str,
    dur: float,
    theme: dict[str, str],
    jaw_keys: list[tuple[float, float]] | None = None,
    t_start: float = 0.0,
    total_dur: float = 60.0,
    caps: str = "",
    show_subtitles: bool = True,
    phrases: list[dict[str, Any]] | None = None,
    is_last: bool = False,
    photo_assets: dict[str, dict[str, Any]] | None = None,
) -> tuple[str, str]:
    """Generate 9 varied scene-specific 9:16 compositions, connected 1.45x presenter, camera drift & phrase captions."""
    stype = str(sc.get("scene_type") or "terminal_live")
    title = _esc(sc.get("card_title") or "SYSTEM")
    badge = _esc(sc.get("badge") or "TECH")
    big_word = _esc(sc.get("big_word") or "")
    left_lbl = _esc(sc.get("left_label") or "BEFORE")
    right_lbl = _esc(sc.get("right_label") or "AFTER")
    danger = bool(sc.get("danger", False))
    lines = [str(x) for x in (sc.get("card_lines") or [spoken_line])[:3]]
    while len(lines) < 2:
        lines.append(spoken_line[:28])

    accent_col = theme["danger"] if danger else theme["accent"]
    hero_col = theme["danger"] if danger else theme.get("hero_accent", theme["accent"])
    hero_col2 = theme.get("hero_accent2", theme["accent2"])
    handle = _esc(sc.get("handle") or "Coder Pavan")

    photo_ref = str(sc.get("photo_ref") or "")
    p_info = (photo_assets or {}).get(photo_ref) if (photo_ref and not is_last) else None
    is_portrait_photo = bool(p_info and p_info.get("role") == "host_portrait")

    emotion, pose, closeup = _pick_emotion_and_pose(idx, stype, danger, spoken_line, is_last)
    # Per coder-pavan-studio: never clash a real portrait with a 2D cartoon face on the same cut
    presenter_html = "" if is_portrait_photo else _build_presenter_svg(idx, theme, emotion=emotion, pose=pose, closeup=closeup)

    mm = int(t_start // 60)
    ss = int(t_start % 60)
    clock_str = f"{mm}:{ss:02d}"
    pct_start = max(0.02, min(0.98, t_start / max(1.0, total_dur)))
    pct_end = max(pct_start + 0.02, min(1.0, (t_start + dur) / max(1.0, total_dur)))

    # 0. Real Uploaded Photo / Proof Showcase (Mode A: foreground separation + smooth motion, zero fake lip-sync)
    if p_info:
        rel_src = _esc(p_info["rel"])
        cut_src = _esc(p_info.get("cutout_rel") or "")
        obj_pos = "center 22%" if p_info.get("focal_point") == "top" else "center center"
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{hero_col}">{big_word or title}</div>
          </div>
        """
        if cut_src and is_portrait_photo:
            img_layers = (
                f'<img id="photo_img_{idx}" class="photo-bg-blur" src="{rel_src}" style="object-position:{obj_pos}" alt="" />'
                f'<img id="photo_fg_{idx}" class="photo-fg-cutout" src="{cut_src}" style="object-position:{obj_pos}" alt="" />'
            )
        else:
            img_layers = (
                f'<img id="photo_img_{idx}" class="photo-main-img" src="{rel_src}" style="object-position:{obj_pos}" alt="" />'
            )
        frame_cls = "photo-hero-frame tall" if is_portrait_photo else "photo-hero-frame"
        card_html = f"""
        <div id="win_{idx}" class="{frame_cls}" style="border-color:{accent_col}">
          <div class="photo-viewport">{img_layers}</div>
          <div id="row_{idx}_0" class="photo-caption-bar" style="border-color:{theme['border']}">{_esc(lines[0][:34])}</div>
        </div>
        """
    # 1. Full-Screen Kinetic Typography Hook with Animated Server Failure Icon (never hijack CTA outro)
    elif (idx == 0 and not is_last) or stype == "hook_headline":
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="kinetic-stage">
          <div id="pkt_{idx}" class="hook-server-icon" data-layout-ignore>
            <svg width="150" height="128" viewBox="0 0 150 128" fill="none">
              <rect x="25" y="16" width="100" height="36" rx="10" fill="{theme['surface']}" stroke="{hero_col}" stroke-width="5"/>
              <rect x="25" y="64" width="100" height="36" rx="10" fill="{theme['surface']}" stroke="{hero_col}" stroke-width="5"/>
              <circle cx="46" cy="34" r="6" fill="{hero_col}"/><circle cx="46" cy="82" r="6" fill="{hero_col}"/>
              <path d="M98 22 L84 44 L96 44 L80 96 L108 62 L94 62 Z" fill="{theme['accent']}" stroke="#18181b" stroke-width="3" stroke-linejoin="round"/>
            </svg>
          </div>
          <div id="hero_word_{idx}" class="kinetic-huge" style="color:{hero_col}">{big_word or 'WAIT!'}</div>
          <div id="row_{idx}_0" class="kinetic-sub">{_esc(lines[0][:34])}</div>
          <div class="kinetic-chips">
            <span id="row_{idx}_1" class="k-chip" style="border-color:{theme['border']}">{_esc(lines[1][:26])}</span>
            <span id="row_{idx}_2" class="k-chip" style="border-color:{hero_col};color:{hero_col}">!</span>
          </div>
        </div>
        """
    # 2. Animated Smartphone Illustration (NO desktop rectangular card)
    elif stype in ("browser_type", "ai_prompt_box"):
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{hero_col}">{big_word or title}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="phone-mockup" style="border-color:{theme['accent2']}">
          <div class="phone-notch" data-layout-ignore></div>
          <div class="phone-url" data-layout-ignore>{_esc(title[:24])}</div>
          <div class="phone-screen">
            <div id="row_{idx}_0" class="phone-bubble">{_esc(lines[0][:28])}</div>
            <div id="row_{idx}_1" class="phone-bubble alt">{_esc(lines[1][:28])}</div>
            <div id="genbtn_{idx}" class="phone-cta" style="background:{theme['accent']};color:#18181b">TAP TO RUN ✦</div>
            <div id="cur_{idx}" class="cursor-icon" data-layout-ignore aria-hidden="true"><svg width="42" height="42" viewBox="0 0 24 24" fill="none"><path d="M4 2L20 11L13 13.5L10.5 21L4 2Z" fill="#ffffff" stroke="#000000" stroke-width="2" stroke-linejoin="round"/></svg></div>
          </div>
        </div>
        """
    # 3. Live Animated Monitoring Ring + Visual Gauge
    elif stype == "stat_counter":
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-giant-num" style="color:{hero_col}">{big_word or 'STATUS'}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="numviz-stage live-monitor">
          <div class="gauge-wrap" data-layout-ignore>
            <svg width="150" height="150" viewBox="0 0 150 150" fill="none">
              <circle cx="75" cy="75" r="56" stroke="{theme['border']}" stroke-width="14" opacity="0.22"/>
              <circle id="ring_{idx}" cx="75" cy="75" r="56" stroke="{hero_col2}" stroke-width="14" stroke-linecap="round" stroke-dasharray="352" stroke-dashoffset="352" transform="rotate(-90 75 75)"/>
              <polyline points="42,78 58,78 68,54 80,98 92,68 108,68" stroke="{hero_col}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </div>
          {''.join(
              f'''<div id="row_{idx}_{k}" class="numviz-row">
                <div class="numviz-lbl">{_esc(ln[:34])}</div>
                <div class="meter-track"><div id="meter_{idx}_{k}" class="meter-fill" style="background:{accent_col if k==0 else theme['accent2']};width:{88 - k*18}%"></div></div>
              </div>'''
              for k, ln in enumerate(lines[:2])
          )}
        </div>
        """
    # 4. Cloud-to-Server Flow: Worried Dark Disconnected Cloud on Danger/Offline, Friendly Cyan Cloud on Safe
    elif stype == "network_packet":
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{hero_col}">{big_word or title}</div>
          </div>
        """
        if danger:
            cloud_face = (
                f'<path d="M270 155 C242 155 224 134 226 110 C228 84 252 68 278 72 C292 38 332 20 374 28 C414 14 468 32 486 72 C522 72 548 98 544 132 C540 156 518 170 490 170 L282 170 Z" fill="#475569" stroke="{theme["danger"]}" stroke-width="5"/>'
                f'<path d="M352 98 L374 108" stroke="#f8fafc" stroke-width="5" stroke-linecap="round"/>'
                f'<path d="M426 98 L404 108" stroke="#f8fafc" stroke-width="5" stroke-linecap="round"/>'
                f'<circle cx="364" cy="116" r="6" fill="#f8fafc"/><circle cx="414" cy="116" r="6" fill="#f8fafc"/>'
                f'<path d="M372 142 Q389 124 406 142" stroke="#fca5a5" stroke-width="5.5" stroke-linecap="round" fill="none"/>'
                f'<line x1="410" y1="176" x2="410" y2="210" stroke="{theme["danger"]}" stroke-width="6" stroke-dasharray="10 10"/>'
                f'<line x1="410" y1="242" x2="410" y2="275" stroke="{theme["danger"]}" stroke-width="6" stroke-dasharray="10 10"/>'
                f'<g id="pkt_{idx}"><circle cx="410" cy="226" r="22" fill="{theme["danger"]}" stroke="#ffffff" stroke-width="3"/><path d="M401 217 L419 235 M419 217 L401 235" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/></g>'
            )
        else:
            cloud_face = (
                f'<path d="M270 155 C242 155 224 134 226 110 C228 84 252 68 278 72 C292 38 332 20 374 28 C414 14 468 32 486 72 C522 72 548 98 544 132 C540 156 518 170 490 170 L282 170 Z" fill="#dbeafe" stroke="#22d3ee" stroke-width="4.5"/>'
                f'<circle cx="364" cy="112" r="7" fill="#1e1b4b"/><circle cx="414" cy="112" r="7" fill="#1e1b4b"/>'
                f'<path d="M376 128 Q389 140 402 128" stroke="#1e1b4b" stroke-width="5" stroke-linecap="round"/>'
                f'<line x1="410" y1="174" x2="410" y2="275" stroke="#4fd1e8" stroke-width="6" stroke-dasharray="12 12"/>'
                f'<circle id="pkt_{idx}" cx="410" cy="195" r="14" fill="{accent_col}" stroke="#150f35" stroke-width="3"/>'
            )
        card_html = f"""
        <div id="win_{idx}" class="diag-stage">
          <svg width="820" height="390" viewBox="0 0 820 390" fill="none">
            {cloud_face}
            <rect x="190" y="275" width="440" height="96" rx="22" fill="{theme['surface']}" stroke="{accent_col}" stroke-width="4"/>
            <text x="410" y="316" text-anchor="middle" fill="{hero_col2}" font-family="PoppinsLocal, NirmalaLocal, sans-serif" font-size="28" font-weight="900">{left_lbl} → {right_lbl}</text>
            <text x="410" y="352" text-anchor="middle" fill="{theme['ink']}" font-family="PoppinsLocal, NirmalaLocal, sans-serif" font-size="26" font-weight="700">{_esc(lines[0][:34])}</text>
          </svg>
        </div>
        """
    # 5. Expanding Error Notification & Warning Beacon
    elif stype == "devtools_inspect":
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{theme['danger']}">{big_word or 'WARNING'}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="warn-stage">
          <div id="genbtn_{idx}" class="warn-beacon" data-layout-ignore>
            <svg width="150" height="140" viewBox="0 0 150 140" fill="none">
              <path d="M75 10 L140 126 L10 126 Z" fill="rgba(255,51,102,0.18)" stroke="{theme['danger']}" stroke-width="7" stroke-linejoin="round"/>
              <rect x="69" y="48" width="12" height="42" rx="6" fill="{theme['danger']}"/>
              <circle cx="75" cy="108" r="8" fill="{theme['danger']}"/>
            </svg>
          </div>
          <div class="warn-pills">
            {''.join(f'<div id="row_{idx}_{k}" class="warn-pill" style="border-color:{theme["danger"]}">{_esc(ln[:34])}</div>' for k, ln in enumerate(lines))}
          </div>
        </div>
        """
    # 6. True Side-by-Side Split-Screen Comparison
    elif stype == "split_vs":
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{hero_col}">{big_word or 'VS'}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="split-cols">
          <div id="row_{idx}_0" class="split-col bad" style="border-color:{theme['danger']}">
            <div class="split-tag" data-layout-ignore style="background:{theme['danger']}">✕ {left_lbl}</div>
            <div class="split-txt">{_esc(lines[0])}</div>
          </div>
          <div id="row_{idx}_1" class="split-col good" style="border-color:{theme['accent2']}">
            <div class="split-tag" data-layout-ignore style="background:{theme['accent2']};color:#090d16">✓ {right_lbl}</div>
            <div class="split-txt">{_esc(lines[1])}</div>
          </div>
        </div>
        """
    # 7. Shield Formation Animation (Two Shield Halves Forming + Checkmark)
    elif stype in ("deploy_publish", "website_build"):
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{hero_col2}">{big_word or 'PROTECTED'}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="shield-stage">
          <div id="genbtn_{idx}" class="shield-emblem">
            <svg width="176" height="194" viewBox="0 0 176 194" fill="none">
              <path id="sh_l_{idx}" d="M88 12 L20 38 V92 C20 138 54 168 88 180 Z" fill="rgba(34,211,238,0.20)" stroke="{hero_col2}" stroke-width="6" stroke-linejoin="round"/>
              <path id="sh_r_{idx}" d="M88 12 L156 38 V92 C156 138 122 168 88 180 Z" fill="rgba(34,211,238,0.20)" stroke="{hero_col2}" stroke-width="6" stroke-linejoin="round"/>
              <path id="sh_chk_{idx}" d="M60 96 L80 118 L120 74" stroke="{hero_col}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </div>
          <div id="row_{idx}_0" class="shield-pill" style="border-color:{theme['accent2']}">{_esc(lines[0][:34])}</div>
          <div id="row_{idx}_1" class="shield-pill sub" style="border-color:{theme['border']}">{_esc(lines[1][:34])}</div>
        </div>
        """
    # 8. Character Close-Up + Floating Concept Bubbles
    elif stype == "chat_edit":
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{hero_col}">{big_word or title}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="thought-stage">
          <div id="row_{idx}_0" class="thought-bubble" style="border-color:{theme['accent2']}">{_esc(lines[0][:32])}</div>
          <div id="row_{idx}_1" class="thought-bubble alt" style="background:{theme['accent']};color:#18181b">{_esc(lines[1][:32])}</div>
        </div>
        """
    # 9. Branded Outro Card
    elif is_last or stype == "cta_subscribe":
        cta_btn = _esc(sc.get("cta_label") or "SUBSCRIBE NOW 🔔")
        cta_eye = _esc(sc.get("cta_eyebrow") or "VERIFIED TECH SHORTS")
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{hero_col}">{handle.upper()}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="ui-window cta-card" style="border-color:{theme['border']}">
          <div class="cta-eyebrow" data-layout-ignore>{cta_eye}</div>
          <div id="genbtn_{idx}" class="cta-sub-btn" style="background:{theme['danger']};color:#fff">{cta_btn}</div>
          <div id="row_{idx}_0" class="small-note">{_esc(lines[0])}</div>
          <div id="cur_{idx}" class="cursor-icon" data-layout-ignore aria-hidden="true"><svg width="42" height="42" viewBox="0 0 24 24" fill="none"><path d="M4 2L20 11L13 13.5L10.5 21L4 2Z" fill="#ffffff" stroke="#000000" stroke-width="2" stroke-linejoin="round"/></svg></div>
        </div>
        """
    # Database Document Rows (target row visually slides/fades away on delete beats)
    elif stype == "database_table":
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{hero_col}">{big_word or title}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="diag-stage">
          <div class="server-grid">
            {''.join(
                f'''<div id="row_{idx}_{k}" class="server-rack{' del-target' if k == 1 else ''}" style="border-color:{accent_col if k == 1 else theme['accent2']}">
                  <div class="rack-slots"><span></span><span></span><span></span><span></span></div>
                  <div class="rack-txt">{_esc(ln[:28])}</div>
                  <div class="rack-leds"><i style="background:{theme['danger'] if k == 1 else theme['accent']}"></i><i style="background:{theme['accent2']}"></i></div>
                </div>'''
                for k, ln in enumerate(lines)
            )}
          </div>
        </div>
        """
    else:
        # Mobile-readable step-by-step animated code window with scan highlight
        hero_top_html = f"""
          <div class="hero-header">
            <div id="badge_{idx}" class="hero-eyebrow">{badge}</div>
            <div id="hero_word_{idx}" class="hero-big" style="color:{hero_col}">{big_word or title}</div>
          </div>
        """
        card_html = f"""
        <div id="win_{idx}" class="ui-window" style="border-color:{accent_col}">
          <div class="win-bar"><span class="dot r"></span><span class="dot y"></span><span class="dot g"></span><span class="win-title">{title}</span></div>
          <div class="win-body">
            {''.join(f'<div id="row_{idx}_{k}" class="code-line"><span class="ln">0{k+1}</span><span>{_esc(ln)}</span></div>' for k, ln in enumerate(lines))}
          </div>
        </div>
        """

    # Build synced 3-6 word phrase caption blocks (ZERO flicker or blank frames during speech!)
    cap_blocks: list[str] = []
    cap_tweens: list[str] = []
    if show_subtitles and spoken_line.strip():
        ph_list = phrases or [{"text": spoken_line, "start": t_start, "end": t_start + dur}]
        for p_idx, ph in enumerate(ph_list):
            p_txt = str(ph.get("text") or "").strip()
            if not p_txt:
                continue
            cap_inner = _format_highlighted_caption(p_txt, caps, theme["accent2"], theme["accent"])
            cap_blocks.append(f'<div id="cap_{idx}_{p_idx}" class="caption-pill" data-layout-ignore>{cap_inner}</div>')
            rel_s = max(0.0, float(ph.get("start", t_start)) - t_start)
            if p_idx == 0:
                cap_tweens.append(
                    f'tl.fromTo("#cap_{idx}_{p_idx}", {{ opacity: 1, y: 0 }}, {{ opacity: 1, y: 0, duration: 0.05 }}, 0);'
                )
            else:
                cap_tweens.append(
                    f'tl.fromTo("#cap_{idx}_{p_idx}", {{ opacity: 0, y: 6 }}, {{ opacity: 1, y: 0, duration: 0.08, ease: "power2.out" }}, {rel_s:.3f});'
                )
            if p_idx < len(ph_list) - 1:
                next_rel_s = max(rel_s + 0.08, float(ph_list[p_idx + 1].get("start", t_start + dur)) - t_start)
                cap_tweens.append(
                    f'tl.to("#cap_{idx}_{p_idx}", {{ opacity: 0, duration: 0.03, ease: "none" }}, {max(rel_s + 0.05, next_rel_s - 0.02):.3f});'
                )

    markup = f"""
      <div id="bg_grid_{idx}" class="bg-orbit" data-layout-ignore></div>
      <div id="cam_{idx}" class="cam-wrap">
        <div id="safe_{idx}" class="stage-full">
          {hero_top_html}
          <div class="center-slot">{card_html}</div>
          <div class="char-slot">{presenter_html}</div>
        </div>
      </div>
      {''.join(cap_blocks)}
    """

    op0 = 1 if idx == 0 else 0.40
    t_end = max(0.4, dur - 0.12)
    jaw_list = jaw_keys or [(0.0, 0.25), (0.3, 0.8), (max(0.4, dur - 0.15), 0.18)]
    jaw_steps = []
    for k, (t_rel, jaw_val) in enumerate(jaw_list):
        t_cur = min(max(0.0, dur - 0.06), t_rel)
        t_next = min(dur, jaw_list[k + 1][0]) if k + 1 < len(jaw_list) else dur
        step_dur = max(0.04, min(0.10, round(t_next - t_cur - 0.005, 3)))
        jaw_steps.append(
            f'tl.to("#char_mouth_{idx}", {{ scaleY: {jaw_val:.2f}, svgOrigin: "160 156", duration: {step_dur:.3f}, ease: "sine.inOut" }}, {t_cur:.3f});'
        )
    blink_at = round(max(0.4, dur * 0.48), 3)
    row_x_anim = "{0: -28, 1: 28}.get(k, -14)" if False else ""
    _ = row_x_anim
    is_split = stype == "split_vs"
    is_del_doc = stype == "database_table" and ("delete" in (title + spoken_line).lower() or danger)

    anim_js = f"""
      const tl = gsap.timeline({{ paused: true }});
      tl.fromTo("#bg_grid_{idx}", {{ scale: 1 }}, {{ scale: 1.045, duration: {dur:.3f}, ease: "none" }}, 0);
      // Controlled cinematic camera push-in (no screen shaking)
      tl.fromTo("#cam_{idx}", {{ scale: 1, y: 0 }}, {{ scale: 1.032, y: -8, duration: {dur:.3f}, ease: "sine.inOut" }}, 0);
      // Presenter rig: connected joints via explicit GSAP svgOrigin pivots (NEVER detached arms!)
      tl.fromTo("#char_body_{idx}", {{ scaleY: 1 }}, {{ scaleY: 1.022, svgOrigin: "160 304", duration: 1.3, yoyo: true, repeat: {max(1, int(dur // 1.3))}, ease: "sine.inOut" }}, 0);
      tl.fromTo("#char_head_{idx}", {{ y: 0, rotation: -1.5 }}, {{ y: 4, rotation: 1.5, svgOrigin: "160 185", duration: 0.95, yoyo: true, repeat: {max(1, int(dur // 1.0))}, ease: "sine.inOut" }}, 0);
      tl.fromTo("#char_pupils_{idx}", {{ x: 0, y: 0 }}, {{ x: 2, y: -2, duration: 0.25, ease: "power2.out" }}, 0.12);
      tl.fromTo("#char_arm_{idx}", {{ rotation: -6 }}, {{ rotation: 5, svgOrigin: "216 248", duration: 0.36, ease: "back.out(1.6)" }}, 0.18);
      if (document.querySelector("#char_larm_{idx}")) {{
        tl.fromTo("#char_larm_{idx}", {{ rotation: 4 }}, {{ rotation: -4, svgOrigin: "104 248", duration: 0.42, ease: "sine.inOut" }}, 0.20);
      }}
      if (document.querySelector("#char_fgarm_{idx}")) {{
        tl.fromTo("#char_fgarm_{idx}", {{ rotation: -3 }}, {{ rotation: 3, svgOrigin: "244 176", duration: 0.45, ease: "sine.inOut" }}, 0.22);
      }}
      tl.fromTo("#char_lids_{idx} rect", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.07, yoyo: true, repeat: 1, ease: "none" }}, {blink_at:.3f});
      {''.join(jaw_steps)}
      if (document.querySelector("#badge_{idx}")) {{
        tl.fromTo("#badge_{idx}", {{ opacity: {op0}, y: {0 if idx == 0 else -12} }}, {{ opacity: 1, y: 0, duration: 0.24, ease: "power4.out" }}, 0);
      }}
      if (document.querySelector("#hero_word_{idx}")) {{
        tl.fromTo("#hero_word_{idx}", {{ opacity: {op0}, scale: {0.94 if idx == 0 else 0.88} }}, {{ opacity: 1, scale: 1, duration: 0.26, ease: "back.out(1.3)" }}, 0);
      }}
      if (document.querySelector("#win_{idx}")) {{
        tl.fromTo("#win_{idx}", {{ opacity: {op0}, y: {6 if idx == 0 else 16}, scale: {0.98 if idx == 0 else 0.94} }}, {{ opacity: 1, y: 0, scale: 1, duration: 0.28, ease: "power4.out" }}, 0);
      }}
      [0, 1, 2, 3].forEach((k) => {{
        const el = document.querySelector("#row_{idx}_" + k);
        if (el) {{
          const startX = {('k === 0 ? -32 : 32' if is_split else (0 if idx == 0 else -14))};
          tl.fromTo(el, {{ opacity: {op0 if idx == 0 else 0.18}, x: startX }}, {{ opacity: 1, x: 0, duration: 0.24, ease: "power4.out" }}, {0.03 if idx == 0 else 0.14} + k * 0.14);
        }}
        const mt = document.querySelector("#meter_{idx}_" + k);
        if (mt) {{
          tl.fromTo(mt, {{ scaleX: 0.08 }}, {{ scaleX: 1, duration: {max(0.6, dur * 0.65):.3f}, ease: "power2.out" }}, 0.16 + k * 0.12);
        }}
      }});
      {'tl.to("#row_' + str(idx) + '_1", { opacity: 0.34, x: 26, duration: 0.45, ease: "power2.in" }, 0.65);' if is_del_doc else ''}
      if (document.querySelector("#ring_{idx}")) {{
        tl.to("#ring_{idx}", {{ strokeDashoffset: 56, duration: {max(0.8, dur * 0.72):.3f}, ease: "power2.out" }}, 0.18);
      }}
      if (document.querySelector("#sh_l_{idx}") && document.querySelector("#sh_r_{idx}")) {{
        tl.fromTo("#sh_l_{idx}", {{ x: -26, opacity: 0.2 }}, {{ x: 0, opacity: 1, duration: 0.42, ease: "power3.out" }}, 0.14);
        tl.fromTo("#sh_r_{idx}", {{ x: 26, opacity: 0.2 }}, {{ x: 0, opacity: 1, duration: 0.42, ease: "power3.out" }}, 0.14);
        tl.fromTo("#sh_chk_{idx}", {{ scale: 0.3, opacity: 0 }}, {{ scale: 1, opacity: 1, svgOrigin: "88 96", duration: 0.32, ease: "back.out(1.8)" }}, 0.48);
      }}
      if (document.querySelector("#pkt_{idx}")) {{
        tl.fromTo("#pkt_{idx}", {{ y: 0, scale: 0.94 }}, {{ y: {12 if (idx == 0 or danger) else 74}, scale: 1.05, duration: {max(0.7, dur * 0.70):.3f}, ease: "power2.inOut" }}, 0.18);
      }}
      if (document.querySelector("#cur_{idx}")) {{
        tl.fromTo("#cur_{idx}", {{ opacity: 0, x: 24, y: 22, scale: 1 }}, {{ opacity: 1, x: 0, y: 4, scale: 0.9, duration: 0.50, ease: "power3.out" }}, 0.35);
      }}
      if (document.querySelector("#genbtn_{idx}")) {{
        tl.fromTo("#genbtn_{idx}", {{ scale: 1 }}, {{ scale: 1.06, duration: 0.24, ease: "power2.out" }}, 0.42);
      }}
      if (document.querySelector("#photo_img_{idx}")) {{
        tl.fromTo("#photo_img_{idx}", {{ scale: {1.06 if idx % 2 == 1 else 1.0}, y: 0 }}, {{ scale: {1.0 if idx % 2 == 1 else 1.07}, y: -8, duration: {dur:.3f}, ease: "sine.inOut" }}, 0);
      }}
      if (document.querySelector("#photo_fg_{idx}")) {{
        tl.fromTo("#photo_fg_{idx}", {{ scale: 1.0, y: 12 }}, {{ scale: 1.055, y: -4, duration: {dur:.3f}, ease: "sine.out" }}, 0);
      }}
      {''.join(cap_tweens)}
      tl.fromTo("#safe_{idx}", {{ opacity: 1 }}, {{ opacity: 1, duration: 0.1 }}, {t_end:.3f});
      window.__timelines["scene_{idx:02d}"] = tl;
    """
    return markup, anim_js


def _write_scene_html(
    dest: Path,
    idx: int,
    sc: dict[str, Any],
    spoken_line: str,
    dur: float,
    theme: dict[str, str],
    jaw_keys: list[tuple[float, float]] | None = None,
    font_css: str = "",
    t_start: float = 0.0,
    total_dur: float = 60.0,
    caps: str = "",
    show_subtitles: bool = True,
    phrases: list[dict[str, Any]] | None = None,
    is_last: bool = False,
    photo_assets: dict[str, dict[str, Any]] | None = None,
) -> None:
    if sc.get("cp_layout"):
        return shorts_director.render(dest,idx,sc,spoken_line,dur,theme,font_css,t_start,phrases,show_subtitles,photo_assets,total_dur=total_dur)
    markup, anim_js = _build_scene_body_and_anim(
        idx, sc, spoken_line, dur, theme,
        jaw_keys=jaw_keys, t_start=t_start, total_dur=total_dur,
        caps=caps, show_subtitles=show_subtitles, phrases=phrases, is_last=is_last,
        photo_assets=photo_assets,
    )
    comp_id = f"scene_{idx:02d}"
    html_text = f"""<template>
  <style>
    {font_css}
    #root {{
      position: absolute;
      inset: 0;
      overflow: hidden;
      background: radial-gradient(circle at 50% 42%, {theme['surface2']} 0%, {theme['ground']} 72%);
      color: {theme['ink']};
      font-family: {theme['font']};
    }}
    .bg-orbit {{
      position: absolute;
      inset: -120px;
      background-image: radial-gradient(circle at 50% 42%, transparent 240px, {theme['grid']} 242px, transparent 245px),
                        radial-gradient(circle at 50% 42%, transparent 420px, {theme['grid']} 422px, transparent 425px),
                        radial-gradient(circle at 50% 42%, transparent 610px, {theme['grid']} 612px, transparent 615px);
      pointer-events: none;
    }}
    .top-bar {{
      position: absolute;
      top: 72px;
      left: 72px;
      right: 72px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      z-index: 5;
    }}
    .brand-chip {{
      display: flex;
      align-items: center;
      gap: 14px;
      font-size: 30px;
      font-weight: 900;
      letter-spacing: 0.04em;
    }}
    .brand-c {{
      width: 44px;
      height: 44px;
      border-radius: 12px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-weight: 900;
      font-size: 28px;
    }}
    .clock-chip {{
      font-family: 'JetBrainsMonoLocal', monospace;
      font-size: 30px;
      font-weight: 900;
    }}
    .cam-wrap {{
      position: absolute;
      inset: 0;
      transform-origin: center 45%;
    }}
    /* Full-frame Cloud-Computing-Hindi 9:16 stage ending cleanly above 295px bottom safe caption zone */
    .stage-full {{
      position: absolute;
      left: 72px;
      top: 148px;
      width: 936px;
      height: 1265px;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: space-between;
    }}
    .hero-header {{
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 10px;
      text-align: center;
    }}
    .hero-eyebrow {{
      font-size: 34px;
      font-weight: 800;
      letter-spacing: 0.05em;
      text-transform: uppercase;
      color: {theme['ink']};
    }}
    .hero-big {{
      font-family: 'PoppinsLocal', 'NirmalaLocal', sans-serif;
      font-size: 88px;
      font-weight: 900;
      line-height: 1.03;
      letter-spacing: -0.02em;
      text-shadow: 0 6px 24px rgba(0, 0, 0, 0.45);
    }}
    .kinetic-stage {{
      width: 860px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 24px;
      text-align: center;
    }}
    .kinetic-huge {{
      font-family: 'PoppinsLocal', 'NirmalaLocal', sans-serif;
      font-size: 132px;
      font-weight: 900;
      line-height: 0.96;
      letter-spacing: -0.03em;
      text-shadow: 0 10px 32px rgba(0, 0, 0, 0.5);
    }}
    .kinetic-sub {{
      font-size: 40px;
      font-weight: 800;
      color: {theme['ink']};
    }}
    .kinetic-chips {{
      display: flex;
      gap: 18px;
      flex-wrap: wrap;
      justify-content: center;
    }}
    .k-chip {{
      padding: 14px 28px;
      border-radius: 999px;
      border: 4px solid {theme['accent2']};
      background: {theme['surface']};
      color: {theme['ink']};
      font-size: 30px;
      font-weight: 900;
    }}
    .phone-mockup {{
      position: relative;
      width: 470px;
      padding: 24px 22px 28px;
      border-radius: 44px;
      background: {theme['surface']};
      border: 6px solid {theme['accent2']};
      box-shadow: 0 24px 55px rgba(0, 0, 0, 0.55);
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 16px;
    }}
    .phone-notch {{
      width: 140px;
      height: 16px;
      border-radius: 999px;
      background: {theme['ground']};
    }}
    .phone-url {{
      width: 100%;
      padding: 10px 16px;
      border-radius: 999px;
      background: {theme['ground']};
      color: {theme['accent2']};
      font-size: 24px;
      font-weight: 800;
      text-align: center;
    }}
    .phone-screen {{
      position: relative;
      width: 100%;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }}
    .phone-bubble {{
      padding: 18px 20px;
      border-radius: 20px;
      background: {theme['surface2']};
      border: 3px solid {theme['border']};
      font-size: 28px;
      font-weight: 800;
    }}
    .phone-bubble.alt {{
      background: {theme['ground']};
    }}
    .phone-cta {{
      align-self: center;
      margin-top: 6px;
      padding: 14px 32px;
      border-radius: 999px;
      font-size: 28px;
      font-weight: 900;
    }}
    .hero-giant-num {{
      font-family: 'PoppinsLocal', 'NirmalaLocal', sans-serif;
      font-size: 136px;
      font-weight: 900;
      line-height: 0.96;
      text-shadow: 0 8px 30px rgba(0, 0, 0, 0.45);
    }}
    .numviz-stage {{
      width: 820px;
      display: flex;
      flex-direction: column;
      gap: 20px;
    }}
    .numviz-row {{
      display: flex;
      flex-direction: column;
      gap: 10px;
    }}
    .numviz-lbl {{
      font-size: 32px;
      font-weight: 800;
      color: {theme['ink']};
    }}
    .warn-stage, .shield-stage, .thought-stage {{
      width: 820px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 20px;
    }}
    .warn-pills {{
      width: 100%;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }}
    .warn-pill, .shield-pill {{
      width: 100%;
      padding: 20px 28px;
      border-radius: 24px;
      background: {theme['surface']};
      color: {theme['ink']};
      border: 4px solid {theme['accent2']};
      font-size: 30px;
      font-weight: 800;
      text-align: center;
    }}
    .split-cols {{
      width: 860px;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 22px;
    }}
    .split-col {{
      background: {theme['surface']};
      border: 5px solid {theme['border']};
      border-radius: 28px;
      padding: 28px 24px;
      display: flex;
      flex-direction: column;
      align-items: center;
      text-align: center;
      gap: 18px;
    }}
    .thought-bubble {{
      padding: 22px 34px;
      border-radius: 32px;
      background: {theme['surface']};
      border: 4px solid {theme['accent2']};
      font-size: 34px;
      font-weight: 900;
      text-align: center;
      max-width: 92%;
    }}
    .center-slot {{
      width: 100%;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .diag-stage {{
      width: 820px;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .server-grid {{
      width: 820px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }}
    .server-rack {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 20px 26px;
      border-radius: 22px;
      background: {theme['surface']};
      border: 4px solid {theme['accent2']};
      box-shadow: {theme['card_shadow']};
    }}
    .rack-slots {{
      display: flex;
      gap: 8px;
    }}
    .rack-slots span {{
      width: 8px;
      height: 30px;
      border-radius: 4px;
      background: {theme['ground']};
    }}
    .rack-txt {{
      font-size: 30px;
      font-weight: 900;
      color: {theme['ink']};
    }}
    .rack-leds {{
      display: flex;
      gap: 10px;
    }}
    .rack-leds i {{
      width: 14px;
      height: 14px;
      border-radius: 999px;
      display: inline-block;
    }}
    .char-slot {{
      width: 100%;
      display: flex;
      align-items: flex-end;
      justify-content: center;
      margin-bottom: -4px;
    }}
    .presenter-rig {{
      width: 410px;
      height: 390px;
      display: flex;
      align-items: flex-end;
      justify-content: center;
      transform-origin: center bottom;
    }}
    .presenter-rig.closeup {{
      transform: scale(1.12);
    }}
    .caption-pill {{
      position: absolute;
      left: 64px;
      width: 952px;
      bottom: 292px;
      padding: 22px 34px;
      border-radius: 32px;
      background: rgba(9, 7, 26, 0.92);
      border: 2px solid rgba(79, 209, 232, 0.28);
      text-align: center;
      font-family: 'PoppinsLocal', 'NirmalaLocal', sans-serif;
      font-size: 56px;
      font-weight: 900;
      line-height: 1.22;
      color: #ffffff;
      box-shadow: 0 18px 40px rgba(0, 0, 0, 0.45);
    }}
    .global-track {{
      position: absolute;
      left: 84px;
      width: 912px;
      bottom: 225px;
      height: 10px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.16);
      overflow: hidden;
    }}
    .global-fill {{
      width: 100%;
      height: 100%;
      border-radius: 999px;
      transform-origin: left center;
    }}
    .meter-track {{
      width: 100%;
      height: 20px;
      border-radius: 999px;
      background: {theme['ground']};
      overflow: hidden;
      border: 2px solid {theme['border']};
    }}
    .meter-fill {{
      width: 100%;
      height: 100%;
      transform-origin: left center;
    }}
    .ui-window {{
      position: relative;
      width: 730px;
      background: {theme['surface']};
      border: 5px solid {theme['border']};
      border-radius: 28px;
      box-shadow: {theme['card_shadow']};
      overflow: hidden;
    }}
    .win-bar {{
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 16px 20px;
      background: {theme['surface2']};
      border-bottom: 4px solid {theme['border']};
    }}
    .dot {{
      width: 14px;
      height: 14px;
      border-radius: 999px;
      display: inline-block;
    }}
    .dot.r {{ background: #ef4444; }}
    .dot.y {{ background: #facc15; }}
    .dot.g {{ background: #22c55e; }}
    .win-title {{
      font-size: 28px;
      font-weight: 800;
      margin-left: 8px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .url-bar {{
      flex: 1;
      background: {theme['ground']};
      color: {theme['accent2']};
      padding: 8px 16px;
      border-radius: 999px;
      font-size: 22px;
      font-weight: 700;
      margin-left: 10px;
    }}
    .win-body {{
      padding: 24px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }}
    .code-line {{
      display: flex;
      align-items: center;
      gap: 14px;
      background: {theme['ground']};
      color: {theme['ink']};
      padding: 18px 20px;
      border-radius: 16px;
      font-family: 'JetBrainsMonoLocal', monospace;
      font-size: 33px;
      font-weight: 800;
      line-height: 1.24;
      word-break: break-word;
    }}
    .gauge-wrap, .hook-server-icon {{
      display: flex;
      align-items: center;
      justify-content: center;
      margin-bottom: 4px;
    }}
    .photo-hero-frame {{
      width: 820px;
      background: {theme['surface']};
      border: 5px solid {theme['accent2']};
      border-radius: 32px;
      padding: 16px;
      box-shadow: {theme['card_shadow']};
      display: flex;
      flex-direction: column;
      gap: 14px;
    }}
    .photo-hero-frame.tall .photo-viewport {{
      height: 820px;
    }}
    .photo-viewport {{
      position: relative;
      width: 100%;
      height: 560px;
      border-radius: 22px;
      overflow: hidden;
      background: {theme['ground']};
    }}
    .photo-main-img, .photo-bg-blur, .photo-fg-cutout {{
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      object-fit: cover;
      transform-origin: center center;
    }}
    .photo-bg-blur {{
      filter: blur(16px) brightness(0.62);
      transform: scale(1.12);
    }}
    .photo-fg-cutout {{
      object-fit: contain;
    }}
    .photo-caption-bar {{
      padding: 14px 20px;
      border-radius: 18px;
      background: {theme['surface2']};
      border: 3px solid {theme['border']};
      font-size: 30px;
      font-weight: 800;
      text-align: center;
      color: {theme['ink']};
    }}
    .ln {{
      color: {theme['accent']};
      font-weight: 900;
    }}
    .btn-preview, .prompt-line {{
      background: {theme['surface2']};
      color: {theme['ink']};
      padding: 18px 20px;
      border-radius: 16px;
      border: 3px solid {theme['border']};
      font-size: 28px;
      font-weight: 800;
    }}
    .hero-mini {{
      font-size: 38px;
      font-weight: 900;
      text-align: center;
      padding: 8px 0;
    }}
    .prompt-area {{
      padding: 22px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    .prompt-foot {{
      position: relative;
      padding: 0 22px 22px;
      display: flex;
      justify-content: flex-end;
    }}
    .gen-btn, .publish-btn, .cta-sub-btn {{
      padding: 14px 30px;
      border-radius: 999px;
      border: 4px solid {theme['border']};
      font-size: 28px;
      font-weight: 900;
      display: inline-block;
    }}
    .badge-mini {{
      padding: 5px 14px;
      border-radius: 999px;
      font-size: 18px;
      font-weight: 900;
    }}
    .site-nav {{
      margin: 18px 20px 10px;
      padding: 14px 20px;
      border-radius: 16px;
      background: {theme['ground']};
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 28px;
    }}
    .site-nav-pill {{
      padding: 6px 14px;
      border-radius: 999px;
      font-size: 18px;
      font-weight: 900;
    }}
    .site-hero {{
      margin: 6px 20px 14px;
      padding: 28px 20px;
      border-radius: 20px;
      text-align: center;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 14px;
    }}
    .site-cta {{
      padding: 10px 24px;
      border-radius: 999px;
      font-size: 28px;
      font-weight: 900;
    }}
    .site-cards {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
      padding: 0 20px 22px;
    }}
    .site-card {{
      padding: 20px 14px;
      border-radius: 16px;
      border: 3px solid {theme['border']};
      background: {theme['surface2']};
      font-size: 28px;
      font-weight: 800;
      text-align: center;
    }}
    .chat-stack {{
      padding: 24px;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }}
    .bubble {{
      padding: 16px 22px;
      border-radius: 22px;
      border: 3px solid {theme['border']};
      font-size: 28px;
      font-weight: 800;
      max-width: 90%;
    }}
    .bubble.user {{ align-self: flex-end; }}
    .bubble.ai {{ align-self: flex-start; background: {theme['surface2']}; }}
    .url-pill {{
      padding: 14px 24px;
      border-radius: 16px;
      background: {theme['ground']};
      color: {theme['accent2']};
      font-size: 28px;
      font-weight: 800;
      width: 100%;
    }}
    .split-wrap {{
      width: 730px;
      display: flex;
      flex-direction: column;
      gap: 18px;
    }}
    .split-pane {{
      background: {theme['surface']};
      border: 5px solid {theme['border']};
      border-radius: 24px;
      padding: 20px 24px;
    }}
    .split-tag {{
      display: inline-block;
      padding: 6px 16px;
      border-radius: 999px;
      color: #fff;
      font-size: 22px;
      font-weight: 900;
      margin-bottom: 10px;
    }}
    .split-txt {{ font-size: 28px; font-weight: 800; }}
    .net-stage {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 28px 26px 8px;
      gap: 12px;
    }}
    .net-node {{
      padding: 18px 22px;
      border-radius: 18px;
      border: 4px solid {theme['border']};
      background: {theme['ground']};
      font-size: 28px;
      font-weight: 900;
    }}
    .net-wire {{
      position: relative;
      flex: 1;
      height: 8px;
      background: {theme['muted']};
      border-radius: 999px;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .net-pkt {{
      width: 28px;
      height: 28px;
      border-radius: 8px;
      border: 3px solid {theme['border']};
    }}
    .cta-card {{
      padding: 36px 26px;
      text-align: center;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 18px;
    }}
    .cta-eyebrow {{ font-size: 22px; font-weight: 800; color: {theme['muted']}; letter-spacing: 0.08em; }}
    .cta-name {{ font-size: 56px; font-weight: 900; }}
    .small-note {{ font-size: 28px; font-weight: 700; color: {theme['muted']}; }}
    .cursor-icon {{
      position: absolute;
      right: 48px;
      bottom: 8px;
      width: 42px;
      height: 42px;
      pointer-events: none;
    }}
  </style>
  <div id="root" data-composition-id="{comp_id}" data-width="1080" data-height="1920">
    {markup}
  </div>
  <script>
    {anim_js}
  </script>
</template>
"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html_text, encoding="utf-8")


def _write_hud_html(
    dest: Path,
    total_dur: float,
    theme: dict[str, str],
    font_css: str = "",
    start_offset: float = 0.0,
    display_total_dur: float | None = None,
) -> None:
    """Root-level HUD overlay with real per-second elapsed clock & synchronized progress bar."""
    hero_col2 = theme.get("hero_accent2", theme["accent2"])
    full_span = max(total_dur, float(display_total_dur or (start_offset + total_dur)))
    first_sec = max(0, int(math.floor(start_offset)))
    last_sec = max(first_sec, int(math.floor(start_offset + total_dur)))
    clock_spans = "".join(
        f'<span id="hud_clk_{s}" class="hud-sec" style="opacity:{1 if s == first_sec else 0}">{s // 60}:{s % 60:02d}</span>'
        for s in range(first_sec, last_sec + 1)
    )
    tick_js = "\n      ".join(
        f'tl.set("#hud_clk_{s - 1}", {{ opacity: 0 }}, {max(0.01, s - start_offset):.3f});\n'
        f'      tl.set("#hud_clk_{s}", {{ opacity: 1 }}, {max(0.01, s - start_offset):.3f});'
        for s in range(first_sec + 1, last_sec + 1)
    )
    pct0 = max(0.01, min(0.99, start_offset / max(1.0, full_span)))
    pct1 = max(pct0, min(1.0, (start_offset + total_dur) / max(1.0, full_span)))
    html_text = f"""<template>
  <style>
    {font_css}
    #hud_root {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      background: transparent;
      color: {theme['ink']};
      font-family: {theme['font']};
    }}
    .top-bar {{
      position: absolute;
      top: 72px;
      left: 72px;
      right: 72px;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}
    .brand-chip {{
      display: flex;
      align-items: center;
      gap: 14px;
      font-size: 30px;
      font-weight: 900;
      letter-spacing: 0.04em;
    }}
    .brand-c {{
      width: 44px;
      height: 44px;
      border-radius: 12px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-weight: 900;
      font-size: 28px;
    }}
    .clock-chip {{
      position: relative;
      min-width: 110px;
      height: 40px;
      font-family: 'JetBrainsMonoLocal', monospace;
      font-size: 30px;
      font-weight: 900;
      color: {hero_col2};
    }}
    .hud-sec {{
      position: absolute;
      right: 0;
      top: 0;
    }}
    .global-track {{
      position: absolute;
      left: 84px;
      width: 912px;
      bottom: 225px;
      height: 10px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.16);
      overflow: hidden;
    }}
    .global-fill {{
      width: 100%;
      height: 100%;
      border-radius: 999px;
      transform-origin: left center;
      background: {theme['accent2']};
    }}
  </style>
  <div id="hud_root" data-composition-id="hud" data-width="1080" data-height="1920">
    <div class="top-bar" data-layout-ignore>
      <div class="brand-chip"><span class="brand-c" style="background:{theme['accent2']};color:#0b0724">C</span><span>TECH / {int(round(full_span))}</span></div>
      <div class="clock-chip">{clock_spans}</div>
    </div>
    <div class="global-track" data-layout-ignore><div id="hud_bar" class="global-fill"></div></div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo("#hud_bar", {{ scaleX: {pct0:.4f} }}, {{ scaleX: {pct1:.4f}, duration: {total_dur:.3f}, ease: "none" }}, 0);
    {tick_js}
    window.__timelines["hud"] = tl;
  </script>
</template>
"""
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(html_text, encoding="utf-8")


def render_hyperframes_video(
    video_id: int,
    topic: str,
    language: str,
    voice: str,
    voice_fallback: bool,
    script_payload: dict[str, Any],
    style: str = "auto_mix",
    show_subtitles: bool = False,
    ig_cta_handle: str = "@abcd_coder",
    uploaded_images: list[dict[str, Any]] | None = None,
    broll_images: dict[str, dict[str, Any]] | None = None,
    on_stage: Callable[[str, str], None] | None = None,
) -> dict[str, Any]:
    """Generate a complete HyperFrames 9:16 composition + Gemini 3.8 voiceover + SFX/BGM and render MP4."""
    if not HYPERFRAMES_CLI_JS.is_file():
        raise FileNotFoundError(f"HyperFrames skill CLI missing at {HYPERFRAMES_CLI_JS}")

    env = video_engine.build_runtime_env()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

    last_style = db.get_last_video_style(exclude_id=video_id)
    resolved_style = style_themes.resolve_style_for_video(style, video_id, last_style=last_style)
    theme = HF_STYLE_VARS.get(resolved_style, HF_STYLE_VARS["neon-cyber"])

    slug = _slugify(topic)
    proj_dir = PROJECTS_DIR / f"hf_{video_id}_{slug}"
    if proj_dir.exists():
        shutil.rmtree(proj_dir, ignore_errors=True)

    # 1. Scaffold official HyperFrames 9:16 portrait project
    _run_hf_cli(
        ["init", str(proj_dir), "--skip-skills", "--resolution", "portrait", "--non-interactive", "--skill=hyperframes"],
        cwd=BASE_DIR,
        env=env,
        label="init",
    )

    # 2. Voiceover via Gemini 3.8 Flash TTS (with Edge-TTS creator fallback)
    voice_used, total_dur, line_timings = _synthesize_voice(
        proj_dir=proj_dir,
        topic=topic,
        language=language,
        voice=voice,
        voice_fallback=voice_fallback,
        script_payload=script_payload,
        on_stage=on_stage,
    )

    if on_stage:
        on_stage("rendering", f"Composing HyperFrames 9:16 scenes ({resolved_style}) & mastering audio...")

    # 3. Package local fonts, 5-stage emotional Stereo BGM & full varied SFX library
    font_css = _copy_project_fonts(proj_dir)
    storyboard = script_payload["storyboard"]
    cut_windows=shorts_director.windows(storyboard,line_timings,total_dur,proj_dir / "assets" / "narration.wav")
    n_cuts=len(cut_windows)
    (proj_dir / "direction.json").write_text(json.dumps(storyboard,ensure_ascii=False,indent=2),encoding="utf8")

    bgm_asset = proj_dir / "assets" / "bgm.wav"
    _generate_emotional_bgm_wav(bgm_asset, total_dur, cut_windows)
    (proj_dir / "audio").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(bgm_asset, proj_dir / "audio" / "bgm.wav")

    sfx_dir = proj_dir / "assets" / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    # Only clean tonal/mechanical MP3s (NEVER harsh glitch-1/2/3 or error.mp3 scratching noises)
    sfx_files = (
        "chime.mp3", "click-soft.mp3", "click.mp3", "impact-bass-1.mp3",
        "key-press.mp3", "notification.mp3", "ping.mp3", "pop.mp3",
        "riser.mp3", "sparkle.mp3", "typing.mp3", "whoosh-short.mp3", "whoosh.mp3",
    )
    avail_sfx: dict[str, Path] = {}
    for fname in sfx_files:
        src = SFX_SOURCE_DIR / fname
        if src.is_file():
            dst = sfx_dir / fname
            shutil.copyfile(src, dst)
            avail_sfx[fname] = dst
    _generate_clean_sfx_library(sfx_dir, avail_sfx)

    sfx_events, sfx_labels = _select_scene_sfx(storyboard, cut_windows, avail_sfx)

    # 3b. Package uploaded user photos (Mode A: EXIF-stripped local copies + optional portrait cutout)
    photo_assets: dict[str, dict[str, Any]] = {}
    if uploaded_images:
        up_dir = proj_dir / "assets" / "uploads"
        up_dir.mkdir(parents=True, exist_ok=True)
        for im in uploaded_images:
            src_p = Path(str(im.get("path") or ""))
            if not src_p.is_file():
                continue
            p_idx = int(im.get("index", len(photo_assets)))
            dst_name = f"photo_{p_idx}{src_p.suffix.lower()}"
            dst_p = up_dir / dst_name
            shutil.copyfile(src_p, dst_p)
            cutout_rel = ""
            if im.get("role") == "host_portrait":
                cut_p = up_dir / f"photo_{p_idx}_cutout.png"
                if media_prep.try_extract_foreground_cutout(dst_p, cut_p, env):
                    cutout_rel = f"assets/uploads/photo_{p_idx}_cutout.png"
            photo_assets[f"photo_{p_idx}"] = {
                "rel": f"assets/uploads/{dst_name}",
                "cutout_rel": cutout_rel,
                "role": str(im.get("role") or "ui_proof"),
                "focal_point": str(im.get("focal_point") or "center"),
                "subject": str(im.get("subject") or ""),
            }
    if broll_images:
        broll_dir = proj_dir / "assets" / "broll"
        broll_dir.mkdir(parents=True, exist_ok=True)
        for bk, binfo in broll_images.items():
            bsrc = Path(str((binfo or {}).get("path") or ""))
            if bsrc.is_file():
                bdst_name = f"{bk}{bsrc.suffix.lower() or '.jpg'}"
                shutil.copyfile(bsrc, broll_dir / bdst_name)
                photo_assets[bk] = {"rel": f"assets/broll/{bdst_name}", "subject": str(binfo.get("subject") or "")}

    # Build master audio mix first so comp_dur & final cut match mix.wav exact frame length
    _build_audio_mix_wav(proj_dir, total_dur, sfx_events, env)
    with wave.open(str(proj_dir / "audio" / "mix.wav"), "rb") as _wf:
        mix_dur = _wf.getnframes() / float(_wf.getframerate() or 48000)
    comp_dur = min(total_dur, mix_dur) if mix_dur > 1.0 else total_dur
    if cut_windows:
        cut_windows[-1] = (cut_windows[-1][0], max(cut_windows[-1][0] + 0.5, comp_dur), cut_windows[-1][2])

    # 4. Build sub-compositions (1 per cut) with voice-energy lip sync, captions, cue_list & captions.srt
    scene_hosts: list[str] = []
    cue_list: list[dict[str, Any]] = []
    srt_blocks: list[str] = []
    nar_wav = proj_dir / "assets" / "narration.wav"

    for idx in range(n_cuts):
        sc = storyboard[idx]
        t_start, t_end, _ = cut_windows[idx]
        dur = round(max(0.5, t_end - t_start), 3)
        comp_id = f"scene_{idx:02d}"
        jaw_keys = _extract_jaw_keyframes(nar_wav, t_start, dur)

        _write_scene_html(
            dest=proj_dir / "compositions" / f"{comp_id}.html",
            idx=idx,
            sc=sc,
            spoken_line=str(line_timings[idx].get("text") or ""),
            dur=dur,
            theme=theme,
            jaw_keys=jaw_keys,
            font_css=font_css,
            t_start=t_start,
            total_dur=comp_dur,
            caps=str(line_timings[idx].get("caps") or ""),
            show_subtitles=show_subtitles,
            phrases=line_timings[idx].get("phrases"),
            is_last=(idx == n_cuts - 1),
            photo_assets=photo_assets,
        )

        scene_hosts.append(
            f'      <div id="{comp_id}" class="clip" data-composition-id="{comp_id}" '
            f'data-composition-src="compositions/{comp_id}.html" data-start="{t_start:.3f}" '
            f'data-duration="{dur:.3f}" data-track-index="1" data-track-kind="graphics" '
            f'data-width="1080" data-height="1920"></div>'
        )

        cue_list.append({
            "beat": idx + 1,
            "start": round(t_start, 3),
            "end": round(t_end, 3),
            "voice": str(line_timings[idx].get("text") or ""),
            "screenText": " | ".join(str(x) for x in (sc.get("card_lines") or [])[:3]),
            "action": str(sc.get("scene_type") or "terminal_live"),
            "sound": sfx_labels[idx],
        })
        cue_list[-1]["layout"]=sc.get("cp_layout","legacy")
        for a,b,phrase in shorts_director.chunks(line_timings[idx],t_start,t_end):
            srt_blocks.append(f"{len(srt_blocks)+1}\n{_format_srt_ts(a)} --> {_format_srt_ts(b)}\n{phrase}\n")

    # Save cue_list.json & captions/captions.srt
    (proj_dir / "cue_list.json").write_text(json.dumps(cue_list, indent=2, ensure_ascii=False), encoding="utf-8")
    (proj_dir / "captions").mkdir(parents=True, exist_ok=True)
    (proj_dir / "captions" / "captions.srt").write_text("\n".join(srt_blocks), encoding="utf-8")
    if storyboard[0].get("cp_layout"):
        captions_host = ""
    else:
        _write_hud_html(proj_dir / "compositions" / "hud.html", comp_dur, theme, font_css=font_css)
        captions_host = (
            f'      <div id="hud" class="clip" data-composition-id="hud" '
            f'data-composition-src="compositions/hud.html" data-start="0" '
            f'data-duration="{comp_dur:.3f}" data-track-index="6" data-track-kind="graphics" '
            f'data-width="1080" data-height="1920"></div>'
        )
    # 5. Assemble root index.html following exact HyperFrames + hyperframes-hindi-reels contract
    index_html = f"""<!doctype html>
<html lang="hi" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      {font_css}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: {'#07080d' if storyboard[0].get('cp_layout') else theme['ground']}; font-family: {theme['font']}; }}
      #root {{ position: relative; width: 1080px; height: 1920px; }}
      .bg-base {{ position: absolute; inset: 0; background: {'#07080d' if storyboard[0].get('cp_layout') else theme['ground']}; }}
    </style>
  </head>
  <body>
    <div
      id="root"
      data-composition-id="main"
      data-start="0"
      data-duration="{comp_dur:.3f}"
      data-width="1080"
      data-height="1920"
    >
      <div class="bg-base"></div>
{chr(10).join(scene_hosts)}
{captions_host}
      <audio id="mix" class="clip" src="audio/mix.wav" data-start="0" data-duration="{comp_dur:.3f}" data-track-index="2" data-volume="1.0"></audio>
    </div>
    <script>
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
"""
    (proj_dir / "index.html").write_text(index_html, encoding="utf-8")

    # 6. Validate composition with HyperFrames CLI check --json
    if on_stage:
        on_stage("rendering", "Validating HyperFrames timeline & rendering 1080x1920 MP4...")

    chk_raw = _run_hf_cli(["check", "--json", str(proj_dir)], cwd=proj_dir, env=env, label="check")
    try:
        chk_json = json.loads(chk_raw)
        if chk_json.get("ok") is not True or chk_json.get("browserSkipped") or chk_json.get("errors"):
            raise RuntimeError(f"HyperFrames check failed or skipped browser: {str(chk_json)[:800]}")
    except json.JSONDecodeError as exc:
        raise RuntimeError("Invalid HyperFrames check output") from exc

    # 7. Render final MP4 using HyperFrames CLI (--low-memory-mode for 7.7 GB host RAM safety)
    local_render = proj_dir / "renders" / f"hf_{video_id}_{slug}.mp4"
    local_render.parent.mkdir(parents=True, exist_ok=True)
    _run_hf_cli(
        [
            "render",
            str(proj_dir),
            "--quality",
            "looks",
            "--low-memory-mode",
            "--frames-cache-dir",
            str(BASE_DIR / "temp" / "hf_frames_cache"),
            "-o",
            str(local_render),
        ],
        cwd=proj_dir,
        env=env,
        label="render",
    )

    if not local_render.is_file() or local_render.stat().st_size < 10_000:
        raise RuntimeError(f"HyperFrames render produced missing/empty MP4 at {local_render}")

    final_output = OUTPUT_DIR / f"hf_{video_id}_{slug}.mp4"
    qa=shorts_director.check_export(local_render,comp_dur,env)
    (proj_dir / "export-check.json").write_text(json.dumps(qa,indent=2),encoding="utf8")
    shutil.copyfile(local_render, final_output)

    # 8. Fast platform-native Instagram Reel CTA outro swap (~12s) -> Follow @abcd_coder!
    ig_output = final_output
    ig_clean = (ig_cta_handle or "").strip()
    yt_clean = str((storyboard[-1] if storyboard else {}).get("handle") or "Coder Pavan").strip()
    if ig_clean and ig_clean.lower() != yt_clean.lower() and len(cut_windows) >= 2:
        try:
            ig_proj = proj_dir / "ig_outro"
            if ig_proj.exists():
                shutil.rmtree(ig_proj, ignore_errors=True)
            _run_hf_cli(
                ["init", str(ig_proj), "--skip-skills", "--resolution", "portrait", "--non-interactive", "--skill=hyperframes"],
                cwd=BASE_DIR,
                env=env,
                label="init_ig_outro",
            )
            spoken_ig_tag = ig_clean.lstrip("@").replace("_", " ")
            if language.lower().strip() == "english":
                ig_line_text = f"Follow {ig_clean} for more quick tech explainers!"
                ig_line_tts = f"Follow {spoken_ig_tag} for more quick tech explainers!"
            else:
                ig_line_text = f"Aise hi tech videos ke liye {ig_clean} ko follow zaroor karein!"
                ig_line_tts = f"ऐसे ही tech videos के लिए {spoken_ig_tag} को follow ज़रूर करें!"

            ig_pkg = {
                "title": f"Follow {ig_clean}",
                "lines": [{"text": ig_line_text, "tts": ig_line_tts, "caps": f"FOLLOW *NOW | {ig_clean.upper()}"}],
            }
            _, cta_dur, cta_timings = _synthesize_voice(
                proj_dir=ig_proj,
                topic=topic,
                language=language,
                voice=voice_used,
                voice_fallback=voice_fallback,
                script_payload=ig_pkg,
            )
            cta_font_css = _copy_project_fonts(ig_proj)
            _generate_emotional_bgm_wav(ig_proj / "assets" / "bgm.wav", cta_dur, [(0.0, cta_dur, False)])
            (ig_proj / "audio").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ig_proj / "assets" / "bgm.wav", ig_proj / "audio" / "bgm.wav")
            ig_sfx_dir = ig_proj / "assets" / "sfx"
            ig_sfx_dir.mkdir(parents=True, exist_ok=True)
            ig_avail: dict[str, Path] = {}
            for fn in ("click-soft.mp3", "notification.mp3"):
                if (SFX_SOURCE_DIR / fn).is_file():
                    shutil.copyfile(SFX_SOURCE_DIR / fn, ig_sfx_dir / fn)
                    ig_avail[fn] = ig_sfx_dir / fn
            _generate_clean_sfx_library(ig_sfx_dir, ig_avail)
            cta_events = []
            if "click-soft.mp3" in ig_avail:
                cta_events.append((0.20, ig_avail["click-soft.mp3"], 0.40))
            if "sfx_brand_chime.wav" in ig_avail:
                cta_events.append((0.40, ig_avail["sfx_brand_chime.wav"], 0.46))
            _build_audio_mix_wav(ig_proj, cta_dur, cta_events, env)
            with wave.open(str(ig_proj / "audio" / "mix.wav"), "rb") as _iwf:
                ig_mix_dur = _iwf.getnframes() / float(_iwf.getframerate() or 48000)
            cta_comp_dur = min(cta_dur, ig_mix_dur) if ig_mix_dur > 0.5 else cta_dur

            ig_photo_assets: dict[str, dict[str, Any]] = {}
            if broll_images:
                ig_broll = ig_proj / "assets" / "broll"
                ig_broll.mkdir(parents=True, exist_ok=True)
                for bk, binfo in broll_images.items():
                    bsrc = Path(str((binfo or {}).get("path") or ""))
                    if bsrc.is_file():
                        bdst_name = f"{bk}{bsrc.suffix.lower() or '.jpg'}"
                        shutil.copyfile(bsrc, ig_broll / bdst_name)
                        ig_photo_assets[bk] = {"rel": f"assets/broll/{bdst_name}", "subject": str(binfo.get("subject") or "")}

            t_cut = float(cut_windows[-1][0])
            ig_total_span = t_cut + cta_comp_dur
            ig_sc = dict(storyboard[-1])
            ig_sc.update({
                "scene_type": "cta_subscribe",
                "world": "closer",
                "cp_layout": "closer",
                "badge": "FOLLOW US",
                "big_word": ig_clean.upper(),
                "danger": False,
                "handle": ig_clean,
                "cta_label": "FOLLOW NOW",
                "cta_eyebrow": "SAVE THIS REEL",
                "card_lines": [f"Follow {ig_clean}", "Daily Tech & AI", "Save & Share"],
            })
            _write_scene_html(
                dest=ig_proj / "compositions" / "scene_00.html",
                idx=max(0, n_cuts - 1),
                sc=ig_sc,
                spoken_line=ig_line_text,
                dur=cta_comp_dur,
                theme=theme,
                jaw_keys=_extract_jaw_keyframes(ig_proj / "assets" / "narration.wav", 0.0, cta_dur),
                font_css=cta_font_css,
                t_start=0.0,
                total_dur=ig_total_span,
                caps=f"FOLLOW *NOW | {ig_clean.upper()}",
                show_subtitles=show_subtitles,
                phrases=cta_timings[0].get("phrases") if cta_timings else None,
                is_last=True,
                photo_assets=ig_photo_assets,
            )
            _write_hud_html(
                ig_proj / "compositions" / "hud.html",
                cta_comp_dur,
                theme,
                font_css=cta_font_css,
                start_offset=t_cut,
                display_total_dur=ig_total_span,
            )
            ig_index = f"""<!doctype html>
<html lang="hi" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" /><meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>{cta_font_css} *{{margin:0;padding:0;box-sizing:border-box}} html,body{{width:1080px;height:1920px;overflow:hidden;background:{'#07080d' if ig_sc.get('cp_layout') else theme['ground']};font-family:{theme['font']}}} #root{{position:relative;width:1080px;height:1920px}} .bg-base{{position:absolute;inset:0;background:{'#07080d' if ig_sc.get('cp_layout') else theme['ground']}}}</style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{cta_comp_dur:.3f}" data-width="1080" data-height="1920">
      <div class="bg-base"></div>
      <div id="scene_00" class="clip" data-composition-id="scene_00" data-composition-src="compositions/scene_00.html" data-start="0" data-duration="{cta_comp_dur:.3f}" data-track-index="1" data-track-kind="graphics" data-width="1080" data-height="1920"></div>
      <div id="hud" class="clip" data-composition-id="hud" data-composition-src="compositions/hud.html" data-start="0" data-duration="{cta_comp_dur:.3f}" data-track-index="6" data-track-kind="graphics" data-width="1080" data-height="1920"></div>
      <audio id="mix" class="clip" src="audio/mix.wav" data-start="0" data-duration="{cta_comp_dur:.3f}" data-track-index="2" data-volume="1.0"></audio>
    </div>
    <script>window.__timelines["main"] = gsap.timeline({{ paused: true }});</script>
  </body>
</html>"""
            if ig_sc.get("cp_layout"):
                ig_index="\n".join(row for row in ig_index.splitlines() if 'id="hud"' not in row)
            (ig_proj / "index.html").write_text(ig_index, encoding="utf-8")
            ig_cta_mp4 = ig_proj / "ig_cta.mp4"
            _run_hf_cli(
                ["render", str(ig_proj), "--quality", "looks", "--low-memory-mode", "-o", str(ig_cta_mp4)],
                cwd=ig_proj,
                env=env,
                label="render_ig_cta",
            )
            ig_final = OUTPUT_DIR / f"hf_{video_id}_{slug}_ig.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-v", "error", "-y",
                    "-t", f"{t_cut:.3f}", "-i", str(local_render),
                    "-i", str(ig_cta_mp4),
                    "-filter_complex", "[0:v][0:a][1:v][1:a]concat=n=2:v=1:a=1[v][a]",
                    "-map", "[v]", "-map", "[a]",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", "-crf", "18",
                    "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k",
                    str(ig_final),
                ],
                env=env,
                check=True,
            )
            if ig_final.is_file() and ig_final.stat().st_size > 10_000:
                shorts_director.check_export(ig_final,ig_total_span,env)
                ig_output = ig_final
        except Exception as exc:
            raise RuntimeError("IG outro failed. YouTube export retained locally, auto-upload halted.") from exc

    return {
        "project_dir": str(proj_dir),
        "video_path": str(final_output),
        "ig_video_path": str(ig_output),
        "voice_used": voice_used,
        "duration_sec": total_dur,
        "style_used": resolved_style,
    }
