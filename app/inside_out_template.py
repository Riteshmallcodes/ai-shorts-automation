"""Deterministic data-driven motion-graphics kit & 13 script-matched 9:16 UI scenes."""

EXTRA_KIT_JS = r"""
// ═════════════════════════ INTERACTIVE UI & MOTION COMPONENTS ═════════════════════════
function _eob(t) {
  const c1 = 1.70158, c3 = c1 + 1;
  return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2);
}
function _seg(t, a, b) {
  return clamp((t - a) / ((b - a) || 1e-6));
}

export function mouseCursor(x, y, clickP = 0) {
  ctx.save();
  ctx.translate(x, y);
  if (clickP > 0 && clickP < 1) {
    ctx.beginPath();
    ctx.arc(0, 0, 14 + clickP * 54, 0, TAU);
    ctx.strokeStyle = C.yellow;
    ctx.globalAlpha = 1 - clickP;
    ctx.lineWidth = 6;
    ctx.stroke();
    ctx.globalAlpha = 1;
  }
  const sc = clickP > 0 && clickP < 0.35 ? 0.85 : 1;
  ctx.scale(sc, sc);
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.lineTo(0, 56);
  ctx.lineTo(15, 42);
  ctx.lineTo(28, 66);
  ctx.lineTo(39, 60);
  ctx.lineTo(25, 36);
  ctx.lineTo(44, 34);
  ctx.closePath();
  ctx.fillStyle = C.white;
  ctx.fill();
  ctx.lineWidth = 5;
  ctx.strokeStyle = C.ink;
  ctx.lineJoin = 'round';
  ctx.stroke();
  ctx.restore();
}

export function codeCard(x, y, s = 1, title = 'app.js', lines = [], danger = false, lt = 9) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  rr(-340 + 12, -220 + 14, 680, 440, 28); ctx.fillStyle = 'rgba(0,0,0,0.32)'; ctx.fill();
  rr(-340, -220, 680, 440, 28); ctx.fillStyle = C.navy; ctx.fill();
  ctx.lineWidth = 10; ctx.strokeStyle = danger ? C.red : C.ink; ctx.stroke();
  rr(-340, -220, 680, 68, [28, 28, 0, 0]); ctx.fillStyle = danger ? C.red : C.watch; ctx.fill();
  circle(-290, -186, 13, C.red); circle(-250, -186, 13, C.yellow); circle(-210, -186, 13, C.cyan);
  ctx.font = '800 28px Inter'; ctx.fillStyle = C.white; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(String(title).slice(0, 30), 20, -186);
  ctx.textAlign = 'left'; ctx.font = '800 30px Inter';
  lines.slice(0, 3).forEach((ln, i) => {
    const prog = clamp((lt - i * 0.25) / 0.55);
    const full = String(ln.txt || '').slice(0, 30);
    const vis = full.slice(0, Math.max(1, Math.floor(full.length * prog)));
    const ly = -96 + i * 78;
    if (ln.hi && prog > 0.3) { rr(-306, ly - 28, 612, 56, 12); ctx.fillStyle = ln.hi; ctx.fill(); }
    ctx.fillStyle = ln.col || C.white;
    ctx.fillText(vis + (prog < 1 && prog > 0 ? '|' : ''), -286, ly);
  });
  ctx.restore();
}

export function browserWindow(cx, cy, w, h, urlText, headline, lines = [], lt = 1, danger = false) {
  ctx.save(); ctx.translate(cx, cy);
  const pop = _eob(_seg(lt, 0, 0.3));
  ctx.scale(lerp(0.9, 1, pop), lerp(0.9, 1, pop));

  rr(-w / 2 + 14, -h / 2 + 16, w, h, 32); ctx.fillStyle = C.ink; ctx.fill();
  rr(-w / 2, -h / 2, w, h, 32); ctx.fillStyle = C.white; ctx.fill();
  ctx.lineWidth = 10; ctx.strokeStyle = danger ? C.red : C.ink; ctx.stroke();

  // Top chrome bar
  rr(-w / 2, -h / 2, w, 92, [32, 32, 0, 0]); ctx.fillStyle = C.watch; ctx.fill();
  circle(-w / 2 + 46, -h / 2 + 46, 12, C.red);
  circle(-w / 2 + 84, -h / 2 + 46, 12, C.yellow);
  circle(-w / 2 + 122, -h / 2 + 46, 12, C.cyan);

  // Address bar with live typing URL
  rr(-w / 2 + 164, -h / 2 + 20, w - 200, 52, 26); ctx.fillStyle = C.navy; ctx.fill();
  const cleanUrl = String(urlText || 'https://v0.dev').slice(0, 34);
  const typedLen = Math.max(1, Math.floor(cleanUrl.length * clamp(lt / 0.85)));
  const shownUrl = cleanUrl.slice(0, typedLen) + (lt < 0.9 ? '|' : '');
  ctx.font = '700 26px Inter'; ctx.fillStyle = C.cyan; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
  ctx.fillText(shownUrl, -w / 2 + 190, -h / 2 + 46);

  // Page body preview
  const bodyY = -h / 2 + 135;
  ctx.fillStyle = C.ink; ctx.textAlign = 'center'; ctx.font = '900 42px Inter';
  ctx.fillText(String(headline || 'LIVE PAGE').slice(0, 26), 0, bodyY + 34);

  (lines || []).slice(0, 3).forEach((txt, idx) => {
    const p = _eob(_seg(lt, 0.25 + idx * 0.18, 0.6 + idx * 0.18));
    if (p <= 0) return;
    ctx.save();
    ctx.translate(0, bodyY + 122 + idx * 92);
    ctx.scale(p, p);
    rr(-w / 2 + 48, -32, w - 96, 68, 18);
    ctx.fillStyle = idx === 0 ? C.yellow : C.bg; ctx.fill();
    ctx.lineWidth = 5; ctx.strokeStyle = C.ink; ctx.stroke();
    ctx.font = '800 28px Inter'; ctx.fillStyle = C.ink; ctx.textAlign = 'center';
    ctx.fillText(String(txt).slice(0, 32), 0, 2);
    ctx.restore();
  });

  if (lt > 0.55) {
    mouseCursor(lerp(180, 60, clamp((lt - 0.55) / 0.45)), bodyY + 124, _seg(lt, 1.0, 1.35));
  }
  ctx.restore();
}

export function aiPromptUI(cx, cy, w, h, title, promptLines = [], lt = 1) {
  ctx.save(); ctx.translate(cx, cy);
  rr(-w / 2 + 14, -h / 2 + 16, w, h, 32); ctx.fillStyle = C.ink; ctx.fill();
  rr(-w / 2, -h / 2, w, h, 32); ctx.fillStyle = C.navy; ctx.fill();
  ctx.lineWidth = 10; ctx.strokeStyle = C.cyan; ctx.stroke();

  pill('AI PROMPT STUDIO', -w / 2 + 210, -h / 2 + 52, 26, C.yellow, C.ink, 1);
  ctx.font = '700 26px Inter'; ctx.fillStyle = C.cyan; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
  ctx.fillText(String(title || 'v0 / AI').slice(0, 22), w / 2 - 36, -h / 2 + 52);

  // Inner prompt textarea
  rr(-w / 2 + 38, -h / 2 + 104, w - 76, h - 220, 22);
  ctx.fillStyle = C.xnavy; ctx.fill();
  ctx.lineWidth = 4; ctx.strokeStyle = C.shirt; ctx.stroke();

  ctx.textAlign = 'left'; ctx.font = '800 32px Inter';
  (promptLines || []).slice(0, 3).forEach((ln, idx) => {
    const p = clamp((lt - idx * 0.35) / 0.65);
    const str = String(ln || '').slice(0, 30);
    const vis = str.slice(0, Math.floor(str.length * p));
    ctx.fillStyle = idx === 0 ? C.yellow : C.white;
    ctx.fillText(vis + (p > 0 && p < 1 ? '|' : ''), -w / 2 + 66, -h / 2 + 162 + idx * 66);
  });

  // Glowing Generate button at bottom right
  const clicked = lt > 1.3;
  rr(w / 2 - 310, h / 2 - 90, 270, 60, 30);
  ctx.fillStyle = clicked ? C.cyan : C.yellow; ctx.fill();
  ctx.font = '900 28px Inter'; ctx.fillStyle = C.ink; ctx.textAlign = 'center';
  ctx.fillText(clicked ? 'GENERATING...' : 'GENERATE AI', w / 2 - 175, h / 2 - 58);

  const curX = lerp(-40, w / 2 - 150, clamp(lt / 1.1));
  const curY = lerp(40, h / 2 - 50, clamp(lt / 1.1));
  mouseCursor(curX, curY, _seg(lt, 1.25, 1.65));
  ctx.restore();
}

export function websiteMockup(cx, cy, w, h, siteTitle, cards = [], lt = 1) {
  ctx.save(); ctx.translate(cx, cy);
  rr(-w / 2 + 14, -h / 2 + 16, w, h, 32); ctx.fillStyle = C.ink; ctx.fill();
  rr(-w / 2, -h / 2, w, h, 32); ctx.fillStyle = C.white; ctx.fill();
  ctx.lineWidth = 10; ctx.strokeStyle = C.ink; ctx.stroke();

  // Navbar animating in
  const navP = _eob(_seg(lt, 0, 0.3));
  ctx.save(); ctx.globalAlpha = clamp(navP * 2);
  rr(-w / 2 + 24, -h / 2 + 24, w - 48, 66, 18); ctx.fillStyle = C.navy; ctx.fill();
  ctx.font = '900 26px Inter'; ctx.fillStyle = C.yellow; ctx.textAlign = 'left'; ctx.textBaseline = 'middle';
  ctx.fillText(String(siteTitle || 'MY SITE').slice(0, 18).toUpperCase(), -w / 2 + 48, -h / 2 + 57);
  rr(w / 2 - 180, -h / 2 + 37, 130, 40, 20); ctx.fillStyle = C.cyan; ctx.fill();
  ctx.font = '800 20px Inter'; ctx.fillStyle = C.ink; ctx.textAlign = 'center';
  ctx.fillText('LIVE', w / 2 - 115, -h / 2 + 58);
  ctx.restore();

  // Hero block
  const heroP = _eob(_seg(lt, 0.15, 0.5));
  ctx.save(); ctx.translate(0, -h / 2 + 200); ctx.scale(heroP, heroP);
  rr(-w / 2 + 28, -86, w - 56, 174, 24); ctx.fillStyle = C.shirt; ctx.fill();
  ctx.lineWidth = 6; ctx.strokeStyle = C.ink; ctx.stroke();
  ctx.font = '900 36px Inter'; ctx.fillStyle = C.white; ctx.textAlign = 'center';
  ctx.fillText(String(cards[0] || 'AI BUILT HERO').slice(0, 26), 0, -24);
  rr(-130, 18, 260, 48, 24); ctx.fillStyle = C.yellow; ctx.fill();
  ctx.font = '900 24px Inter'; ctx.fillStyle = C.ink;
  ctx.fillText('GET STARTED', 0, 43);
  ctx.restore();

  // 2 Feature Cards popping in side-by-side
  const cols = [-w / 4 + 8, w / 4 - 8];
  cols.forEach((bx, idx) => {
    const cp = _eob(_seg(lt, 0.45 + idx * 0.2, 0.8 + idx * 0.2));
    if (cp <= 0) return;
    ctx.save(); ctx.translate(bx, h / 2 - 120); ctx.scale(cp, cp);
    rr(-w / 4 + 28, -76, w / 2 - 56, 152, 20); ctx.fillStyle = idx === 0 ? C.bg : C.yellow; ctx.fill();
    ctx.lineWidth = 6; ctx.strokeStyle = C.ink; ctx.stroke();
    ctx.font = '800 24px Inter'; ctx.fillStyle = C.ink; ctx.textAlign = 'center';
    ctx.fillText(String(cards[idx + 1] || (idx === 0 ? 'FAST UI' : 'FREE HOST')).slice(0, 18), 0, 0);
    ctx.restore();
  });
  ctx.restore();
}

export function chatEditUI(cx, cy, w, h, title, lines = [], lt = 1) {
  ctx.save(); ctx.translate(cx, cy);
  rr(-w / 2 + 14, -h / 2 + 16, w, h, 32); ctx.fillStyle = C.ink; ctx.fill();
  rr(-w / 2, -h / 2, w, h, 32); ctx.fillStyle = C.navy; ctx.fill();
  ctx.lineWidth = 10; ctx.strokeStyle = C.ink; ctx.stroke();

  rr(-w / 2, -h / 2, w, 74, [32, 32, 0, 0]); ctx.fillStyle = C.watch; ctx.fill();
  ctx.font = '900 28px Inter'; ctx.fillStyle = C.yellow; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(String(title || 'AI EDITOR CHAT').slice(0, 26), 0, -h / 2 + 38);

  const msgs = [
    { txt: String(lines[0] || 'Change theme & add section').slice(0, 29), fromUser: true, at: 0.1 },
    { txt: String(lines[1] || 'AI: Updating layout live...').slice(0, 29), fromUser: false, at: 0.55 },
    { txt: String(lines[2] || 'Done! Ready to publish!').slice(0, 29), fromUser: false, at: 1.05 },
  ];
  msgs.forEach((m, idx) => {
    const p = _eob(_seg(lt, m.at, m.at + 0.3));
    if (p <= 0) return;
    ctx.save();
    const my = -h / 2 + 150 + idx * 124;
    const mx = m.fromUser ? 60 : -60;
    ctx.translate(mx, my); ctx.scale(p, p);
    rr(-w / 2 + 95, -42, w - 190, 84, 24);
    ctx.fillStyle = m.fromUser ? C.shirt : (idx === 2 ? C.yellow : C.white);
    ctx.fill();
    ctx.lineWidth = 5; ctx.strokeStyle = C.ink; ctx.stroke();
    ctx.font = '800 25px Inter';
    ctx.fillStyle = m.fromUser ? C.white : C.ink;
    ctx.textAlign = 'center';
    ctx.fillText(m.txt, 0, 2);
    ctx.restore();
  });
  ctx.restore();
}

export function deployPublishUI(cx, cy, w, h, urlTitle, lines = [], lt = 1) {
  ctx.save(); ctx.translate(cx, cy);
  rr(-w / 2 + 14, -h / 2 + 16, w, h, 32); ctx.fillStyle = C.ink; ctx.fill();
  rr(-w / 2, -h / 2, w, h, 32); ctx.fillStyle = C.white; ctx.fill();
  ctx.lineWidth = 10; ctx.strokeStyle = C.ink; ctx.stroke();

  const published = lt > 0.95;
  rr(-w / 2, -h / 2, w, 84, [32, 32, 0, 0]);
  ctx.fillStyle = published ? C.leaf : C.watch; ctx.fill();
  ctx.font = '900 30px Inter'; ctx.fillStyle = C.white; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(published ? 'LIVE & DEPLOYED!' : 'READY TO PUBLISH', 0, -h / 2 + 42);

  // Domain bar
  rr(-w / 2 + 42, -h / 2 + 124, w - 84, 72, 18);
  ctx.fillStyle = C.navy; ctx.fill();
  ctx.font = '800 26px Inter'; ctx.fillStyle = published ? C.cyan : C.yellow;
  ctx.fillText(String(urlTitle || 'https://my-site.vercel.app').slice(0, 32), 0, -h / 2 + 160);

  // Publish button
  rr(-190, 24, 380, 92, 46);
  ctx.fillStyle = published ? C.cyan : C.yellow; ctx.fill();
  ctx.lineWidth = 8; ctx.strokeStyle = C.ink; ctx.stroke();
  ctx.font = '900 36px Inter'; ctx.fillStyle = C.ink;
  ctx.fillText(published ? 'PUBLISHED ✓' : 'PUBLISH LIVE', 0, 72);

  if (published && lines[0]) {
    pill(String(lines[0]).slice(0, 26), 0, h / 2 - 48, 30, C.ink, C.yellow, _eob(_seg(lt, 0.95, 1.3)));
  }

  const cxPos = lerp(220, 40, clamp(lt / 0.85));
  const cyPos = lerp(-40, 76, clamp(lt / 0.85));
  mouseCursor(cxPos, cyPos, _seg(lt, 0.88, 1.3));
  ctx.restore();
}

export function dbTableUI(cx, cy, w, h, title, lines = [], danger = true, lt = 1) {
  ctx.save(); ctx.translate(cx, cy);
  rr(-w / 2 + 14, -h / 2 + 16, w, h, 30); ctx.fillStyle = C.ink; ctx.fill();
  rr(-w / 2, -h / 2, w, h, 30); ctx.fillStyle = C.navy; ctx.fill();
  ctx.lineWidth = 10; ctx.strokeStyle = danger ? C.red : C.cyan; ctx.stroke();

  rr(-w / 2, -h / 2, w, 78, [30, 30, 0, 0]); ctx.fillStyle = danger ? C.red : C.shirt; ctx.fill();
  ctx.font = '900 30px Inter'; ctx.fillStyle = C.white; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillText(String(title || 'DATABASE TABLE').slice(0, 26), 0, -h / 2 + 40);

  (lines || []).slice(0, 3).forEach((rowTxt, idx) => {
    const ry = -h / 2 + 146 + idx * 104;
    const p = _eob(_seg(lt, idx * 0.2, 0.35 + idx * 0.2));
    if (p <= 0) return;
    ctx.save(); ctx.translate(0, ry); ctx.scale(p, p);
    rr(-w / 2 + 36, -34, w - 72, 68, 14);
    ctx.fillStyle = danger && idx === 1 ? C.red : C.xnavy; ctx.fill();
    ctx.lineWidth = 4; ctx.strokeStyle = danger ? C.pink : C.cyan; ctx.stroke();
    ctx.font = '800 26px Inter'; ctx.fillStyle = C.white; ctx.textAlign = 'left';
    ctx.fillText(`row_${idx + 1}: ${String(rowTxt).slice(0, 26)}`, -w / 2 + 58, 2);
    ctx.restore();
  });
  ctx.restore();
}

export function phone(x, y, s = 1, glow = 0, label = '') {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  rr(-110, -210, 220, 420, 34); ctx.fillStyle = C.ink; ctx.fill();
  rr(-92, -184, 184, 368, 22); ctx.fillStyle = glow > 0 ? C.xnavy : C.navy; ctx.fill();
  rr(-36, -198, 72, 12, 6); ctx.fillStyle = C.watch; ctx.fill();
  rr(-72, -140, 144, 240, 16); ctx.fillStyle = glow > 0.2 ? C.cyan : C.shirt; ctx.fill();
  ctx.beginPath(); ctx.moveTo(-22, -55); ctx.lineTo(-22, 15); ctx.lineTo(36, -20); ctx.closePath();
  ctx.fillStyle = C.white; ctx.fill();
  if (label) {
    ctx.font = '900 24px Inter'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillStyle = C.yellow; ctx.fillText(String(label).slice(0, 12), 0, 138);
  }
  ctx.restore();
}

export function server(x, y, s = 1, pulse = 0) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  rr(-120, -170, 240, 340, 24); ctx.fillStyle = C.watch; ctx.fill();
  ctx.lineWidth = 8; ctx.strokeStyle = C.ink; ctx.stroke();
  for (let i = 0; i < 3; i++) {
    const sy = -125 + i * 95;
    rr(-94, sy, 188, 70, 12); ctx.fillStyle = C.navy; ctx.fill();
    circle(-58, sy + 35, 11, pulse > 0.4 ? C.cyan : C.yellow);
    circle(-24, sy + 35, 11, i === 1 && pulse > 0.6 ? C.yellow : C.cyan);
    rr(14, sy + 27, 60, 16, 8); ctx.fillStyle = C.shirt; ctx.fill();
  }
  ctx.restore();
}

export function packet(x, y, s = 1, rot = 0) {
  ctx.save(); ctx.translate(x, y); ctx.rotate(rot); ctx.scale(s, s);
  rr(-52, -38, 104, 76, 16); ctx.fillStyle = C.cyan; ctx.fill();
  ctx.lineWidth = 6; ctx.strokeStyle = C.ink; ctx.stroke();
  ctx.beginPath(); ctx.moveTo(-14, -18); ctx.lineTo(-14, 18); ctx.lineTo(20, 0); ctx.closePath();
  ctx.fillStyle = C.ink; ctx.fill();
  ctx.restore();
}

export function padlock(x, y, s = 1, open = false) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  ctx.save();
  if (open) ctx.translate(0, -28);
  ctx.beginPath();
  if (open) ctx.arc(24, -44, 48, Math.PI, 0.1 * Math.PI);
  else ctx.arc(0, -40, 48, Math.PI, 0);
  ctx.lineWidth = 22; ctx.strokeStyle = open ? C.red : C.yellow; ctx.lineCap = 'round'; ctx.stroke();
  ctx.restore();
  rr(-76, -42, 152, 122, 22); ctx.fillStyle = open ? C.pink : C.cyan; ctx.fill();
  ctx.lineWidth = 10; ctx.strokeStyle = C.ink; ctx.stroke();
  circle(0, 14, 16, C.ink); rr(-7, 18, 14, 30, 6); ctx.fillStyle = C.ink; ctx.fill();
  ctx.restore();
}

export function shield(x, y, s = 1, pulse = 0, check = true) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s * (1 + pulse * 0.05), s * (1 + pulse * 0.05));
  ctx.beginPath(); ctx.moveTo(0, -145); ctx.lineTo(125, -95); ctx.quadraticCurveTo(122, 60, 0, 150);
  ctx.quadraticCurveTo(-122, 60, -125, -95); ctx.closePath();
  ctx.fillStyle = C.cyan; ctx.fill(); ctx.lineWidth = 10; ctx.strokeStyle = C.ink; ctx.stroke();
  if (check) line([[-44, 6], [-10, 42], [54, -36]], C.ink, 20);
  ctx.restore();
}

export function bolt(x, y, s = 1) {
  ctx.save(); ctx.translate(x, y); ctx.scale(s, s);
  ctx.beginPath();
  ctx.moveTo(18, -120); ctx.lineTo(-70, 12); ctx.lineTo(-6, 12);
  ctx.lineTo(-26, 120); ctx.lineTo(74, -18); ctx.lineTo(6, -18);
  ctx.closePath();
  ctx.fillStyle = C.yellow; ctx.fill(); ctx.lineWidth = 10; ctx.strokeStyle = C.ink; ctx.lineJoin = 'round'; ctx.stroke();
  ctx.restore();
}
"""

