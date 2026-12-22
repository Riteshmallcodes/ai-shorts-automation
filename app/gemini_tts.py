"""Gemini 3.8 Flash natural human TTS voiceover synthesizer + studio mastering."""

from __future__ import annotations

import base64
import json
import os
import re
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np
import requests
from dotenv import load_dotenv

from app import video_engine

BASE_DIR = Path(__file__).resolve().parent.parent

# Put 3.8 Flash first, 3.8 Flash Lite second, 2.5 Flash Preview TTS third
GEMINI_TTS_MODELS = (
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
    "gemini-2.5-flash-preview-tts",
)

GEMINI_VOICES: dict[str, dict[str, str]] = {
    "gem_charon": {
        "voice_name": "Charon",
        "label": "Gemini Charon",
        "gender": "Male",
        "accent": "Trending Viral Shorts Creator",
        "delivery": "Genuine young Indian male creator talking directly to a close friend near a studio mic: warm chest resonance, authentic emotional rise-and-fall, curious intrigue on questions, serious weight on warnings, smiling relief on the solution, natural micro-breaths, never robotic or flat announcer style.",
    },
    "gem_fenrir": {
        "voice_name": "Fenrir",
        "label": "Gemini Fenrir",
        "gender": "Male",
        "accent": "High-Energy Explainer",
        "delivery": "Expressive high-energy Indian male storyteller with genuine excitement, crisp vocal emphasis on surprising numbers, warm human inflection and natural conversational rhythm.",
    },
    "gem_orus": {
        "voice_name": "Orus",
        "label": "Gemini Orus",
        "gender": "Male",
        "accent": "Deep Authoritative Tech",
        "delivery": "Deep, grounded, emotionally engaging Indian male narrator speaking calmly like an experienced senior engineer sharing insider advice—rich tone, thoughtful pauses, zero stiffness.",
    },
    "gem_puck": {
        "voice_name": "Puck",
        "label": "Gemini Puck",
        "gender": "Male",
        "accent": "Lively Storyteller",
        "delivery": "Friendly, expressive young Indian male storyteller with natural smile in the voice, lively pitch movement and everyday Hinglish warmth.",
    },
    "gem_kore": {
        "voice_name": "Kore",
        "label": "Gemini Kore",
        "gender": "Female",
        "accent": "Confident Warm Creator",
        "delivery": "Warm, confident, modern female Indian tech creator voice with natural conversational pacing and crystal clarity.",
    },
    "gem_zephyr": {
        "voice_name": "Zephyr",
        "label": "Gemini Zephyr",
        "gender": "Female",
        "accent": "Bright Social Media",
        "delivery": "Bright, engaging, energetic social media Reels narrator with friendly Indian Hinglish pronunciation.",
    },
}

_ACRONYM_MAP_HI = {
    "OTP": "ओटीपी",
    "API": "एपीआई",
    "HTTPS": "एचटीटीपीएस",
    "HTTP": "एचटीटीपी",
    "SQL": "एसक्यूएल",
    "XSS": "एक्सएसएस",
    "VPN": "वीपीएन",
    "DNS": "डीएनएस",
    "URL": "यूआरएल",
    "UI": "यूआई",
    "UX": "यूएक्स",
    "AI": "एआई",
    "IP": "आईपी",
    "CPU": "सीपीयू",
    "GPU": "जीपीयू",
    "RAM": "रैम",
    "SSD": "एसएसडी",
    "GB": "जीबी",
    "MB": "एमबी",
    "QR": "क्यूआर",
    "CSS": "सीएसएस",
    "HTML": "एचटीएमएल",
    "NIST": "निस्ट",
}


def is_gemini_voice(voice_id: str) -> bool:
    return voice_id in GEMINI_VOICES


def _get_gemini_key() -> str:
    load_dotenv(BASE_DIR / ".env", override=True)
    return os.getenv("GEMINI_API_KEY", "").strip()


