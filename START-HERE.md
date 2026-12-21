# Coder Pavan Studio • Antigravity

1. ZIP ko project root mein extract karo. Check karo ki .agents/skills/coder-pavan-studio/SKILL.md dikhe. Existing folder ho toh pehle backup lo.
2. Project Antigravity mein kholo. Customizations mein coder-pavan-studio check karo. Naya chat kholo.
3. Apni photos, screen recordings aur optional voice inputs/ mein rakho. Reference reels ko alag references/ mein rakho. Kisi reference ko raw footage ki tarah istemal karna hai toh uske rights batao.
4. Neeche ka prompt paste karo.

> Use coder-pavan-studio. inputs/ ki images dekhkar best tech topic chuno. 40-second Hinglish Reel banao. Pehle result dikhao, phir actual steps. Meri photos private rakho. Available free Hindi voice use karo, licensed instrumental music khud select karo, SFX sync karo aur Roman Hindi captions lagao. Music na mile toh local synth use karo. Render dekhkar rating aur timecoded fixes do. Final MP4, SRT, credits aur editable source ZIP do. Publish mat karna.

## Cloud computing example

> Phone, server aur laptop ki images use karke cloud storage ko 60 seconds mein samjhao. Data copy ka route animate karo. Sync aur backup ka difference ek example se dikhao. Script pehle do.

## Local fallback on Windows

Open a fresh project terminal in PowerShell. Python 3.9+, ffmpeg with libass and ffprobe must be on PATH. Put three portrait JPGs named phone.jpg, server.jpg and laptop.jpg in inputs. Use a new directory each time.

```powershell
$skill = ".agents/skills/coder-pavan-studio"
New-Item -ItemType Directory -Path test01 -ErrorAction Stop
Copy-Item "$skill/scripts/studio.py","$skill/examples/plan.json","inputs/phone.jpg","inputs/server.jpg","inputs/laptop.jpg" -Destination test01
Set-Location test01
python studio.py sound
python studio.py render
python studio.py audit preview.mp4
```

Example 8 seconds ka hai. Apni narration voice.wav ke naam se test01 mein rakho. plan.json mein "voice": null ko "voice": "voice.wav" karo. Timing match karke render dobara chalao. Output candidate.mp4 hoga. Original music ko custom-bed.wav naam do aur plan mein "music": "custom-bed.wav" add karo. File names music.wav and sfx.wav local synthesis ke liye reserved hain.

Samples folder mein original synthesized music aur effects ke alag WAV hain. Inhe regenerate karne ke liye example plan aur sound command use karo. Real voice, stock search, AI generation aur advanced animation IDE agent aur available tools sambhalte hain. Local helper sirf still-photo editing, sound aur measurement karta hai. Sample audio mein narration nahi hai.