AUTO_SHOTS_JS = r"""// Auto-generated script-matched 9:16 interactive UI & motion-graphics shot renderer.
import { ctx, C, W, H, clamp, lerp, seg, eo, eio, eob, line, rr, bigText } from './core/lib.js';
import { L, T } from './core/timing.js';
import * as K from './core/kit.js';
import { STORYBOARD } from './storyboard.js';

function drawBg(bg, t) {
  if (bg === 'xray') K.xray(t);
  else if (bg === 'room') K.room();
  else { ctx.fillStyle = C.bg; ctx.fillRect(-300, -300, W + 600, H + 600); }
}

function styledLines(rawLines, danger) {
  return (rawLines || []).slice(0, 3).map((txt, idx) => ({
    txt,
    col: idx === 1 ? (danger ? C.ink : C.yellow) : idx === 2 && danger ? C.white : C.cyan,
    hi: idx === 1 && danger ? C.yellow : idx === 2 && danger ? C.red : null,
  }));
}

export function buildShots() {
  const S = [], CUES = [];
  const add = (o) => (S.push(o), o);
  const cue = (t, type, o = {}) => CUES.push({ t: +t.toFixed(3), type, ...o });
  const cut = (i) => (i === 0 ? 0 : L(i) - 0.08);

  const count = Math.min(T.lines.length, STORYBOARD.length);
  for (let i = 0; i < count; i++) {
    const sc = STORYBOARD[i];
    const st = cut(i);
    const nextAt = i + 1 < count ? cut(i + 1) : T.dur;
    const dur = Math.max(0.5, nextAt - st);
    const type = sc.scene_type || 'terminal_live';
    const bg = sc.bg || (i === 0 ? 'xray' : 'bg');

    if (type === 'hook_headline') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 780],
        zoom: 0.14,
        note: `hook: ${sc.big_word || 'RUKO!'}`,
        draw(lt, d, t) {
          drawBg('xray', t);
          const shake = lt < 0.35 ? Math.sin(lt * 90) * 12 * (1 - lt / 0.35) : 0;
          ctx.save(); ctx.translate(shake, 0);
          K.websiteMockup(540, 430, 880, 500, sc.card_title || 'AI WEBSITE', sc.card_lines || ['NO CODING', 'INSTANT DESIGN', 'FREE HOST'], lt);
          K.man({ x: 265, y: 1440, s: 1.25, arm: K.ARM.mouth, eyes: 'wide', mouth: 'o', brow: 1 });
          K.shockLines(265, 895, 165, clamp((lt - 0.2) * 4));
          if (lt > 0.04) bigText(sc.big_word || '60 SEC!', 740, 1020, 105 * eob(seg(lt, 0.04, 0.3)), C.yellow, -0.06);
          if (sc.badge) K.pill(sc.badge, 740, 1150, 36, sc.danger ? C.red : C.shirt, C.white, eob(seg(lt, 0.2, 0.5)));
          ctx.restore();
        },
      });
      cue(st + 0.04, 'slam', { gain: 0.8 });
      cue(st + 0.4, 'pop', { gain: 0.7 });
    } else if (type === 'browser_type') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 780],
        zoom: 0.09,
        note: `browser: ${sc.card_title}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          if (sc.badge) K.pill(sc.badge, 540, 290, 44, C.ink, C.yellow, eob(seg(lt, 0.04, 0.3)));
          K.browserWindow(540, 740, 900, 620, sc.card_title || 'https://v0.dev', sc.big_word || 'OPEN SITE', sc.card_lines, lt, sc.danger);
          if (sc.sub_badge) K.pill(sc.sub_badge, 540, 1180, 38, C.shirt, C.white, eob(seg(lt, 0.3, 0.6)));
        },
      });
      cue(st, 'whoosh');
      cue(st + 0.6, 'pop', { gain: 0.65 });
    } else if (type === 'ai_prompt_box') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 780],
        zoom: 0.09,
        note: `ai prompt: ${sc.card_title}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          if (sc.badge) K.pill(sc.badge, 540, 290, 44, C.ink, C.yellow, eob(seg(lt, 0.04, 0.3)));
          K.aiPromptUI(540, 740, 900, 560, sc.card_title || 'v0 AI Prompt', sc.card_lines, lt);
          if (sc.sub_badge) K.pill(sc.sub_badge, 540, 1160, 38, C.shirt, C.white, eob(seg(lt, 0.35, 0.65)));
        },
      });
      cue(st, 'whoosh');
      cue(st + 1.2, 'pop', { gain: 0.8 });
    } else if (type === 'website_build') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 780],
        zoom: 0.1,
        note: `website build: ${sc.card_title}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          if (sc.badge) K.pill(sc.badge, 540, 280, 46, C.ink, C.yellow, eob(seg(lt, 0.04, 0.3)));
          K.websiteMockup(540, 760, 900, 680, sc.card_title || 'PORTFOLIO SITE', sc.card_lines, lt);
          if (sc.sub_badge) K.pill(sc.sub_badge, 540, 1210, 38, C.shirt, C.white, eob(seg(lt, 0.4, 0.7)));
        },
      });
      cue(st, 'whoosh');
      cue(st + 0.45, 'pop', { gain: 0.75 });
    } else if (type === 'chat_edit') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 780],
        zoom: 0.08,
        note: `chat edit: ${sc.card_title}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          if (sc.badge) K.pill(sc.badge, 540, 290, 44, C.ink, C.yellow, eob(seg(lt, 0.04, 0.3)));
          K.chatEditUI(540, 760, 900, 600, sc.card_title || 'AI CHAT EDIT', sc.card_lines, lt);
          if (sc.sub_badge) K.pill(sc.sub_badge, 540, 1190, 38, C.shirt, C.white, eob(seg(lt, 0.4, 0.7)));
        },
      });
      cue(st, 'whoosh');
      cue(st + 0.6, 'pop', { gain: 0.7 });
    } else if (type === 'deploy_publish') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 780],
        zoom: 0.1,
        note: `publish: ${sc.card_title}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          if (sc.badge) K.pill(sc.badge, 540, 290, 46, C.ink, C.yellow, eob(seg(lt, 0.04, 0.3)));
          K.deployPublishUI(540, 750, 900, 580, sc.card_title || 'https://my-site.vercel.app', sc.card_lines, lt);
          if (sc.sub_badge) K.pill(sc.sub_badge, 540, 1180, 40, C.leaf || C.shirt, C.white, eob(seg(lt, 0.9, 1.25)));
        },
      });
      cue(st, 'whoosh');
      cue(st + 0.9, 'pop', { gain: 0.85 });
    } else if (type === 'devtools_inspect') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 780],
        zoom: 0.1,
        note: `devtools: ${sc.card_title}`,
        draw(lt, d, t) {
          drawBg('xray', t);
          const hit = sc.danger || lt > d * 0.4;
          if (sc.badge) K.pill(sc.badge, 540, 280, 44, hit ? C.red : C.ink, C.white, 1);
          K.codeCard(540, 660, 1.15, sc.card_title || 'INSPECT > CONSOLE', styledLines(sc.card_lines, hit), hit, lt);
          if (hit) K.warning(540, 1110, 0.82 * eob(seg(lt, 0.35, 0.65)));
        },
      });
      cue(st, 'whoosh');
      cue(st + 0.4, 'alarm', { dur: 0.8, gain: 0.55 });
    } else if (type === 'database_table') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 780],
        zoom: 0.08,
        note: `db table: ${sc.card_title}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          if (sc.badge) K.pill(sc.badge, 540, 290, 44, sc.danger ? C.red : C.ink, C.white, 1);
          K.dbTableUI(540, 680, 900, 520, sc.card_title || 'DATABASE', sc.card_lines, sc.danger, lt);
          K.padlock(540, 1100, 0.88, sc.danger);
        },
      });
      cue(st, 'whoosh');
      cue(st + 0.3, 'thud', { gain: 0.7 });
    } else if (type === 'network_packet') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 760],
        zoom: 0.08,
        note: `network: ${sc.left_label} -> ${sc.right_label}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          if (sc.badge) K.pill(sc.badge, 540, 290, 44, C.ink, C.yellow, 1);
          K.server(220, 730, 0.96, (Math.sin(lt * 8) + 1) * 0.5);
          K.phone(860, 730, 0.88, 0.85, '');
          line([[350, 730], [740, 730]], C.cyan, 10);
          for (let k = 0; k < 3; k++) {
            const u = (lt * 0.85 + k * 0.33) % 1;
            K.packet(lerp(360, 730, u), 730 + Math.sin(u * 6) * 26, 0.74, Math.sin(u * 6) * 0.12);
          }
          K.pill(sc.left_label || 'SERVER', 220, 460, 36, C.ink, C.yellow, 1);
          K.pill(sc.right_label || 'PHONE', 860, 460, 36, C.ink, C.white, 1);
          if (sc.sub_badge) K.pill(sc.sub_badge, 540, 1110, 40, C.shirt, C.white, eob(seg(lt, 0.15, 0.45)));
        },
      });
      cue(st, 'whoosh');
      cue(st + 0.15, 'slide', { dur: Math.max(0.5, dur - 0.3), gain: 0.5 });
    } else if (type === 'stat_counter') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 760],
        zoom: 0.1,
        note: `stat: ${sc.big_word}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          if (sc.badge) K.pill(sc.badge, 540, 320, 48, C.ink, C.yellow, eob(seg(lt, 0.04, 0.3)));
          bigText(sc.big_word || '₹0 FREE', 540, 560, 140 * eob(seg(lt, 0.08, 0.38)), sc.danger ? C.red : C.yellow, -0.02);
          (sc.card_lines || []).slice(0, 3).forEach((ln, idx) => {
            const p = eob(seg(lt, 0.25 + idx * 0.16, 0.55 + idx * 0.16));
            if (p > 0) K.pill(String(ln).slice(0, 28), 540, 820 + idx * 124, 38, idx === 0 ? C.shirt : C.ink, C.white, p);
          });
        },
      });
      cue(st, 'slam', { gain: 0.72 });
    } else if (type === 'split_vs') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 760],
        zoom: 0.07,
        note: `split: ${sc.left_label} vs ${sc.right_label}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          line([[540, 320], [540, 1140]], bg === 'xray' ? C.cyan : C.ink, 8);
          K.pill(sc.left_label || 'BEFORE', 270, 420, 38, C.red, C.white, eob(seg(lt, 0.05, 0.3)));
          K.redX(270, 700, 0.44, 0.9);
          if (sc.card_lines?.[0]) K.pill(String(sc.card_lines[0]).slice(0, 20), 270, 960, 30, C.ink, C.white, 1);
          const p2 = lt > d * 0.35 ? eob(seg(lt, d * 0.35, d * 0.35 + 0.25)) : 0;
          if (p2 > 0) {
            K.pill(sc.right_label || 'AFTER', 810, 420, 38, C.shirt, C.white, p2);
            K.shield(810, 700, 0.95 * p2, 0, true);
            if (sc.card_lines?.[1]) K.pill(String(sc.card_lines[1]).slice(0, 20), 810, 960, 30, C.ink, C.yellow, p2);
          }
          if (sc.badge) K.pill(sc.badge, 540, 1160, 42, C.ink, C.yellow, 1);
        },
      });
      cue(st, 'whoosh');
      cue(st + dur * 0.35, 'pop', { gain: 0.75 });
    } else if (type === 'cta_subscribe') {
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 760],
        zoom: 0.1,
        note: `CTA subscribe ${sc.handle || 'Coder Pavan'}`,
        draw(lt, d, t) {
          drawBg('room', t);
          const p = eio(seg(lt, 0, 0.4));
          K.man({ x: 540, y: 1390, s: 1.72, arm: K.armPose(K.ARM.down, K.ARM.point, p), finger: lt > 0.25 ? Math.sin(lt * 11) * 0.35 : 0, mouth: lt > 0.5 ? 'grin' : 'smirk', brow: 0.4, smirk: true });
          K.pill(String(sc.handle || 'Coder Pavan').toUpperCase(), 540, 265, 60, C.ink, C.yellow, eob(seg(lt, 0.1, 0.4)));
          K.pill('SUBSCRIBE NOW!', 540, 395, 48, C.red, C.white, eob(seg(lt, 0.35, 0.65)));
          K.mouseCursor(lerp(820, 620, clamp(lt / 0.8)), lerp(600, 410, clamp(lt / 0.8)), seg(lt, 0.8, 1.2));
        },
      });
      cue(st, 'whoosh');
      cue(st + 0.35, 'pop', { gain: 0.85 });
    } else {
      // terminal_live or default
      add({
        id: `S${String(i + 1).padStart(2, '0')}`,
        at: st,
        cam: [540, 760],
        zoom: 0.09,
        note: `terminal/code: ${sc.card_title}`,
        draw(lt, d, t) {
          drawBg(bg, t);
          if (sc.badge) K.pill(sc.badge, 540, 290, 46, sc.danger ? C.red : C.ink, sc.danger ? C.white : C.yellow, eob(seg(lt, 0.04, 0.3)));
          K.codeCard(540, 710, 1.15, sc.card_title || 'EDITOR', styledLines(sc.card_lines, sc.danger), sc.danger, lt);
          if (sc.sub_badge) K.pill(sc.sub_badge, 540, 1140, 40, C.ink, C.yellow, eob(seg(lt, 0.25, 0.55)));
        },
      });
      cue(st, 'whoosh');
      cue(st + 0.25, 'pop', { gain: 0.7 });
    }
  }

  return { shots: S, cues: CUES };
}
"""