def clean_spoken_for_tts(text: str, language: str = "hinglish") -> str:
    """Keep display spellings separate from natural Indian pronunciation; zero robotic letter-chopping."""
    s = str(text or "").strip()
    s = re.sub(r"https?://", "", s, flags=re.I)
    s = re.sub(r"[*_`#~|]+", " ", s)
    s = s.replace("->", " to ").replace("⇄", " to ").replace("→", " to ")
    s = s.replace("&", " aur ").replace("%", " percent ")
    s = re.sub(r"₹\s*(\d[\d,]*)", r"\1 rupaye", s)
    if language.lower().strip() != "english":
        s = re.sub(r"\bCoder\s+Pavan\b", "कोडर पवन", s, flags=re.I)
        # Collapse any spaced capital acronyms ("O T P" -> "OTP") then map cleanly for Indian Hindi cadence
        s = re.sub(r"\b([A-Z])\s+([A-Z])\s+([A-Z])(?:\s+([A-Z]))?\b", lambda m: "".join(g for g in m.groups() if g), s)
        for k, v in _ACRONYM_MAP_HI.items():
            s = re.sub(rf"\b{k}\b", v, s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _pcm_to_wav(pcm: bytes, mime: str) -> bytes:
    m_rate = re.search(r"(?:^|;)\s*rate=(\d+)", mime or "", re.I)
    sr = int(m_rate.group(1)) if m_rate else 24000
    hdr = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF",
        36 + len(pcm),
        b"WAVE",
        b"fmt ",
        16,
        1,
        1,
        sr,
        sr * 2,
        2,
        16,
        b"data",
        len(pcm),
    )
    return hdr + pcm


def _call_gemini_tts_wav(
    api_key: str,
    text: str,
    voice_name: str,
    delivery_style: str,
    language: str,
    models: tuple[str, ...] = GEMINI_TTS_MODELS,
) -> bytes:
    """Call Gemini TTS safely so style metadata is NEVER spoken aloud as an intro."""
    clean_text = clean_spoken_for_tts(text, language=language)
    if not clean_text:
        raise ValueError("Empty spoken text passed to Gemini TTS")

    lang_tag = (
        "Natural conversational English"
        if language.lower().strip() == "english"
        else "Natural conversational Indian Hindi/Hinglish"
    )
    style_meta = (
        f"{delivery_style} ({lang_tag}). Vary emotion naturally by sentence: sound genuinely curious on questions, "
        "expressive on revelations, and warm on the closing line. Speak only the exact input lines directly with no intro."
    )

    last_err: Exception | None = None
    for model_name in models:
        is_38 = model_name.startswith("gemini-3.8-")
        for attempt in range(2):
            try:
                if is_38:
                    # Official Gemini 3.8 Interactions API: speech_metadata keeps style out of spoken audio
                    r = requests.post(
                        "https://generativelanguage.googleapis.com/v1beta/interactions",
                        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                        json={
                            "model": model_name,
                            "input": [
                                {
                                    "type": "user_input",
                                    "content": [
                                        {
                                            "type": "text",
                                            "text": clean_text,
                                            "annotations": [{"type": "speech_metadata", "style": style_meta}],
                                        }
                                    ],
                                }
                            ],
                            "response_format": {"type": "audio", "mime_type": "audio/wav"},
                            "generation_config": {"speech_config": [{"voice": voice_name}]},
                            "store": False,
                        },
                        timeout=90,
                    )
                    if r.status_code in (404, 429):
                        last_err = RuntimeError(f"{model_name} HTTP {r.status_code}: {r.text[:220]}")
                        break  # Immediately move to next fallback model instead of retrying quota/missing
                    if not r.ok:
                        raise RuntimeError(f"{model_name} HTTP {r.status_code}: {r.text[:240]}")
                    payload = r.json()
                    if payload.get("status") != "completed":
                        raise RuntimeError(f"{model_name} incomplete status: {payload.get('status')}")
                    audio_parts = [
                        p
                        for st in (payload.get("steps") or [])
                        if st.get("type") == "model_output"
                        for p in (st.get("content") or [])
                        if p.get("type") == "audio" and p.get("data")
                    ]
                    if not audio_parts:
                        raise RuntimeError(f"{model_name} returned no audio block")
                    raw = base64.b64decode(audio_parts[0]["data"])
                else:
                    # Older preview TTS fallback: send ONLY spoken text (no prompt instructions in text)
                    r = requests.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}",
                        json={
                            "contents": [{"parts": [{"text": clean_text}]}],
                            "generationConfig": {
                                "responseModalities": ["AUDIO"],
                                "speechConfig": {
                                    "voiceConfig": {
                                        "prebuiltVoiceConfig": {"voiceName": voice_name}
                                    }
                                },
                            },
                        },
                        timeout=90,
                    )
                    if r.status_code in (404, 429):
                        last_err = RuntimeError(f"{model_name} HTTP {r.status_code}: {r.text[:220]}")
                        break
                    if not r.ok:
                        raise RuntimeError(f"{model_name} HTTP {r.status_code}: {r.text[:240]}")
                    data = r.json()
                    parts = data["candidates"][0]["content"]["parts"]
                    inline = next((p["inlineData"] for p in parts if "inlineData" in p), None)
                    if not inline or not inline.get("data"):
                        raise RuntimeError(f"{model_name} returned no inline audio")
                    raw = base64.b64decode(inline["data"])
                    if raw[:4] != b"RIFF":
                        raw = _pcm_to_wav(raw, str(inline.get("mimeType") or ""))

                if len(raw) < 1000 or raw[:4] != b"RIFF":
                    raise RuntimeError(f"{model_name} returned invalid WAV audio ({len(raw)} bytes)")
                return raw
            except Exception as exc:
                last_err = exc
    raise RuntimeError(f"Gemini TTS failed: {last_err}")


