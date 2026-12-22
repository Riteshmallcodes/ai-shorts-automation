"""Scene planning and original editable HTML for the HyperFrames branch."""
import html, os, re, json, wave, math
from pathlib import Path

ROUTES = {
 'guide': ('Open on the problem. Show the control, choice and verified result. Keep screens illustrative.', 'stamp flow phone phone steps compare'),
 'contrast': ('Start with two outcomes. Explain one difference, then show a decision rule.', 'compare type steps compare flow stamp'),
 'journey': ('Follow one object from origin through a change to its destination.', 'flow type flow steps phone compare'),
 'checklist': ('Start with three checks. Demonstrate one mistake and how to verify the fix.', 'steps stamp phone compare steps type'),
 'editorial': ('Open with an urgent stamp or clear visual hook, give a concrete example, mechanism and takeaway.', 'stamp compare flow steps phone type'),
 'evidence': ('Start with a visible symptom. Trace the evidence and verify the result.', 'stamp phone compare type flow steps')
}
def choose(topic,video_id,recent=(),mode=None):
    mode=(mode or os.getenv('CP_FORMAT','auto')).lower().strip()
    if mode=='legacy' or mode in ROUTES:return mode
    if mode!='auto':raise ValueError('CP_FORMAT must be auto, legacy or '+', '.join(ROUTES))
    t=topic.lower()
    preferred=next((k for k,terms in [
        ('contrast',r'\b(vs|versus|difference|compare|better)\b'),
        ('guide',r'\b(settings?|app|website|login|portal|enable|disable|tutorial)\b'),
        ('journey',r'\b(cloud|network|dns|packet|server|internet)\b'),
        ('checklist',r'\b(tips|steps|checklist|habits)\b'),
        ('evidence',r'\b(error|failed|bug|slow|stuck)\b')] if re.search(terms,t)), 'editorial')
    keys=list(ROUTES)
    start=int(video_id)%len(keys)
    return next(k for k in [preferred]+keys[start:]+keys[:start] if k not in list(recent)[:3])

def recent_formats(rows):
    return [s[0]['cp_format'] for row in rows if (s:=row.get('storyboard')) and isinstance(s,list) and isinstance(s[0],dict) and s[0].get('cp_format') in ROUTES][:3]

def assign(board,fmt):
    if fmt=='legacy':return
    seq=ROUTES[fmt][1].split()
    seen=[]
    for i,s in enumerate(board):
        suggested=s.get('layout')
        kind=seq[i%len(seq)]
        if i and suggested in seq and suggested not in seen[-2:]:kind=suggested
        if kind in seen[-2:]:kind=next(k for k in seq if k not in seen[-2:])
        # Reject misleading comparisons and ambiguous one-item chains.
        rows=s.get('card_lines') or []
        if kind=='compare' and (len(rows)!=2 or (suggested!='compare' and s.get('scene_type')!='split_vs')):
            kind=next(x for x in ('type','steps','stamp') if x not in seen[-2:])
        if kind=='flow' and len(rows)<2:kind='type'
        if i==len(board)-1:kind='end' 
        elif s.get('photo_ref'):kind='photo'
        s.update(cp_format=fmt,cp_layout=kind)
        seen.append(kind)

def windows(board,lines,duration,wav):
    if not lines or len(lines)!=len(board):raise ValueError('Speech and storyboard counts differ')
    with wave.open(str(wav),'rb') as f:
        if abs(f.getnframes()/f.getframerate()-duration)>.35:raise ValueError('Narration duration mismatch')
        if f.getsampwidth()!=2:raise ValueError('Expected PCM16 narration')
        import array
        samples=array.array('h',f.readframes(f.getnframes()))
        if max(map(abs,samples),default=0)<64:raise ValueError('Narration is silent')
    times=[0.]+[float(l['start'])-.05 for l in lines[1:]]+[duration]
    if not all(math.isfinite(t) for t in times) or any(b-a<.5 for a,b in zip(times,times[1:])):raise ValueError('Invalid or overlapping cuts')
    return [(a,b,bool(s.get('danger'))) for a,b,s in zip(times,times[1:],board)]

def chunks(line,start,end):
    out=[]
    for p in line.get('phrases') or [line]:
        words=str(p.get('text') or '').split()
        if not words:continue
        a=max(start,float(p.get('start',start)),out[-1][1] if out else start)
        b=min(end,float(p.get('end',end)))
        if b<=a:continue
        parts=[]
        for w in words:
            if not parts or len(parts[-1])>=5 or len(' '.join(parts[-1]+[w]))>32:parts.append([])
            parts[-1].append(w)
        if len(parts)>=2 and len(parts[-1])==1:
            both=parts[-2]+parts[-1]
            mid=(len(both)+1)//2
            parts[-2],parts[-1]=both[:mid],both[mid:]
        for j,part in enumerate(parts):
            out.append((a+(b-a)*j/len(parts),a+(b-a)*(j+1)/len(parts),' '.join(part)))
    return out

