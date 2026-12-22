import unittest,tempfile,wave
from pathlib import Path
from app import shorts_director as d
class Checks(unittest.TestCase):
    def test_recent(self):
        seen=[]
        for i in range(40):
            a=d.choose('Cloud server',i,seen,mode='auto')
            self.assertNotIn(a,seen[:3])
            seen.insert(0,a)
    def test_forced(self):
        self.assertEqual(d.choose('Cloud',0,mode='guide'),'guide')
        self.assertEqual(d.choose('Cloud',0,mode='legacy'),'legacy')
    def test_photos(self):
        b=[{},dict(photo_ref='photo_0'),{},{}]
        d.assign(b,'guide')
        self.assertEqual([s['cp_layout'] for s in b],['stamp','photo','phone','end'])
    def test_captions(self):
        c=d.chunks(dict(text='ek do teen char panch chhe saat',start=0,end=5),1,4)
        self.assertEqual(c,[(1,2.5,'ek do teen char panch'),(2.5,4,'chhe saat')])
    def test_voice(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'sample.wav'
            for x in (0,200):
                with wave.open(str(p),'wb') as f:
                    f.setparams((1,2,8000,0,'NONE',''))
                    f.writeframes(bytes([x,0])*16000)
                if not x:
                    with self.assertRaises(ValueError):d.windows([{}],[{}],2,p)
                else:
                    self.assertEqual(len(d.windows([{}],[{}],2,p)),1)
                    with self.assertRaises(ValueError):d.windows([{}],[{},{}],2,p)
                    with self.assertRaises(ValueError):d.windows([{},{}],[{},dict(start=.15)],2,p)
    def test_markup(self):
        with tempfile.TemporaryDirectory() as tmp:
            for kind in ['type','flow','phone','stamp','steps','compare','photo','end']:
                p=Path(tmp)/'a.html'
                d.render(p,0,dict(cp_layout=kind,cp_format='guide',card_title='<script>alert()',card_lines=['a','b'],photo_ref='p'),'hello',2,{},'',0,None,True,{'p':{'rel':'a.jpg'}})
                self.assertIn('&lt;script&gt;' if kind!='end' else 'SUBSCRIBE',p.read_text(encoding='utf8'))
                self.assertIn('scene_00',p.read_text(encoding='utf8'))
if __name__=='__main__':unittest.main()