def _trim_silence(x: np.ndarray, sr: int, thr: float = 0.008) -> np.ndarray:
    idx = np.where(np.abs(x) > thr)[0]
    if not len(idx):
        return x
    a = max(0, int(idx[0]) - int(0.015 * sr))
    b = min(len(x), int(idx[-1]) + int(0.04 * sr))
    return x[a:b]


def _find_silences(x: np.ndarray, sr: int, thr: float = 0.016, min_len: float = 0.045) -> list[tuple[float, float]]:
    hop = int(0.01 * sr)
    n = len(x) // hop
    if n <= 0:
        return []
    rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1))
    quiet = rms < thr * (float(np.abs(x).max()) + 1e-9)
    out: list[tuple[float, float]] = []
    st = None
    for f, q in enumerate(quiet):
        if q and st is None:
            st = f
        if (not q or f == n - 1) and st is not None:
            if (f - st) * 0.01 >= min_len:
                out.append((st * 0.01, f * 0.01))
            st = None
    return out


def _read_wav_mono(path: Path) -> tuple[int, np.ndarray]:
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        raw = w.readframes(w.getnframes())
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    return sr, arr


def _write_wav_mono(path: Path, sr: int, arr: np.ndarray) -> None:
    pcm = np.clip(arr * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _master_wav_bytes(raw_wav: bytes, sr_out: int = 24000, speed: float = 1.04) -> np.ndarray:
    """Apply crisp warm Shorts creator EQ + gentle compression + normalize via ffmpeg."""
    env = video_engine.build_runtime_env()
    spd = max(0.85, min(1.25, float(speed)))
    af = [
        "highpass=f=75",
        "equalizer=f=135:t=q:w=1.1:g=2.6",
        "equalizer=f=3200:t=q:w=1.2:g=0.8",
        "acompressor=threshold=-16dB:ratio=2.4:attack=6:release=70",
    ]
    if abs(spd - 1.0) > 0.01:
        af.append(f"atempo={spd:.3f}")

    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "in.wav"
        dst = Path(td) / "out.wav"
        src.write_bytes(raw_wav)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", ",".join(af), "-ac", "1", "-ar", str(sr_out), str(dst)],
            env=env,
            check=True,
        )
        _, arr = _read_wav_mono(dst)
        return _trim_silence(arr, sr_out)


