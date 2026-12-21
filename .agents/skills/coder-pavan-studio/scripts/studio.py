"""Local tools for Coder Pavan Studio. Python 3.9+, FFmpeg with libass."""
import json,math,random,subprocess,sys,wave,array
from pathlib import Path
def run(*args):
    subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y',*map(str,args)],check=True)
def load(p):
    return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def require(cond,msg):
    if not cond: raise ValueError(msg)
def sound(d,cues):
    rate=48000
    rng=random.Random(33)
    pi=math.pi
    sin=math.sin
    def tone(f,t):return sin(2*pi*f*t)
    beat=60/100
    for name in ('music','sfx'):
        with wave.open(name+'.wav','wb') as f:
            f.setparams((1,2,rate,0,'NONE',''))
            for sec in range(math.ceil(d)):
                buf=array.array('h')
                local=[c for c in cues if sec-.5<c['at']<sec+1]
                for i in range(min(rate,round(d*rate)-sec*rate)):
                    t=sec+i/rate
                    x=0
                    if name=='music':
                        b=int(t/beat)
                        u=t%beat
                        root=(146.832,110,130.813,98)[b//4%4]
                        freq=root*(2,3,2.378414,3,2,3,2.519842,4)[b%8]
                        x=.18*tone(freq,u)*min(1,u*70)*math.exp(-6*u)
                        x+=.15*tone(root/2,u)*min(1,u*40)*math.exp(-4*u)
                        if b%2==0:x+=.26*tone(82-42*u,u)*math.exp(-17*u)
                        if u>.3:x+=rng.uniform(-.048,.048)*math.exp(-65*(u-.3))
                    else:
                        for c in local:
                            u=t-c['at']
                            if 0<=u<.45:
                                k=c['kind']
                                if k=='tap':x+=.35*tone(760,u)*math.exp(-85*u)
                                elif k=='reveal':x+=.24*(tone(587,u)+.5*tone(880,u))*math.exp(-10*u)
                                elif k=='swish':x+=.08*rng.uniform(-1,1)*sin(pi*u/.45)**4
                                else:raise ValueError(k)
                    buf.append(int(32767*max(-1,min(1,x))*min(1,t*20,(d-t)*5)))
                if sys.byteorder!='little':buf.byteswap()
                f.writeframesraw(buf.tobytes())
def stamp(t):
    m=round(t*1000)
    return '%02d:%02d:%02d,%03d'%(m//3600000,m//60000%60,m//1000%60,m%1000)
def audit(file):
    raw=subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',file])
    info=json.loads(raw)
    p=subprocess.run(['ffmpeg','-hide_banner','-i',file,'-af','loudnorm=I=-14:TP=-1.5:LRA=9:print_format=json','-f','null','-'],capture_output=True,check=True)
    log=p.stderr.decode(errors='replace')
    result={'streams':[{k:s.get(k) for k in ('codec_type','codec_name','width','height','avg_frame_rate','sample_rate','duration')} for s in info['streams']],'duration':info['format']['duration'],'audio':json.JSONDecoder().raw_decode(log[log.rindex('{'):])[0] if 'input_i' in log else None}
    print(json.dumps(result,indent=2))
def render(plan):
    d=plan['seconds']
    require(0<d<=600,'Check duration')
    scenes=plan['scenes']
    caps=plan['captions']
    require(scenes and caps,'Empty scenes or captions')
    lines=[]
    prev=0
    for j,(a,b,words) in enumerate(caps,1):
        require(prev<=a<b<=d and words.strip() and len(words.splitlines())<=2,'Caption '+str(j))
        lines.append(f'{j}\n{stamp(a)} --> {stamp(b)}\n{words}\n\n')
        prev=b
    Path('captions.srt').write_text(''.join(lines),encoding='utf-8')
    w=plan.get('width',720)
    require(w in (360,540,720,1080),'Use 360,540,720,1080')
    h=w*16//9
    start=0
    files=[]
    for j,(end,img) in enumerate(scenes):
        frames=round(end*30)-start
        require(frames>0 and end<=d and Path(img).is_file(),'Check scene '+str(j))
        start+=frames
        part=f'part{j:03}.mp4'
        z='1+0.055*on/'+str(frames) if j%2==0 else '1.055-0.055*on/'+str(frames)
        vf=f"scale={w*2}:{h*2}:force_original_aspect_ratio=increase,crop={w*2}:{h*2},setsar=1,zoompan=z='{z}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={frames}:s={w}x{h}:fps=30,format=yuv420p"
        run('-i',img,'-vf',vf,'-frames:v',frames,'-an','-c:v','libx264','-threads','2','-preset','veryfast','-crf',17,part)
        files.append("file '"+part+"'")
    require(start==round(d*30),'Final scene must end at duration')
    Path('parts.txt').write_text('\n'.join(files)+'\n')
    voice=plan.get('voice')
    if not voice: print('Silent narration preview only')
    else:
        length=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',voice]))
        require(length<=d+.03,'Voice exceeds duration. Retime scenes or revise recording.')
    inputs=['-i',voice] if voice else ['-f','lavfi','-i','anullsrc=r=48000:cl=mono']
    mix=f"[1:a]apad,atrim=duration={d},asplit=2[v][key];[2:a]volume=0.18,afade=t=out:st={max(0,d-.4)}:d=0.4[m];[m][key]sidechaincompress=threshold=0.025:ratio=4:attack=12:release=220[bed];[3:a]volume=0.26[fx];[v][bed][fx]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9[a]"
    run('-f','concat','-safe',1,'-i','parts.txt',*inputs,'-stream_loop','-1','-i',plan.get('music','music.wav'),'-i','sfx.wav','-filter_complex',mix,'-map','0:v','-map','[a]','-vf',"subtitles=captions.srt:force_style='FontName=Arial,FontSize=13,Bold=1,Outline=1,MarginV=56,MarginL=16,MarginR=24,Alignment=2'",'-t',d,'-c:a','aac','-ar',48000,'-b:a','192k','-c:v','libx264','-threads',2,'-crf',18,'-movflags','+faststart','candidate.mp4' if voice else 'preview.mp4')
if __name__=='__main__':
    op=sys.argv[1]
    if op=='audit':audit(sys.argv[2])
    else:
        p=load('plan.json')
        if op=='sound':sound(p['seconds'],p.get('cues',[]))
        elif op=='render':render(p)
        else:raise SystemExit('sound | render | audit FILE')
