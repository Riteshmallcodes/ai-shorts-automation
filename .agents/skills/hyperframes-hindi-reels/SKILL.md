---
name: hyperframes-hindi-reels
description: Create or revise Hindi and Hinglish educational Reels, YouTube Shorts and animated explainers using HeyGen HyperFrames. Use for script-first requests, storyboards, animated characters, kinetic typography, Hindi voiceover, synced captions and vertical MP4 rendering. Continue from a previously approved script when the user says “banao” or “render karo”.
---

# HyperFrames Hindi Reels

Make one concept easy to explain back after a single viewing. Follow the user's brief first. Use these defaults for missing details.

## Choose the next action

- “Pehle script do” or “storyboard only” → return a timed script and stop. Include spoken lines, visible actions, screen text and sound cues. Never spend voice credits at this stage.
- “Banao” after a script → reuse that script, character and timing. Render the video. Preserve approved wording wherever possible. Disclose material changes.
- “Video banao” with a topic → plan internally and deliver the MP4. Ask only if a necessary input is missing.
- “Sirf voice badlo” or another revision → preserve unaffected work. Recalculate speech timing, captions and gestures whenever narration changes. Keep the original file intact.
- Match the user's conversational language. For a new educational short, default to 60 seconds, 1080 × 1920, 30 fps, Hindi speech with familiar English terms, captions and a quiet instrumental bed. Honor other durations, languages, aspect ratios and silence requests.

## Write for the ear

Start with a concrete question or surprising action. Skip introductions and channel logos before the hook. Use one familiar example throughout. Define technical terms in everyday language, then use the correct exam term. Verify technical claims, numbers and changing facts before recording.

Draft roughly 115–135 spoken words for a minute. Read aloud and measure the actual audio. Remove filler before speeding up speech. Keep display spellings separate from pronunciation, for example “128 GB” on screen and “एक सौ अट्ठाईस जी बी” in audio.

### Example storyboard for Cloud Computing

| Seconds | Spoken direction | Motion the viewer can follow |
|---|---|---|
| 0–4 | “128 GB के फोन पर हज़ारों फिल्में कैसे देख लेते हो?” | A student raises a phone. Film posters fill the frame. |
| 4–12 | “पूरी फिल्म एक साथ डाउनलोड नहीं होती। छोटे हिस्से आते हैं और वीडियो चलता रहता है।” | Show segments entering a small playback buffer. Start playback before the last segment arrives. |
| 12–21 | Explain streaming, then ask where the video comes from. | Trace one segment back through the network to a server rack. |
| 21–33 | Explain cloud computing as access to computing resources over a network when needed. | Show storage and processing as two different resources. |
| 33–46 | A website grows from 100 visitors to one lakh. | Increase requests, show a queue, add servers and split requests between them. |
| 46–55 | Explain scaling down and usage-based billing where applicable. | Reduce demand, release capacity, slow the cost counter. |
| 55–60 | “भीड़ घटने पर एक्स्ट्रा सर्वर हटाने का क्या फायदा है?” | Hold the question. Return to the student's phone for a loop. |

Keep streaming and cloud computing distinct. Streaming describes delivery. Cloud infrastructure can support it. Automatic scaling requires configuration. Use the table as a timing pattern and replace its examples for a new topic.

## Prepare the project

Work in a new project folder. Keep index.html, assets/, audio/, captions/ and renders/ together. Save a machine-readable cue list with start, end, voice, screenText, action and sound for each beat. Use seconds throughout. Keep narration, music and effects separately editable.

Check Node, npm, FFmpeg, ffprobe and a working Chromium binary. Prefer a project's installed HyperFrames version. Inspect local help for available commands. For a new npm project, run once in an empty folder when dependency installation is available.

~~~sh
npm init -y
npm install --save-exact hyperframes gsap
npx hyperframes --version
npx hyperframes render --help
~~~

Keep the lockfile. Copy node_modules/gsap/dist/gsap.min.js to assets/gsap.min.js. Package licensed fonts and media locally. Use an explicit @font-face for Noto Sans Devanagari and a compatible Latin font. Check conjuncts, matras, numerals and ₹ in a real frame. Keep account credentials outside the project. Use authorized providers and licensed assets. Never invent a voice ranking or an API result.

## Record and time the audio first