def synthesize_gemini_preview(voice_id: str, text: str, dest_mp3: Path, language: str = "hinglish") -> Path:
    meta = GEMINI_VOICES.get(voice_id)
    if not meta:
        raise ValueError(f"Unknown Gemini voice: {voice_id}")
    if dest_mp3.is_file() and dest_mp3.stat().st_size > 4096:
        return dest_mp3

    api_key = _get_gemini_key()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing in .env")

    # Prefer Flash Lite first for Voice Lab previews to save main Flash TTS daily quota
    preview_models = ("gemini-3.8-flash-lite-tts", "gemini-3.8-flash-tts", "gemini-2.5-flash-preview-tts")
    raw_wav = _call_gemini_tts_wav(
        api_key=api_key,
        text=text,
        voice_name=meta["voice_name"],
        delivery_style=meta["delivery"],
        language=language,
        models=preview_models,
    )
    env = video_engine.build_runtime_env()
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / "p.wav"
        src.write_bytes(raw_wav)
        dest_mp3.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-y", "-i", str(src),
                "-af", "highpass=f=75,equalizer=f=145:t=q:w=1.2:g=2.4,acompressor=threshold=-16dB:ratio=2.8:attack=5:release=60,atempo=1.04",
                "-ac", "1", "-ar", "44100", "-b:a", "192k", str(dest_mp3),
            ],
            env=env,
            check=True,
        )
    return dest_mp3


