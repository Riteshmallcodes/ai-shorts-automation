"""Voice catalog and cached live audio sample generator for Voice Lab testing."""

from __future__ import annotations

import asyncio
import hashlib
import os
from pathlib import Path
from typing import Any

import edge_tts
import requests
from dotenv import load_dotenv

from app import gemini_tts

BASE_DIR = Path(__file__).resolve().parent.parent
PREVIEW_DIR = BASE_DIR / "data" / "voice_previews"

EL_VOICE_IDS: dict[str, str] = {
    "el_adam": "pNInz6obpgDQGcFmaJgB",
    "el_liam": "TX3LPaxmHKxFdv7VOQHJ",
    "el_chris": "iP95p4xoKVk53GoZ742B",
    "el_brian": "nPczCjzI2devNBz1zQrb",
}

VOICES: list[dict[str, Any]] = [
    {
        "id": "gem_charon",
        "name": "Gemini Charon (Trending Viral Male)",
        "engine": "Gemini 3.8 TTS",
        "gender": "Male",
        "accent": "Natural Viral Shorts Creator",
        "free": True,
        "default_sample": "रुको! क्या आपको पता है कि ninety percent developers यह एक coding mistake करते हैं?",
    },
    {
        "id": "gem_fenrir",
        "name": "Gemini Fenrir (High-Energy Male)",
        "engine": "Gemini 3.8 TTS",
        "gender": "Male",
        "accent": "Punchy Fast Reels Narrator",
        "free": True,
        "default_sample": "दस minute में बनी website पांच minute में hack हो सकती है, जानिए असली वजह!",
    },
    {
        "id": "gem_orus",
        "name": "Gemini Orus (Deep Tech Male)",
        "engine": "Gemini 3.8 TTS",
        "gender": "Male",
        "accent": "Deep Documentary Style",
        "free": True,
        "default_sample": "हर API request के पीछे एक secret token काम करता है जिसे अक्सर लोग ignore कर देते हैं।",
    },
    {
        "id": "gem_puck",
        "name": "Gemini Puck (Lively Storyteller)",
        "engine": "Gemini 3.8 TTS",
        "gender": "Male",
        "accent": "Conversational Creator",
        "free": True,
        "default_sample": "आज हम सिर्फ़ चालीस seconds में समझेंगे कि HTTPS आपके password को कैसे बचाता है।",
    },
    {
        "id": "gem_kore",
        "name": "Gemini Kore (Warm Creator Female)",
        "engine": "Gemini 3.8 TTS",
        "gender": "Female",
        "accent": "Modern Hindi/Hinglish Creator",
        "free": True,
        "default_sample": "रुको! बिना एक भी line code लिखे अपनी portfolio website live कैसे करें!",
    },
    {
        "id": "gem_zephyr",
        "name": "Gemini Zephyr (Bright Social Female)",
        "engine": "Gemini 3.8 TTS",
        "gender": "Female",
        "accent": "Energetic Shorts Voice",
        "free": True,
        "default_sample": "सिर्फ़ साठ seconds में सीखिए कि cloud server आपका data सुरक्षित कैसे रखता है!",
    },
    {
        "id": "en-US-AndrewMultilingualNeural",
        "name": "Edge Andrew Multilingual (Creator Male)",
        "engine": "Edge-TTS",
        "gender": "Male",
        "accent": "Smooth Multilingual Hinglish",
        "free": True,
        "default_sample": "Wait! Here is how your phone finds the exact server out of billions of devices worldwide.",
    },
    {
        "id": "en-US-BrianMultilingualNeural",
        "name": "Edge Brian Multilingual (Warm Male)",
        "engine": "Edge-TTS",
        "gender": "Male",
        "accent": "Warm Multilingual Creator",
        "free": True,
        "default_sample": "Ninety percent of developers expose secret keys in frontend code without realizing it.",
    },
    {
        "id": "en-IN-PrabhatNeural",
        "name": "Edge Prabhat (Indian English Male)",
        "engine": "Edge-TTS",
        "gender": "Male",
        "accent": "Indian English",
        "free": True,
        "default_sample": "Wait! Ninety percent of developers expose secret keys in frontend code without realizing it.",
    },
    {
        "id": "en-IN-NeerjaExpressiveNeural",
        "name": "Edge Neerja Expressive (Indian English)",
        "engine": "Edge-TTS",
        "gender": "Female",
        "accent": "Indian English Expressive",
        "free": True,
        "default_sample": "Stop scrolling! Here is how hackers exploit missing database rules in under five minutes.",
    },
    {
        "id": "hi-IN-SwaraNeural",
        "name": "Edge Swara (Hindi Female)",
        "engine": "Edge-TTS",
        "gender": "Female",
        "accent": "Hindi / Hinglish India",
        "free": True,
        "default_sample": "सिर्फ़ पैंतालीस seconds में सीखिए कि DNS server इंटरनेट पर आपकी website कैसे ढूंढता है!",
    },
    {
        "id": "hi-IN-MadhurNeural",
        "name": "Edge Madhur (Backup Hindi Male)",
        "engine": "Edge-TTS",
        "gender": "Male",
        "accent": "Hindi India",
        "free": True,
        "default_sample": "रुको! क्या आपको पता है कि आपकी website की API key कोई भी browser से देख सकता है?",
    },
    {
        "id": "el_adam",
        "name": "ElevenLabs Adam",
        "engine": "ElevenLabs",
        "gender": "Male",
        "accent": "Deep Viral Narrator",
        "free": False,
        "default_sample": "रुको! क्या आपको पता है कि ninety percent developers यह एक coding mistake करते हैं?",
    },
    {
        "id": "el_liam",
        "name": "ElevenLabs Liam",
        "engine": "ElevenLabs",
        "gender": "Male",
        "accent": "Energetic Creator",
        "free": False,
        "default_sample": "रुको! दस minute में बनी website पांच minute में hack हो सकती है, जानिए कैसे!",
    },
    {
        "id": "el_chris",
        "name": "ElevenLabs Chris",
        "engine": "ElevenLabs",
        "gender": "Male",
        "accent": "Warm Conversational",
        "free": False,
        "default_sample": "आज हम सिर्फ़ चालीस seconds में समझेंगे कि HTTPS आपके password को कैसे बचाता है।",
    },
    {
        "id": "el_brian",
        "name": "ElevenLabs Brian",
        "engine": "ElevenLabs",
        "gender": "Male",
        "accent": "Deep Documentary",
        "free": False,
        "default_sample": "हर API request के पीछे एक secret token काम करता है, जिसे लोग अक्सर ignore कर देते हैं।",
    },
]

