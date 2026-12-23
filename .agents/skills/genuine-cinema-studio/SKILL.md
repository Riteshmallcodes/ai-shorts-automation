---
name: genuine-cinema-studio
description: Build genuine, non-template 9:16 documentary & creator Reels/Shorts by combining multi-track timeline craft, live camera zooms, full-bleed B-roll/AI visuals, word-anchored beats, and frame-level QA synthesized from 14 open-source video repositories.
---

# Genuine Cinema Studio — Unified Short-Video Production Skill

Synthesized cleanly from inspecting 14 open-source video tools and agentic pipelines (`OpenMontage`, `Pixelle-Video`, `openfilm`, `hypit`, `rea-video`, `openmotion`, `OpenChatCut`, `openscreen`, `Concat`, `filmcraft`, `lossless-cut`, `shotcut`, `palmier-pro`, `Wan2.2`). Every rule below exists to eliminate robotic slide-card templates and produce genuine, human-grade 9:16 Reels and YouTube Shorts.

---

## 1. Reference Architecture Map (What Each Inspected Repo Contributes)

| Repo | Role in This Workflow | Key Principle Adopted |
|---|---|---|
| `OpenMontageInc/OpenMontage` | End-to-end agentic producer | Separate research, scripting, visual sourcing, timeline assembly, and render passes cleanly. |
| `ATH-MaaS/Pixelle-Video` | Full-bleed automated B-roll | Never leave empty slide cards: give every spoken beat a concrete visual scene (photo, AI scene, or footage) + BGM + voice. |
| `JuneYaooo/rea-video` | Shot-by-shot `VIDEO.md` audit | Break down every beat by shot type (live, UI capture, 3D/AI, kinetic type), lighting, camera motion, and audio sync. |
| `openfilm/openfilm` | `frame(t)` live browser canvas | Every composition must be a deterministic function of timeline time `t` (`gsap` paused timeline), inspectable at any frame. |
| `nexu-io/openmotion` | `Motion.md` & brand recreation | Swap topics/brands cleanly while preserving cinematic pacing, typography hierarchy, and bespoke motion choreography. |
| `hypit-ai/hypit` | Word-anchored SVML pacing | Anchor every visual cut, zoom, and caption to **spoken word timestamps** (`Whisper` alignment), never arbitrary fixed seconds. |
| `getopenscreen/openscreen` | Product/UI camera choreography | For tutorials/apps: float the UI over blurred atmosphere, **physically pan & zoom 1.6x–2.0x onto the clicked control** with cursor smoothing + click ripple. |
| `0xsline/OpenChatCut` | Transcript-first & safe geometry | Keep captions out of faces/UI controls (`bottom: 260px` clear zone, max 3 words/beat) and allow non-destructive timeline edits. |
| `storytold/filmcraft` | Color & atmospheric finishing | Apply cohesive film look: subtle grain, deep shadows, radial depth vignette, warm-cool color split, and -14 LUFS sound polish. |
| `mltframework/shotcut` | Multi-track compositing & ducking | Layer voice stem, atmospheric stereo music bed (ducked -18 dB under speech), and frame-accurate foley SFX on separate tracks. |
| `mifi/lossless-cut` | Fast zero-loss trimming & muxing | Trim dead air cleanly before/after speech and use stream-copy / minimal re-encode when stitching platform endings. |
| `jub0t/Concat` | Short-form kinetic hooks & captions | Bold word-pop karaoke subtitles, energetic pacing, and zero wasted intro seconds. |
| `palmier-io/palmier-pro` | Timeline-native generative slots | Reserve generative media only for hero visual beats where real stock/UI isn't enough; verify outputs before compositing. |
| `Wan-Video/Wan2.2` | Cinematic motion grammar | Think in camera movement (push-in, whip pan, shallow depth-of-field, lighting contrast) rather than static posters. |

---

## 2. Anti-Template Ban List (Never Repeat Old Mistakes)

- **BANNED:** Plain light/dark rectangles stacked in the middle with `01`, `02`, `03` bullets on every cut.
- **BANNED:** Putting an empty centered card with giant headings on a static gradient backdrop for the whole video.
- **BANNED:** Repeating the same layout on back-to-back scenes, or letting any 2-second window sit completely still (always maintain subtle parallax, camera dolly `1.0 -> 1.12`, or kinetic element drift).
- **BANNED:** Clunky full-sentence dark caption pills, 1-word orphan captions, or captions covering UI controls.
- **BANNED:** Unverified visuals — every fetched/generated photo MUST pass a Vision relevance check (`no garbled AI letters, no stock watermarks, clear topic match`).

