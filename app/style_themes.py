"""Multi-style visual themes, background renderers, and caption presets for 9:16 Shorts."""

from __future__ import annotations

import json
import re
from typing import Any

STYLE_THEMES: dict[str, dict[str, Any]] = {
    "inside-out": {
        "id": "inside-out",
        "name": "Inside Out Classic",
        "tagline": "Warm cream & cobalt flat 2D explainer with X-ray shock cuts",
        "music": "bed",
        "caption_style": "outlined",
        "bg_style": "inside-out",
        "palette": {
            "skin": "#E8B89A", "pink": "#E57A8A", "red": "#D62839", "cyan": "#4FD1E8", "yellow": "#FFD43B",
            "bg": "#F4F1EA", "pinkLight": "#F29AA7", "pinkDark": "#C9566E", "skinShade": "#D49C7E",
            "navy": "#0E1A2B", "xnavy": "#0B2238", "hair": "#3B2A20", "hairHi": "#5A4030",
            "shirt": "#3A7BD5", "shirtShade": "#2F67BE", "pants": "#1F2A44", "pantsShade": "#18213A",
            "ink": "#1A1A1E", "mouth": "#6B2A2A", "gum": "#F7F4EE", "gumEdge": "#C9C2B5", "white": "#FFFFFF",
            "stomachBg": "#B83A55", "stomachBgDark": "#A3304A", "stomachFold": "#D4637C",
            "floor": "#E4DCCB", "sky": "#BFE3F2", "leaf": "#5BAE6A", "pot": "#C8734A", "watch": "#1E2A44",
        },
    },
    "neon-cyber": {
        "id": "neon-cyber",
        "name": "Neon Cyber Matrix",
        "tagline": "Dark cyberpunk obsidian with laser cyan grid, HUD frames & glow pills",
        "music": "tension",
        "caption_style": "neon_pill",
        "bg_style": "neon-cyber",
        "palette": {
            "skin": "#E2B296", "pink": "#EC4899", "red": "#FF3366", "cyan": "#22D3EE", "yellow": "#A3E635",
            "bg": "#090E1C", "pinkLight": "#F472B6", "pinkDark": "#BE185D", "skinShade": "#C68F74",
            "navy": "#050811", "xnavy": "#0F172A", "hair": "#1E1B4B", "hairHi": "#4338CA",
            "shirt": "#6366F1", "shirtShade": "#4F46E5", "pants": "#0F172A", "pantsShade": "#020617",
            "ink": "#090D16", "mouth": "#881337", "gum": "#1E293B", "gumEdge": "#334155", "white": "#F8FAFC",
            "stomachBg": "#312E81", "stomachBgDark": "#1E1B4B", "stomachFold": "#4F46E5",
            "floor": "#111827", "sky": "#0F172A", "leaf": "#10B981", "pot": "#6366F1", "watch": "#1E293B",
        },
    },
    "noir-dossier": {
        "id": "noir-dossier",
        "name": "Night File Dossier",
        "tagline": "Investigative dark spotlight, crimson evidence stamps & film atmosphere",
        "music": "tension",
        "caption_style": "dossier_strip",
        "bg_style": "noir-dossier",
        "palette": {
            "skin": "#DDB399", "pink": "#FB7185", "red": "#E11D48", "cyan": "#FBBF24", "yellow": "#FDE047",
            "bg": "#141419", "pinkLight": "#FDA4AF", "pinkDark": "#BE123C", "skinShade": "#BE8F75",
            "navy": "#0B0B0F", "xnavy": "#1C1917", "hair": "#1C1917", "hairHi": "#44403C",
            "shirt": "#DC2626", "shirtShade": "#991B1B", "pants": "#18181B", "pantsShade": "#09090B",
            "ink": "#09090D", "mouth": "#7F1D1D", "gum": "#27272A", "gumEdge": "#3F3F46", "white": "#FAFAFA",
            "stomachBg": "#7F1D1D", "stomachBgDark": "#450A0A", "stomachFold": "#B91C1C",
            "floor": "#1F1F27", "sky": "#18181B", "leaf": "#CA8A04", "pot": "#78716C", "watch": "#27272A",
        },
    },
    "paper-atlas": {
        "id": "paper-atlas",
        "name": "Paper Atlas Editorial",
        "tagline": "Aged parchment texture, deep crimson accents, gold badges & torn paper captions",
        "music": "bed",
        "caption_style": "paper_strip",
        "bg_style": "paper-atlas",
        "palette": {
            "skin": "#E6B89C", "pink": "#E07A5F", "red": "#B91C1C", "cyan": "#2A9D8F", "yellow": "#E9C46A",
            "bg": "#F3E8CE", "pinkLight": "#F4A261", "pinkDark": "#9A3412", "skinShade": "#CE9B7E",
            "navy": "#1D2D44", "xnavy": "#2B3A4A", "hair": "#3D2B1F", "hairHi": "#5C4033",
            "shirt": "#2A9D8F", "shirtShade": "#1F7A6E", "pants": "#264653", "pantsShade": "#1D3557",
            "ink": "#2B2118", "mouth": "#7F1D1D", "gum": "#FAF3E0", "gumEdge": "#D4C5A1", "white": "#FFFDF7",
            "stomachBg": "#9B2226", "stomachBgDark": "#780000", "stomachFold": "#CA6702",
            "floor": "#E6D5B0", "sky": "#D8E2DC", "leaf": "#588157", "pot": "#BC6C25", "watch": "#3D2B1F",
        },
    },
    "chalk-sketch": {
        "id": "chalk-sketch",
        "name": "Chalkboard Explainer",
        "tagline": "Classroom slate green board, chalk dashed grids & warm golden callouts",
        "music": "bed",
        "caption_style": "chalk_bar",
        "bg_style": "chalk-sketch",
        "palette": {
            "skin": "#EAC0A2", "pink": "#F472B6", "red": "#F87171", "cyan": "#5EEAD4", "yellow": "#FACC15",
            "bg": "#142720", "pinkLight": "#F9A8D4", "pinkDark": "#DB2777", "skinShade": "#CFA082",
            "navy": "#0C1914", "xnavy": "#1B342A", "hair": "#292524", "hairHi": "#57534E",
            "shirt": "#38BDF8", "shirtShade": "#0284C7", "pants": "#1E293B", "pantsShade": "#0F172A",
            "ink": "#0D1B16", "mouth": "#991B1B", "gum": "#1E3A2F", "gumEdge": "#335C4C", "white": "#FFFFFF",
            "stomachBg": "#0F766E", "stomachBgDark": "#115E59", "stomachFold": "#14B8A6",
            "floor": "#1C352B", "sky": "#1A3027", "leaf": "#4ADE80", "pot": "#FB923C", "watch": "#0F221B",
        },
    },
    "pastel-studio": {
        "id": "pastel-studio",
        "name": "Pastel Neo-Brutalist",
        "tagline": "Lavender & sunny yellow bold ink cards matching Coder Pavan Studio",
        "music": "bed",
        "caption_style": "pastel_pill",
        "bg_style": "pastel-studio",
        "palette": {
            "skin": "#EAB89B", "pink": "#F472B6", "red": "#EF4444", "cyan": "#6EE7B7", "yellow": "#FCEE54",
            "bg": "#EDE9FE", "pinkLight": "#F5D0FE", "pinkDark": "#DB2777", "skinShade": "#D39D80",
            "navy": "#18181B", "xnavy": "#27272A", "hair": "#27272A", "hairHi": "#52525B",
            "shirt": "#8B5CF6", "shirtShade": "#7C3AED", "pants": "#18181B", "pantsShade": "#09090B",
            "ink": "#18181B", "mouth": "#7F1D1D", "gum": "#FFFFFF", "gumEdge": "#D4D4D8", "white": "#FFFFFF",
            "stomachBg": "#7C3AED", "stomachBgDark": "#5B21B6", "stomachFold": "#A78BFA",
            "floor": "#FEF9C3", "sky": "#BBF7D0", "leaf": "#22C55E", "pot": "#F59E0B", "watch": "#18181B",
        },
    },
}