_VOICE_MAP = {v["id"]: v for v in VOICES}


def list_voices() -> list[dict[str, Any]]:
    return [dict(v) for v in VOICES]


def _get_el_key() -> str:
    load_dotenv(BASE_DIR / ".env", override=True)
    return os.getenv("ELEVENLABS_API_KEY", "").strip()


async def _synth_edge_mp3(voice_id: str, text: str, dest: Path) -> None:
    comm = edge_tts.Communicate(text=text, voice=voice_id, rate="+6%")
    await comm.save(str(dest))


def generate_voice_preview(voice_id: str, custom_text: str | None = None) -> Path:
    """Synthesize or return cached MP3 preview clip for testing any configured voice."""
    meta = _VOICE_MAP.get(voice_id)
    if not meta:
        raise ValueError(f"Unknown voice id: {voice_id}")

    text = (custom_text or "").strip() or meta["default_sample"]
    text = text[:280]

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(f"{voice_id}::{text}".encode("utf-8")).hexdigest()[:12]
    safe_vid = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in voice_id)
    out_path = PREVIEW_DIR / f"{safe_vid}_{digest}.mp3"

    if out_path.is_file() and out_path.stat().st_size > 1000:
        return out_path

    if gemini_tts.is_gemini_voice(voice_id):
        return gemini_tts.synthesize_gemini_preview(voice_id, text, out_path)

    if voice_id in EL_VOICE_IDS:
        api_key = _get_el_key()
        if not api_key:
            raise RuntimeError("ELEVENLABS_API_KEY is missing in .env")
        el_id = EL_VOICE_IDS[voice_id]
        resp = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{el_id}",
            headers={"xi-api-key": api_key, "Content-Type": "application/json"},
            json={
                "text": text,
                "model_id": "eleven_v3",
                "voice_settings": {"stability": 0.45, "similarity_boost": 0.78},
            },
            timeout=45,
        )
        if resp.status_code != 200:
            raise RuntimeError(f"ElevenLabs preview error ({resp.status_code}): {resp.text[:220]}")
        out_path.write_bytes(resp.content)
        return out_path

    asyncio.run(_synth_edge_mp3(voice_id, text, out_path))
    return out_path