1. Use supplied narration if available. Otherwise select an authorized Hindi voice. Aim for a friendly Indian presenter, conversational pace and a brief pause after the hook. Test the first two lines for acronym pronunciation. If the named voice is unavailable, disclose a suitable substitute. If exact identity is essential, request the necessary recording before substituting.
2. Generate short phrases with consistent settings. Measure durations and retain natural breaths. Use word timestamps when available. Otherwise align phrase captions to measured clips and use phrase highlighting. Never describe estimated timing as word alignment.
3. Adjust copy or pauses until the last word fits comfortably. Leave a short tail. Mix voice, subtle music and purposeful effects into audio/mix.wav at the target duration. Duck music during speech. Check intelligibility on a phone speaker and prevent clipping.
4. If narration cannot be made, preserve the script and timed captions. Label any silent preview clearly. Do not present it as a voiced final.

## Direct the motion

- Design the first frame for a paused phone screen. Put the subject and problem in view immediately. Start with a dark indigo background, warm yellow focus text and cyan data paths unless the brief specifies another style.
- Keep a recurring character sheet with face, hairstyle, outfit, scale and palette. Rig head, pupils, brows, eyelids, mouth, torso and arms separately. Anticipate a gesture with eye movement, bend the elbow and settle the hand on the spoken keyword. Leave breathing room between gestures.
- For stylized 2D speech, use smoothed voice energy to drive jaw opening. Close the mouth in pauses. Use phoneme timing for precise lip sync. For requested 3D work, use a rigged model, lighting and camera depth.
- Make movement explain cause and effect. When traffic rises, let the queue grow before adding capacity. Reuse a moving object to connect adjacent scenes. Avoid constant zooms, unnecessary flashes and decorative motion competing with speech.
- At 1080 × 1920, start with 72 px side margins, 150 px top clearance and 300 px bottom clearance. Allow extra space for right-side platform controls. Keep captions to two short lines, typically 48–60 px with generous line height. Test at phone size. Break Hindi on word boundaries and preserve grapheme clusters.

## Build a seekable composition

Use one paused GSAP timeline for each composition. Drive visuals from absolute timeline time. Keep all animation finite. Avoid timers, network requests during rendering, wall-clock time and random changes between frames. Animate children inside timed clips. Use separate lanes for overlapping clips and z-index for paint order. Keep GSAP transforms on their own elements.

This three-second silent smoke test checks timeline registration. Copy it to index.html only for testing. Replace its text, duration, layout and animation for production.

~~~html
<!doctype html>
<html lang="hi">
<head>
<meta charset="utf-8">
<style>
body{margin:0}
#main{position:relative;overflow:hidden;width:1080px;height:1920px;background:#150f35}
#scene{position:absolute;inset:0;display:grid;place-items:center}
#title{font:700 124px sans-serif;color:#ffe066}
</style>
<script src="assets/gsap.min.js"></script>
</head>
<body>
<div id="main" data-composition-id="main" data-start="0" data-duration="3"
 data-width="1080" data-height="1920">
 <div id="scene" class="clip" data-track-index="0" data-start="0" data-duration="3">
  <span id="title">128 GB?</span>
 </div>
</div>
<script>
const tl = gsap.timeline({paused:true})
tl.fromTo("#title",{y:70,scale:0.86},{y:0,scale:1,duration:0.42,ease:"back.out(1.4)"},0)
tl.to("#title",{scale:1.07,duration:2.58,ease:"sine.inOut"},0.42)
window.__timelines = window.__timelines || {}
window.__timelines.main = tl
</script>
</body>
</html>
~~~

Set root duration to the requested total. Set each scene's own start and duration. End the last visible hold on the final frame. Add the following inside the root for a 60-second mixed track. Adjust its duration for other lengths. Give each audio element a unique ID. Let HyperFrames control playback. Mute embedded videos unless their audio is explicitly needed.

~~~html
<audio id="mix" class="clip" data-track-index="1" data-start="0"
 data-duration="60" src="audio/mix.wav"></audio>
~~~

## Professional Sound Design System

- Analyze every scene before selecting sound effects.
- Never reuse the same transition sound excessively.
- Match sound effects to visible actions.
- Keep narration clearly intelligible throughout.
- Apply automatic audio ducking during speech (both BGM and SFX buses).
- Avoid harsh electronic scratching and excessive glitches.
- Use subtle keyboard sounds for typing animations.
- Use counting ticks for numerical animations.
- Use short impacts for important reveals.
- Use confirmation chimes for successful actions.
- Use warning sounds only for danger scenes.
- Synchronize sound effects within 1–2 frames (33–66ms) of the intended visual action.
- Maintain emotional progression in background music (Hook suspense → Tech beats → Danger tension → Solution uplift → Branded ending resolve).
- Avoid unnecessary sound effects on every text entrance.
- Target approximately -14 LUFS integrated loudness (4–7 LU loudness range).
- Keep true peak at or below -1 dBTP (48 kHz Stereo audio).
- Check the final mix on headphones and phone speakers.
- Verify voiceover, captions and visuals remain synchronized (zero CTA timing drift).
- Add a distinct branded ending sound.
- Review the exported video before delivery.

