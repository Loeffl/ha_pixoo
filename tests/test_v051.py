from test_pages import r
from PIL import Image
from pathlib import Path
from datetime import datetime
import tempfile
import unittest

class Refinement(unittest.TestCase):
    def test_animation_roundtrip(self):
        page={'background':'#123456','elements':[{'type':'text','text':'HELLO WORLD','scroll':True,'color':'#ffffff'}]}
        frames=r.render_animation(page,{},datetime(2026,11,29),{})
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'a.gif';r.save_animation(frames,path)
            with Image.open(path) as im:
                decoded=[]
                for i in range(im.n_frames):
                    im.seek(i);decoded.append([(a<<16)|(b<<8)|c for a,b,c in im.convert('RGB').getdata()])
                expected=[f for i,f in enumerate(frames) if i==0 or f!=frames[i-1]]
                self.assertEqual(decoded,expected)
    def test_two_frame_diagnostic(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'a.gif';r.save_animation([[0xff0000]*1024,[0x00ff00]*1024],path)
            with Image.open(path) as im:
                self.assertEqual(im.n_frames,2)
                im.seek(1);self.assertEqual(im.convert('RGB').getpixel((31,31)),(0,255,0))