def _align_lines_with_whisper(
    x: np.ndarray,
    sr: int,
    spoken_parts: list[str],
    display_lines: list[dict[str, Any]],
    t_offset: float,
) -> list[dict[str, Any]]:
    """Align spoken lines to exact acoustic speech boundaries via Whisper word timestamps + pause snapping."""
    dur_g = len(x) / sr
    n = len(display_lines)
    pauses = _find_silences(x, sr, thr=0.015, min_len=0.045)
    word_list: list[tuple[float, float, str]] = []

    try:
        import whisper

        with tempfile.TemporaryDirectory() as td:
            wav16 = Path(td) / "align16.wav"
            wav_src = Path(td) / "align_src.wav"
            _write_wav_mono(wav_src, sr, x)
            env = video_engine.build_runtime_env()
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(wav_src), "-ar", "16000", "-ac", "1", str(wav16)],
                env=env,
                check=True,
            )
            model = whisper.load_model("base")
            res = model.transcribe(str(wav16), word_timestamps=True)
            for seg in res.get("segments") or []:
                for w in seg.get("words") or []:
                    ws = float(w.get("start") or 0.0)
                    we = float(w.get("end") or ws + 0.1)
                    wt = str(w.get("word") or "").strip()
                    if wt:
                        word_list.append((ws, we, wt))
    except Exception:
        word_list = []

    cuts = [0.0]
    if n > 1:
        if len(word_list) >= n * 2:
            # Map cumulative spoken word ratios onto actual Whisper word-gap timestamps (prevents late-video CTA drift)
            word_counts = np.array([max(1, len(sp.split())) for sp in spoken_parts], dtype=float)
            ratios = np.cumsum(word_counts)[:-1] / word_counts.sum()
            prev_c = 0.0
            W = len(word_list)
            for r in ratios:
                idx = max(1, min(W - 1, int(round(r * W))))
                lo = max(1, idx - 2)
                hi = min(W - 1, idx + 2)
                # Pick biggest acoustic pause between adjacent Whisper words near idx
                best_k = max(range(lo, hi + 1), key=lambda k: word_list[k][0] - word_list[k - 1][1])
                gap_mid = 0.5 * (word_list[best_k - 1][1] + word_list[best_k][0])
                if word_list[best_k][0] - word_list[best_k - 1][1] < 0.04:
                    # Also check raw acoustic silence near word_list[idx].start
                    target_t = word_list[idx][0]
                    near = [p for p in pauses if abs((p[0] + p[1]) / 2 - target_t) < 0.45 and (p[0] + p[1]) / 2 > prev_c + 0.35]
                    if near:
                        p = min(near, key=lambda p: abs((p[0] + p[1]) / 2 - target_t))
                        gap_mid = 0.5 * (p[0] + p[1])
                    else:
                        gap_mid = target_t
                chosen = max(prev_c + 0.40, min(dur_g - 0.35 * (n - len(cuts)), gap_mid))
                cuts.append(chosen)
                prev_c = chosen
        else:
            lens = np.array([max(1, len(sp)) for sp in spoken_parts], dtype=float)
            prev_c = 0.0
            for c in np.cumsum(lens)[:-1] / lens.sum() * dur_g:
                near = [p for p in pauses if abs((p[0] + p[1]) / 2 - c) < 0.75 and (p[0] + p[1]) / 2 > prev_c + 0.4]
                if near:
                    p = min(near, key=lambda p: abs((p[0] + p[1]) / 2 - c))
                    chosen = (p[0] + p[1]) / 2
                else:
                    chosen = max(prev_c + 0.45, float(c))
                cuts.append(chosen)
                prev_c = chosen

    out: list[dict[str, Any]] = []
    for j, ln in enumerate(display_lines):
        a = 0.0 if j == 0 else cuts[j]
        b = dur_g if j == n - 1 else cuts[j + 1]
        b = max(a + 0.35, b)
        # Split each line cleanly into 3-6 word phrase chunks synced to Whisper speech pace
        words_disp = str(ln["text"] or "").strip().split()
        phrases: list[dict[str, Any]] = []
        if len(words_disp) <= 6:
            phrases.append({"text": " ".join(words_disp), "start": round(t_offset + a, 3), "end": round(t_offset + b, 3)})
        else:
            # Split cleanly near midpoint into 2 crisp chunks (3-6 words each)
            mid = (len(words_disp) + 1) // 2
            chunks = [" ".join(words_disp[:mid]), " ".join(words_disp[mid:])]
            span = b - a
            t_mid = round(a + span * (len(chunks[0]) / max(1, len(chunks[0]) + len(chunks[1]))), 3)
            # Snap mid split to nearby Whisper word gap inside [a, b] if available
            in_win = [w for w in word_list if w[0] >= a + 0.25 and w[1] <= b - 0.25]
            if len(in_win) >= 2:
                best_g = min(range(len(in_win) - 1), key=lambda k: abs(in_win[k][1] - t_mid))
                t_mid = max(a + 0.35, min(b - 0.35, 0.5 * (in_win[best_g][1] + in_win[best_g + 1][0])))
            phrases.append({"text": chunks[0], "start": round(t_offset + a, 3), "end": round(t_offset + t_mid, 3)})
            phrases.append({"text": chunks[1], "start": round(t_offset + t_mid, 3), "end": round(t_offset + b, 3)})

        out.append({
            "text": ln["text"],
            "caps": ln.get("caps") or "",
            "start": round(t_offset + a, 3),
            "end": round(t_offset + b, 3),
            "phrases": phrases,
        })
    return out