---

## 3. Genuine 4-World Scene Grammar (Mix Across One 22–35s Reel)

Do NOT stick to one layout! Alternate across these **4 distinct visual worlds** inside every Short:

1. **Atmospheric Cinema Opener (`0–3.5s` — `Pixelle` + `filmcraft` + `Wan2.2` aesthetic)**
   - Full-bleed high-resolution photography or custom AI editorial scene (`1080×1920`, `object-fit: cover`) with shallow dark-cinematic gradient vignette and subtle animated film grain.
   - **Giant 3-word Hook Typography** kinetic-masked directly over the lower-middle visual field + bold topic stamp (zero white box wrapper).
   - Continuous slow camera push-in (`scale 1.0 → 1.11`) from `t=0`.

2. **Interactive `openscreen` Camera-Follow UI Shot (`1–2 cuts`)**
   - Floating tilted/framed realistic phone or desktop browser viewport over blurred atmospheric B-roll.
   - Camera **physically pans & zooms 1.5x–1.9x** straight onto the active setting/button/URL bar as the animated cursor arrives and triggers a click ripple (`openscreen` motion style).

3. **Documentary Evidence / Marker-Highlight Cutout (`1–2 cuts` — `OpenMontage` + `OpenChatCut`)**
   - Full-bleed background B-roll dimmed with soft blur (`brightness(0.45)`) while an authentic **document/notification/headline snippet** rotates slightly in foreground and a glowing yellow/cyan highlighter pen sweeps across the critical phrase word-by-word.
   - Supports animated live stat/price counters or Before (grayscale/dim) vs After (vibrant crisp) visual split.

4. **Dynamic Motion Flow / Real Payoff + Branded Closing Beat**
   - High-contrast real-world photo split or visual causal flow over textured dark cinema backdrop (never sterile boxes), closing cleanly into a single platform-native CTA (`Subscribe` for YouTube / `Follow` for Instagram).

---

## 4. Narration, Word-Anchored Pacing & Sound Design (`hypit` + `shotcut` + `lossless-cut`)

1. **Ear-First Relatable Hinglish Script:**
   - Open mid-thought with a relatable daily habit challenge (`"Bhai, phone charge pe lagate waqt yeh galti roz karte ho?"`), ZERO greetings or channel intros.
   - Keep cuts short (`2.1–2.4` spoken words/sec), 1 concrete visual action per cut, with natural breathing commas/pauses in the Devanagari `tts` track so male creator voices (`Gemini Charon / Fenrir`) carry real human warmth and inflection at `1.00x` speed.
2. **Word-Anchored Subtitles (`OpenChatCut` + `Concat`):**
   - Display **2–4 words max per caption beat**, centered in the lower-middle safe zone (`bottom: 270px`, clear right/left margins), crisp bold white typography with soft dark drop shadow/outline + **1 highlighted accent word (`#ffe066` or `#22d3ee`)** and subtle pop (`scale 0.94 -> 1.0`). Zero chunky rectangle boxes.
3. **3-Track Audio Master (`shotcut` + `hyperframes`):**
   - Track 1: Warm human-EQ narration (`135 Hz +2.6 dB`, `-14 LUFS` foreground).
   - Track 2: Cinematic emotional music bed ducked `-18 dB` under speech, shifting mood from Hook suspense → Mechanism pulse → Resolution uplift.
   - Track 3: Meaningful frame-synced foley SFX (`camera shutter / film whoosh / soft UI click / confirmation chime`) timed within ±2 frames of visible motion — ZERO harsh glitches or repetitive scratches.

---

## 5. Mandatory Pre-Delivery QA Gate (`rea-video` + `openfilm`)

Before delivering any exported MP4:
1. Run `hyperframes check --json` — must return `ok: true` with `browserSkipped: false` and `0` lint/runtime errors.
2. Verify `ffprobe`: exact `1080×1920`, `30 fps`, `H.264 (yuv420p)`, `AAC 48 kHz stereo`, duration within `±0.4s` of timeline.
3. Measure `ffmpeg loudnorm` (`-14.0 ± 1.0 LUFS`, true peak `<= -1.0 dBTP`) and `blackdetect` (`0` black frames).
4. Visually inspect rendered contact-sheet frames across Hook, Middle UI zoom, Evidence highlight, and Outro to confirm zero overlapping captions, zero garbled AI images, and genuine non-template variety.
