import sys,os,subprocess,json,base64,re,wave
from pathlib import Path
from unittest.mock import MagicMock
sys.path.insert(0,os.getcwd())
for k in ['requests','dotenv','google','google.genai']:sys.modules[k]=MagicMock()
from app import hyperframes_engine as h, shorts_director as d,research_ai as r
def offline(*a,**kw):raise RuntimeError('offline')
r._call_gemini_json=offline
assert 'overall' not in r._critique_and_polish_script('x',{'cuts':[{}]},'test')['script_rating']
print('Offline test only. No live text or voice API used.',flush=True)
folder=Path("proof").resolve()
folder.mkdir(exist_ok=True)
(folder/'assets').mkdir(exist_ok=True)
font='@font-face{font-family:PoppinsLocal;src:url(data:font/ttf;base64,'+base64.b64encode(Path('data/fonts/Poppins-Bold.ttf').read_bytes()).decode()+')}'
scenes=[
('stamp','CHECK THE STATUS','Where is my photo?',['Photo saved on phone','Upload paused'],'PAUSED','Your photo is on your phone. The upload is paused.'),
('phone','QUICK GUIDE','Resume the upload',['Open your photo app','Check the connection','Resume upload'],'','Check your connection. Then resume the upload.'),
('flow','CLOUD STORAGE','Follow the copy',['Phone','Cloud storage','Laptop'],'','A copy goes to the cloud. Now open it on your laptop.'),
('compare','SIDE BY SIDE','Two different states',['Only on this phone','Available online'],'','A local photo and an online copy are different.'),
('steps','VERIFY','Check the result',['Use the same account','Find the photo','Open it on your laptop'],'','Sign in with the same account. Find and open the photo.'),
('type','REMEMBER','One last check',['Sync can mirror edits.','Check your settings.'],'','Check your sync settings before deleting anything.')]
def run(*a):subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y',*map(str,a)],check=True)
allpcm=b'';tl=[];board=[]
for i,(kind,badge,title,lines,big,voice) in enumerate(scenes):
    src=folder/f'{i}.wav'
    run('-f','lavfi','-i',f'flite=text={voice}:voice=slt','-ar',48000,'-ac',1,src)
    with wave.open(str(src),'rb') as f:pcm=f.readframes(f.getnframes())
    start=len(allpcm)/96000
    allpcm+=bytes(9600)+pcm+bytes(26880)
    allpcm+=bytes((-len(allpcm))%3200)
    tl.append(dict(start=start,end=len(allpcm)/96000,text=voice))
    board.append(dict(cp_format='guide',cp_layout=kind,card_title=title,badge=badge,card_lines=lines,big_word=big,danger=i==0,scene_type='browser_type',left_label='LOCAL',right_label='UPLOADED'))
total=len(allpcm)/96000
wav=folder/'assets/narration.wav'
with wave.open(str(wav),'wb') as f:f.setparams((1,2,48000,0,'NONE',''));f.writeframes(allpcm)
win=d.windows(board,tl,total,wav)
h._generate_emotional_bgm_wav(folder/'assets/bgm.wav',total,win)
sfx={}
h._generate_clean_sfx_library(folder/'assets',sfx)
events,_=h._select_scene_sfx(board,win,sfx)
h._build_audio_mix_wav(folder,total,events,os.environ.copy())
print('mixed',total,flush=True)
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor as col
import fitz,io
fm.registerFont(TTFont('P','data/fonts/Poppins-Bold.ttf'))
def box(x,y,w,h,c,r=16):
    pdf.setFillColor(col(c));pdf.roundRect(x,960-y-h,w,h,r,stroke=0,fill=1)
def txt(x,y,s,size,c,w=400,align='left'):
    pdf.setFillColor(col(c));pdf.setFont('P',min(size,size*w/max(1,fm.stringWidth(s,'P',size))))
    (pdf.drawString if align=='left' else pdf.drawCentredString)(x,960-y,s)