def synthesize_gemini_project(
    proj_dir: Path,
    lines: list[dict[str, Any]],
    voice_id: str,
    language: str,
    speed: float = 1.03,
    lead: float = 0.16,
    gap: float = 0.10,
    outro: float = 0.75,
) -> float:
    """Synthesize full 48kHz narration in 1 coherent Gemini TTS call + Whisper acoustic alignment."""
    meta = GEMINI_VOICES.get(voice_id)
    if not meta:
        raise ValueError(f"Unknown Gemini voice: {voice_id}")
    api_key = _get_gemini_key()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing in .env")

    sr = 48000
    n = len(lines)
    spoken_parts = [clean_spoken_for_tts(str(ln.get("tts") or ln["text"]), language=language) for ln in lines]
    full_joined = " ".join(p if re.search(r"[.?!।]$", p) else f"{p}." for p in spoken_parts)

    if len(full_joined) <= 1300 or n < 4:
        groups = [list(range(n))]
    else:
        mid = n // 2
        groups = [list(range(0, mid)), list(range(mid, n))]

    out_chunks = [np.zeros(int(lead * sr))]
    t_cur = float(len(out_chunks[0]) / sr)
    line_timings: list[dict[str, Any]] = [None] * n  # type: ignore[list-item]

    for g in groups:
        g_parts = [spoken_parts[idx] for idx in g]
        spoken_text = " ".join(p if re.search(r"[.?!।]$", p) else f"{p}." for p in g_parts)
        raw = _call_gemini_tts_wav(
            api_key=api_key,
            text=spoken_text,
            voice_name=meta["voice_name"],
            delivery_style=meta["delivery"],
            language=language,
        )
        x = _master_wav_bytes(raw, sr_out=sr, speed=speed)
        aligned = _align_lines_with_whisper(
            x=x,
            sr=sr,
            spoken_parts=g_parts,
            display_lines=[lines[idx] for idx in g],
            t_offset=t_cur,
        )
        for idx, item in zip(g, aligned):
            item["i"] = idx
            line_timings[idx] = item

        pause_arr = np.zeros(int(gap * sr)) if len(groups) > 1 else np.zeros(0)
        out_chunks.extend([x, pause_arr])
        t_cur += (len(x) + len(pause_arr)) / sr

    out_chunks.append(np.zeros(int(outro * sr)))
    y = np.concatenate(out_chunks)
    y = y / (float(np.abs(y).max()) + 1e-9) * 0.90

    data_dir = proj_dir / "data"
    audio_dir = proj_dir / "audio"
    data_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)
    wav_path = data_dir / "narration.wav"
    _write_wav_mono(wav_path, sr, y)
    _write_wav_mono(audio_dir / "narration.wav", sr, y)
    total_dur = round(len(y) / sr, 3)

    (data_dir / "lines.json").write_text(
        json.dumps(
            {
                "duration": total_dur,
                "voice": voice_id,
                "speed": speed,
                "lines": line_timings,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return total_dur


def synthesize_edge_tts_project(
    proj_dir: Path,
    lines: list[dict[str, Any]],
    voice_name: str,
    language: str,
    speed: float = 1.05,
    lead: float = 0.16,
    gap: float = 0.08,
    outro: float = 0.75,
) -> float:
    """Cross-platform pure-Python Edge-TTS fallback (works on Windows & Ubuntu cloud without external venv)."""
    import asyncio
    import edge_tts

    sr = 48000
    n = len(lines)
    spoken_parts = [clean_spoken_for_tts(str(ln.get("tts") or ln["text"]), language=language) for ln in lines]
    spoken_text = " ".join(p if re.search(r"[.?!।]$", p) else f"{p}." for p in spoken_parts)
    env = video_engine.build_runtime_env()

    with tempfile.TemporaryDirectory() as td:
        mp3_path = Path(td) / "edge_raw.mp3"
        wav_path = Path(td) / "edge_raw.wav"

        async def _save() -> None:
            comm = edge_tts.Communicate(spoken_text, voice_name, rate="+0%")
            await comm.save(str(mp3_path))

        asyncio.run(_save())
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(mp3_path), "-ac", "1", "-ar", "24000", str(wav_path)],
            env=env,
            check=True,
        )
        x = _master_wav_bytes(wav_path.read_bytes(), sr_out=sr, speed=speed)

    lead_arr = np.zeros(int(lead * sr))
    t_cur = float(len(lead_arr) / sr)
    aligned = _align_lines_with_whisper(
        x=x,
        sr=sr,
        spoken_parts=spoken_parts,
        display_lines=lines,
        t_offset=t_cur,
    )
    for idx, item in enumerate(aligned):
        item["i"] = idx

    y = np.concatenate([lead_arr, x, np.zeros(int(outro * sr))])
    y = y / (float(np.abs(y).max()) + 1e-9) * 0.90

    data_dir = proj_dir / "data"
    audio_dir = proj_dir / "audio"
    data_dir.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)
    _write_wav_mono(data_dir / "narration.wav", sr, y)
    _write_wav_mono(audio_dir / "narration.wav", sr, y)
    total_dur = round(len(y) / sr, 3)

    (data_dir / "lines.json").write_text(
        json.dumps(
            {
                "duration": total_dur,
                "voice": voice_name,
                "speed": speed,
                "lines": aligned,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return total_dur