ROTATION_ORDER: list[str] = [
    "inside-out",
    "neon-cyber",
    "paper-atlas",
    "noir-dossier",
    "chalk-sketch",
    "pastel-studio",
]


def list_styles() -> list[dict[str, str]]:
    """Return selectable style options including auto_mix."""
    items = [
        {
            "id": "auto_mix",
            "name": "Auto-Rotate All 6 Styles (Recommended)",
            "tagline": "Har video automatically alag style & look mein banega",
        }
    ]
    for sid in ROTATION_ORDER:
        t = STYLE_THEMES[sid]
        items.append({"id": sid, "name": t["name"], "tagline": t["tagline"]})
    return items


def resolve_style_for_video(requested_style: str | None, video_id: int, last_style: str = "") -> str:
    """Resolve concrete theme ID; rotates smoothly when 'auto_mix' is selected."""
    req = (requested_style or "auto_mix").strip().lower()
    if req in STYLE_THEMES:
        return req
    if last_style in ROTATION_ORDER:
        idx = (ROTATION_ORDER.index(last_style) + 1) % len(ROTATION_ORDER)
        return ROTATION_ORDER[idx]
    return ROTATION_ORDER[(max(1, video_id) - 1) % len(ROTATION_ORDER)]


def get_theme(style_id: str) -> dict[str, Any]:
    return STYLE_THEMES.get(style_id, STYLE_THEMES["inside-out"])