## Advanced Video Quality Control

### 1. Sound Design
- Remove harsh electronic scratching sounds.
- Avoid continuous white noise and distorted glitches.
- Keep narration intelligible throughout.
- Use voice-driven audio ducking.
- Reduce competing effects by 6–12 dB during speech.
- Use short, meaningful sound effects.
- Avoid repeating identical transition sounds.
- Use smooth audio fades.
- Target approximately -14 LUFS integrated loudness.
- Maintain true peak below -1 dBTP.
- Review audio on headphones and mobile speakers.

### 2. Character Animation
- Maintain consistent character identity.
- Connect shoulders, elbows, wrists and hands.
- Prevent detached or floating body parts.
- Implement natural blinking and breathing.
- Synchronize mouth movement with narration.
- Use emotion-based facial expressions.
- Avoid repeating identical pointing gestures.
- Alternate close-up and medium compositions.
- Make the character visually readable on mobile.

### 3. Motion Graphics
- Avoid repetitive rectangular information cards.
- Create scene-specific visual compositions.
- Use meaningful object animation.
- Apply smooth easing and anticipation.
- Include controlled camera movements.
- Use visual storytelling instead of static slides.
- Maintain consistent typography and color hierarchy.
- Avoid unnecessary transitions and screen shaking.

### 4. Dynamic Captions
- Synchronize captions with actual speech timestamps.
- Display a maximum of two lines.
- Highlight important spoken keywords.
- Use phrase-level timing when word timing is unavailable.
- Preserve platform-safe margins.
- Prevent overlapping and clipped text.

### 5. Content Accuracy
- Verify educational and technical claims.
- Avoid misleading security guarantees.
- Distinguish hypothetical examples from real-world facts.
- Prioritize defensive cybersecurity education.
- Remove unsupported numerical claims.

### 6. Mandatory Quality Review
Before delivering the final MP4:
- Inspect all scene transitions.
- Check character anatomy and gestures.
- Check for detached animation elements.
- Verify caption synchronization.
- Check voice pronunciation.
- Detect harsh or repetitive sound effects.
- Measure integrated loudness and true peak.
- Verify the progress bar and timer.
- Inspect first and last frames.
- Review the actual exported video.
- Fix identified issues before final delivery.

## Render and verify

Create renders/ before exporting. With a local CLI that supports these flags, run from the project folder.

~~~sh
npx hyperframes lint .
npx hyperframes render . --fps 30 -w 1 --start 0 --end 3 -o renders/proof.mp4
npx hyperframes render . --fps 30 -w 1 -o renders/final.mp4
ffprobe -v error -show_entries stream=codec_name,width,height,avg_frame_rate,nb_frames,duration:format=duration -of json renders/final.mp4
ffmpeg -v error -i renders/final.mp4 -f null -
~~~

- On an 8 GB laptop start with one worker. If Chromium fails, check the executable with --version and set HYPERFRAMES_BROWSER_PATH to a verified compatible browser. If capture stalls, test a short interval and check missing assets, fonts and console errors first.
- For a self-contained canvas scene only, a fallback can seek the paused timeline to frameIndex / fps, draw the entire frame and encode with FFmpeg. Include the mixed audio once. Verify the fallback captures every visible layer. Disclose the alternate export route.
- For a 60-second 30 fps delivery, expect exactly 1,800 frames. Check H.264, yuv420p, AAC when voiced, correct orientation and duration. Inspect opening, transitions, busiest caption, final question and last frame. Compare speech and captions near the beginning, middle and end. Fix clipping, freezes, missing glyphs, overlap or audio drift before delivery.
- Return a playable MP4 link, duration, dimensions and any important substitutions or unverified checks. Include editable project files when requested. Never claim an export or listening check that did not happen.

## Example requests

- “CPU cache par 60 sec ki Hinglish Reel. Pehle script do.”
- “Banao. Same character rakho aur captions Hindi mein do.”
- “Isko 30 seconds mein revise karo. Music hatao, voice rakho.”

## Upstream references

- [HyperFrames repository](https://github.com/heygen-com/hyperframes)
- [Composition format](https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes/references/format.md)
- [Explainer guidance](https://github.com/heygen-com/hyperframes/blob/main/skills/hyperframes/references/types/explainer.md)