def clamp(f):return max(0,min(1,f))
def draw(i,t):
    kind,badge,title,lines,big,voice=scenes[i]
    a,z,_=win[i];dur=z-a
    night=kind=='type'
    ink='#0f1e39' if not night else '#fbfbff'
    accent='#CF2547' if i==0 else '#51e9bc' if night else '#225adc'
    bg='#f1f5fa' if not night else '#101c38'
    box(0,0,540,960,bg,0)
    txt(44,83,badge,17,accent);txt(438,83,'0'+str(i+1),17,accent)
    txt(44,151,title,40,ink,424)
    box(45,811,420*clamp(t/dur),5,accent,2)
    if kind=='phone':
        box(92,208,326,436,ink,40);box(100,216,310,420,'#ffffff',35)
        box(218,232,76,14,ink,7);txt(121,299,'ILLUSTRATION',16,accent)
        r=6+22*clamp((t-dur*.52)/.35)
        if dur*.52<=t<=dur*.52+.36:box(350-r,585-r,r*2,r*2,'#adcbff',r)
    if kind in ('steps','stamp'):
        box(46,285,420,282,'#dce4ef',20);box(46,278,420,280,'#ffffff',20)
    for k,v in enumerate(lines):
        if t<k*.32:continue
        x=22*(1-clamp((t-k*.32)/.25))**2
        if kind in ('steps','stamp','phone'):
            y=(370 if i==1 else 347)+k*78
            u=122 if i==1 else 70
            txt(u+x,y,'0'+str(k+1),18,accent);txt(u+38+x,y,v,21,ink,224 if i==1 else 312)
            box(u,y+21,265 if i==1 else 370,1,'#ccd4e2',0)
        if kind=='compare':
            y=246+176*k
            box(46+x,y,418,152,'#ffffff',20);box(46+x,y+14,7,122,accent if k else '#7891ab',3)
            txt(75+x,y+50,['LOCAL','UPLOADED'][k],17,accent);txt(75+x,y+103,v,29,ink,340)
        if kind=='flow':
            y=220+145*k
            box(71,y+x,365,96,'#cbd9ee',17);box(71,y+x,365,92,'#ffffff',17)
            txt(252,y+x+57,v,28,ink,340,'center')
            if k<2:
                box(249,y+101,5,30,accent,2);pdf.setStrokeColor(col(accent));pdf.setLineWidth(4);pdf.line(241,960-y-121,252,960-y-132);pdf.line(262,960-y-121,252,960-y-132)
        if night:
            y=331+k*126;box(47,y,414,2,'#42536c',1);txt(46+x,y+67,v,31,accent if k==0 else ink,411)
    if kind=='stamp' and t>=dur*.54:
        pdf.saveState();pdf.translate(266,960-537);pdf.rotate(7);box(-6,910,176,64,accent,8);box(-2,914,168,56,'#ffffff',5);txt(83,952,'PAUSED',33,accent,150,'center');pdf.restoreState()
    for x,y,cap in d.chunks(tl[i],a,z):
        if x<=t+a<y:
            box(42,702,429,67,'#111f36',14)
            words=cap.split();scale=min(24,386/max(.01,fm.stringWidth(cap,'P',1)))
            px=256-fm.stringWidth(cap,'P',scale)/2
            for j,word in enumerate(words):
                txt(px,744,word,scale,'#ffde54' if j==len(words)-1 else '#ffffff')
                px+=fm.stringWidth(word+' ','P',scale)
    pdf.showPage()
buf=io.BytesIO()
pdf=canvas.Canvas(buf,pagesize=(540,960))
for i,(a,z,_) in enumerate(win):
    h._write_scene_html(folder/f'{i}.html',i,board[i],tl[i]['text'],z-a,h.HF_STYLE_VARS['neon-cyber'],t_start=a,phrases=[tl[i]])
    for j in range(round(a*30),round(z*30)):draw(i,j/30-a)
pdf.save()
doc=fitz.open(stream=buf.getvalue(),filetype='pdf')
pipe=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','540x960','-r','30','-i','-','-i',str(folder/'audio/mix.wav'),'-c:v','libx264','-preset','veryfast','-threads','2','-pix_fmt','yuv420p','-crf','18','-c:a','aac','-movflags','+faststart',str(folder/'Template-Preview.mp4')],stdin=subprocess.PIPE)
samples={round((a+(z-a)*.68)*30):i for i,(a,z,_) in enumerate(win)}
for i,pg in enumerate(doc):
    pix=pg.get_pixmap()
    if i in samples:pix.save(str(folder/f'{samples[i]}.png'))
    pipe.stdin.write(pix.samples)
pipe.stdin.close();assert pipe.wait()==0