def patch_lib_js_palette(lib_text: str, style_id: str) -> str:
    """Replace the `export const C = { ... };` block in lib.js with the theme's palette."""
    theme = get_theme(style_id)
    pal_json = json.dumps(theme["palette"], indent=2)
    return re.sub(
        r"export const C = \{[\s\S]*?\};",
        f"export const C = {pal_json};",
        lib_text,
        count=1,
    )


def build_themed_draw_bg_js(style_id: str) -> str:
    """Return theme-aware drawBg(bg, t) JS function body for shots.js."""
    return f"""
const THEME_BG_MODE = {json.dumps(style_id)};
function drawBg(bg, t) {{
  if (THEME_BG_MODE === 'neon-cyber') {{
    ctx.fillStyle = C.bg; ctx.fillRect(-300, -300, W + 600, H + 600);
    ctx.save();
    ctx.strokeStyle = C.cyan; ctx.globalAlpha = 0.11; ctx.lineWidth = 2;
    for (let x = 0; x <= W; x += 90) {{ ctx.beginPath(); ctx.moveTo(x, -300); ctx.lineTo(x, H + 300); ctx.stroke(); }}
    for (let y = 0; y <= H; y += 90) {{ ctx.beginPath(); ctx.moveTo(-300, y); ctx.lineTo(W + 300, y); ctx.stroke(); }}
    const sy = ((t * 520) % (H + 400)) - 200;
    ctx.globalAlpha = 0.14; ctx.fillStyle = C.pink; ctx.fillRect(-300, sy, W + 600, 38);
    ctx.globalAlpha = 0.35; ctx.fillStyle = C.cyan; ctx.fillRect(-300, sy + 34, W + 600, 4);
    ctx.globalAlpha = 0.7; ctx.strokeStyle = C.yellow; ctx.lineWidth = 8;
    ctx.strokeRect(42, 120, W - 84, H - 280);
    ctx.restore();
    return;
  }}
  if (THEME_BG_MODE === 'noir-dossier') {{
    ctx.fillStyle = C.bg; ctx.fillRect(-300, -300, W + 600, H + 600);
    ctx.save();
    const g = ctx.createRadialGradient(540 + Math.sin(t * 0.7) * 60, 560, 40, 540, 740, 820);
    g.addColorStop(0, 'rgba(225, 29, 72, 0.22)');
    g.addColorStop(0.5, 'rgba(251, 191, 36, 0.08)');
    g.addColorStop(1, 'rgba(0, 0, 0, 0.45)');
    ctx.fillStyle = g; ctx.fillRect(-300, -300, W + 600, H + 600);
    ctx.strokeStyle = '#ffffff'; ctx.globalAlpha = 0.05; ctx.lineWidth = 2;
    for (let y = 0; y < H; y += 22) {{ ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }}
    ctx.restore();
    return;
  }}
  if (THEME_BG_MODE === 'paper-atlas') {{
    ctx.fillStyle = C.bg; ctx.fillRect(-300, -300, W + 600, H + 600);
    ctx.save();
    ctx.strokeStyle = '#C9B38C'; ctx.globalAlpha = 0.32; ctx.lineWidth = 2;
    for (let x = 60; x < W; x += 120) {{ ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke(); }}
    for (let y = 80; y < H; y += 120) {{ ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke(); }}
    ctx.globalAlpha = 0.75; ctx.strokeStyle = '#8B5E34'; ctx.lineWidth = 10;
    ctx.strokeRect(36, 90, W - 72, H - 220);
    ctx.restore();
    return;
  }}
  if (THEME_BG_MODE === 'chalk-sketch') {{
    ctx.fillStyle = C.bg; ctx.fillRect(-300, -300, W + 600, H + 600);
    ctx.save();
    ctx.setLineDash([12, 16]); ctx.strokeStyle = 'rgba(255,255,255,0.13)'; ctx.lineWidth = 3;
    for (let x = 90; x < W; x += 180) {{ ctx.beginPath(); ctx.moveTo(x, 80); ctx.lineTo(x, H - 140); ctx.stroke(); }}
    for (let y = 160; y < H - 160; y += 180) {{ ctx.beginPath(); ctx.moveTo(60, y); ctx.lineTo(W - 60, y); ctx.stroke(); }}
    ctx.setLineDash([]); ctx.strokeStyle = 'rgba(250,204,21,0.55)'; ctx.lineWidth = 6;
    ctx.strokeRect(40, 100, W - 80, H - 240);
    ctx.restore();
    return;
  }}
  if (THEME_BG_MODE === 'pastel-studio') {{
    ctx.fillStyle = C.bg; ctx.fillRect(-300, -300, W + 600, H + 600);
    ctx.save();
    ctx.fillStyle = '#FEF9C3'; ctx.fillRect(0, 1420, W, 600);
    ctx.strokeStyle = C.ink; ctx.lineWidth = 8;
    ctx.beginPath(); ctx.moveTo(0, 1420); ctx.lineTo(W, 1420); ctx.stroke();
    ctx.fillStyle = '#FFFFFF'; ctx.beginPath(); ctx.roundRect(42, 106, W - 84, 1280, 44); ctx.fill();
    ctx.lineWidth = 10; ctx.strokeStyle = C.ink; ctx.stroke();
    ctx.restore();
    return;
  }}
  if (bg === 'xray') K.xray(t);
  else if (bg === 'room') K.room();
  else {{ ctx.fillStyle = C.bg; ctx.fillRect(-300, -300, W + 600, H + 600); }}
}}
""".strip()