def esc(s):return html.escape(str(s),quote=True)
def render(dest,idx,sc,spoken_line,dur,theme,font_css,t_start,phrases,show_subtitles,photo_assets):
    kind=sc['cp_layout']
    cid=f'scene_{idx:02d}'
    root='cp'+str(idx)
    title=esc(sc.get('card_title') or sc.get('big_word') or 'Quick guide')
    raw=sc.get('card_lines') or [spoken_line]
    lines=[esc(x) for x in raw[:3]]
    accent='#ce2849' if sc.get('danger') else '#1954c9'
    if not sc.get('danger'):
        accent={'journey':'#007562','contrast':'#6342c0','checklist':'#a53b0a','evidence':'#b32850'}.get(sc.get('cp_format'),accent)
    ink='#12213c'
    bg='#f2f5fa'
    tag=esc(sc.get('badge') or sc['cp_format'].upper())
    if kind=='compare' and len(lines)!=2:kind='steps'
    if kind=='flow' and len(lines)<2:kind='type'
    if kind=='end':
        title=esc(sc.get('handle') or 'Coder Pavan')
        tag=esc(sc.get('cta_label') or 'SUBSCRIBE')
    photo=(photo_assets or {}).get(sc.get('photo_ref'))
    if kind=='photo' and not photo:raise ValueError('Missing referenced image')
    rows=''.join(f'<div class="row item"><b>{j+1:02}</b><span>{v}</span></div>' for j,v in enumerate(lines))
    if kind=='phone':
        body=f'<article class="phone"><i></i><small>ILLUSTRATION</small>{rows}<div class="tap"></div></article>'
    elif kind=='flow':
        body='<section class="flow">'+'<div class="arrow">↓</div>'.join(f'<div class="node item">{v}</div>' for v in lines)+'</section>'
    elif kind=='compare':
        body=''.join(f'<article class="side item"><small>{esc(sc.get(k) or label)}</small>{v}</article>' for k,label,v in [('left_label','A',lines[0]),('right_label','B',lines[1] if len(lines)>1 else esc(spoken_line))])
    elif kind=='steps':body=f'<section class="steps">{rows}</section>'
    elif kind=='photo':body=f'<img class="item" alt="Uploaded proof" src="{esc(photo["rel"])}">'
    elif kind=='stamp':
        body=f'<article class="sheet">{rows}<strong class="seal">{esc(sc.get("big_word") or tag)}</strong></article>'
    elif kind=='end':body='<div class="closing item">'+tag+'</div>'
    else:
        bg='#101c38'
        ink='#f5f9ff'
        accent='#65f1cc'
        body=''.join(f'<div class="quote item">{v}</div>' for v in lines)
    cues=chunks({'text':spoken_line,'phrases':phrases},t_start,t_start+dur) if show_subtitles else []
    caps=[]
    anim=['const tl=gsap.timeline({paused:true});']
    for j,(a,b,txt) in enumerate(cues):
        words=txt.split()
        match=next((q for q,w in enumerate(words) if len(w)>3),0)
        words=[f'<em>{esc(w)}</em>' if q==match else esc(w) for q,w in enumerate(words)]
        c=f'{root}c{j}'
        caps.append(f'<div class="cap" id="{c}">{" ".join(words)}</div>')
        anim.append(f'tl.set("#{c}",{{opacity:1}},{max(0,a-t_start):.4f}).set("#{c}",{{opacity:0}},{b-t_start:.4f});')
    motion={'compare':'x:-65','type':'x:45','phone':'y:20','steps':'x:-36','flow':'y:-36','photo':'scale:0.94','stamp':'y:28','end':'scale:0.89'}[kind]
    anim.append(f'tl.from("#{root} .item",{{{motion},opacity:0.18,duration:{min(.28,dur*.21)},stagger:{min(.29,dur*.16)},ease:"power2.out"}},0);')
    if kind=='photo':
        anim.append(f'tl.to("#{root} img",{{scale:1.035,duration:{dur*.65},ease:"sine.inOut"}},{dur*.32});')
    if kind=='phone':anim.append(f'tl.fromTo("#{root} .tap",{{scale:.3,opacity:1}},{{scale:1.7,opacity:0,duration:{dur*.23}}},{dur*.52});')
    if kind=='stamp':anim.append(f'tl.from("#{root} .seal",{{scale:2,opacity:0,duration:{min(.22,dur*.22)},ease:"back.out"}},{dur*.54});')
    anim.append(f'tl.fromTo("#{root} .track",{{scaleX:0,transformOrigin:"left center"}},{{scaleX:1,duration:{dur},ease:"none"}},0);window.__timelines["{cid}"]=tl;')
    css=Path(__file__).with_name('shorts_director.css').read_text(encoding='utf8').replace('.FRAME','#'+root)
    dest.parent.mkdir(exist_ok=True,parents=True)
    dest.write_text(f"""<template><style>{font_css}{css}</style>
    <div data-composition-id="{cid}" data-width="1080" data-height="1920" id="{root}" style="--ink:{ink};--accent:{accent};--bg:{bg}">
    <header><span>{tag}</span><span>{idx+1:02}</span></header>
    <h1 style="font-size:{80 if len(title)<18 else 63}px">{title}</h1>
    <main>{body}</main>{''.join(caps)}<div class="track"></div></div>
    <script>{''.join(anim)}</script></template>""",encoding='utf8')

def check_export(path,expected,env):
    import subprocess
    raw=subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)],env=env)
    meta=json.loads(raw)
    streams={s['codec_type']:s for s in meta['streams']}
    video=streams.get('video',{})
    audio=streams.get('audio',{})
    if not audio or not video:raise ValueError('Expected both video and audio')
    if (video['width'],video['height'])!=(1080,1920):raise ValueError('Expected portrait 1080x1920')
    for stream in [meta['format'],video,audio]:
        if abs(float(stream.get('duration',0))-expected)>.4:raise ValueError('Export duration disagrees with timeline')
    return {'seconds':float(meta['format']['duration']),'vcodec':video['codec_name'],'acodec':audio['codec_name'],'hz':audio['sample_rate']}
