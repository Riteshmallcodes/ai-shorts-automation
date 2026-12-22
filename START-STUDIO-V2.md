# Coder Pavan Studio v2

Extract into a NEW directory. Keep your existing database, environment files and projects in place. Never commit production credentials. This copy includes the uploaded project, a replacement director, offline demo source and tests. Open the extracted project folder containing app/ in Antigravity.

## Windows PowerShell

Use a compatible Python version (3.11 or 3.12 suggested for the optional ML packages), Node, npm and FFmpeg with ffprobe available in PATH. Use an existing virtual environment or create a new one.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:CP_PREVIEW="1"
$env:CP_FORMAT="guide"
.\.venv\Scripts\python.exe run_dashboard.py
```

Configure your own provider keys privately. Turn scheduled jobs and both automatic uploads off for testing. Select HyperFrames and enable subtitles. Check voice settings and create one test topic. Inspect projects/hf_*/direction.json, audio, captions and export-check.json. Test YouTube and IG endings separately. Stop the local dashboard with Ctrl+C. Change CP_FORMAT to auto and restart to try varied routes. Other options include contrast, checklist, editorial, evidence, journey or legacy for the old presenter. CP_HINDI_VOICE controls the Edge fallback only. Use a fresh shell to clear temporary variables.

CP_PREVIEW=1 blocks upload paths inside app/pipeline.py. It does not disable the network, other server instances, external providers or workflows. Existing scheduler defaults and GitHub Actions have not been changed. The app can send photos to Gemini for analysis. Use only authorized uploads.

## Optional offline storyboard demonstration

```powershell
.\.venv\Scripts\python.exe -m pip install reportlab pymupdf
ffmpeg -filters | Select-String flite
.\.venv\Scripts\python.exe examples/preview.py
```

Requires an FFmpeg build with flite and libx264. The demo uses its own proof/ output directory and replaces prior demo files there. It creates a local English speech sample, separate audio, test HTML and proof/Template-Preview.mp4 using a PDF-based preview renderer. It mocks provider imports. No remote services, HyperFrames execution or Hindi TTS are needed for this separate preview. Review dependency licenses before redistribution.

## Antigravity prompt

Use coder-pavan-studio. Keep CP_PREVIEW=1, no posting. Make a 40 second Hinglish Reel on cloud photo sync. Use real approved photos where available. Verify the first shot, explain one mechanism visually, match movement to narration, provide SRT and separate voice/music, and inspect the exported MP4. Compare with the last three formats. Give an evidence-based score and unresolved issues. Stop before any provider charge or private external transfer.

## Rollback

CP_FORMAT=legacy restores the old layout branch. To revert all changes reopen the untouched original project. The ZIP contains no new credentials, downloaded models or replacement database. See CHANGES.patch for code differences. Optional tools in SKILL.md are a selection catalogue, not installed dependencies.