def build_themed_draw_caption_js(style_id: str, enabled: bool = False) -> str:
    """Return theme-styled drawCaption(t) function (no-op when subtitles are disabled)."""
    if not enabled:
        return "export function drawCaption(t) {\n  // Subtitles disabled by studio settings\n}\n"
    cap_style = get_theme(style_id)["caption_style"]
    return f"""
const CAP_STYLE = {json.dumps(cap_style)};
export function drawCaption(t) {{
  const c = caps.find((c) => t >= c.s && t < c.e); if (!c) return;
  const lt = t - c.s, size = CAP.size;
  ctx.font = `900 ${{size}}px Inter`; ctx.letterSpacing = '-2px';
  const sp = size * 0.26;
  c.words.forEach((w) => (w.w = ctx.measureText(w.txt).width));
  const width = (ws) => ws.reduce((a, w) => a + w.w, 0) + sp * (ws.length - 1);
  let lines = [c.words];
  if (width(c.words) > CAP.maxW && c.words.length > 1) {{
    let best = null;
    for (let i = 1; i < c.words.length; i++) {{
      const a = c.words.slice(0, i), b = c.words.slice(i), m = Math.max(width(a), width(b));
      if (!best || m < best.m) best = {{ m, l: [a, b] }};
    }}
    lines = best.l;
  }}
  const maxLineW = Math.max(...lines.map(width));
  const fit = Math.min(1, CAP.maxW / maxLineW);
  const sc = (lt < 0.2 ? lerp(0.65, 1, eob(seg(lt, 0, 0.2))) : 1) * fit;
  ctx.save(); ctx.translate(540, CAP.y); ctx.scale(sc, sc);
  ctx.textBaseline = 'middle'; ctx.textAlign = 'left'; ctx.lineJoin = 'round';
  const lh = size, y0 = -(lines.length - 1) * lh / 2;

  if (CAP_STYLE === 'neon_pill' || CAP_STYLE === 'dossier_strip' || CAP_STYLE === 'paper_strip' || CAP_STYLE === 'pastel_pill') {{
    const boxW = maxLineW + 110;
    const boxH = lines.length * lh + 64;
    ctx.beginPath(); ctx.roundRect(-boxW / 2, -boxH / 2, boxW, boxH, CAP_STYLE === 'paper_strip' ? 20 : 38);
    if (CAP_STYLE === 'paper_strip') {{
      ctx.fillStyle = '#FFFDF7'; ctx.fill();
      ctx.lineWidth = 10; ctx.strokeStyle = '#2B2118'; ctx.stroke();
    }} else if (CAP_STYLE === 'pastel_pill') {{
      ctx.fillStyle = '#18181B'; ctx.fill();
      ctx.lineWidth = 10; ctx.strokeStyle = '#FCEE54'; ctx.stroke();
    }} else if (CAP_STYLE === 'dossier_strip') {{
      ctx.fillStyle = 'rgba(11, 11, 15, 0.92)'; ctx.fill();
      ctx.lineWidth = 8; ctx.strokeStyle = '#E11D48'; ctx.stroke();
    }} else {{
      ctx.fillStyle = 'rgba(5, 8, 17, 0.9)'; ctx.fill();
      ctx.lineWidth = 8; ctx.strokeStyle = '#22D3EE'; ctx.stroke();
    }}
  }}

  lines.forEach((ln, li) => {{
    let x = -width(ln) / 2; const y = y0 + li * lh;
    for (const w of ln) {{
      if (CAP_STYLE === 'paper_strip') {{
        ctx.fillStyle = w.hi ? '#B91C1C' : '#2B2118';
        ctx.fillText(w.txt, x, y);
      }} else if (CAP_STYLE === 'neon_pill') {{
        ctx.fillStyle = w.hi ? '#A3E635' : '#F8FAFC';
        ctx.fillText(w.txt, x, y);
      }} else if (CAP_STYLE === 'dossier_strip') {{
        ctx.fillStyle = w.hi ? '#FDE047' : '#FAFAFA';
        ctx.fillText(w.txt, x, y);
      }} else if (CAP_STYLE === 'pastel_pill') {{
        ctx.fillStyle = w.hi ? '#FCEE54' : '#FFFFFF';
        ctx.fillText(w.txt, x, y);
      }} else {{
        ctx.lineWidth = 30; ctx.strokeStyle = '#111827';
        ctx.strokeText(w.txt, x, y + 10); ctx.strokeText(w.txt, x, y);
        ctx.fillStyle = w.hi ? C.yellow : C.white;
        ctx.fillText(w.txt, x, y);
      }}
      x += w.w + sp;
    }}
  }});
  ctx.letterSpacing = '0px'; ctx.restore();
}}
""".strip()
