from test_pages import r
from datetime import datetime
from PIL import Image
from pathlib import Path
import tempfile
import unittest
class NewLayers(unittest.TestCase):
    def test_clock(self):
        p={'elements':[{'type':'clock','format':'time'}]}
        self.assertEqual(r.render_page(p,{},datetime(2026,11,29,21,45)),r.render_page({'elements':[{'type':'text','text':'21:45'}]},{}))
    def test_hidden(self):
        self.assertEqual(r.render_page({'elements':[{'type':'text','text':'A','hidden':True}]},{}),[0]*1024)
    def test_picture(self):
        p={'elements':[{'type':'image','entity':'media_player.test','width':32,'height':32}]}
        self.assertEqual(r.render_page(p,{},pictures={'media_player.test':Image.new('RGB',(8,8),'red')}),[0xff0000]*1024)
    def test_animation(self):
        p={'elements':[{'type':'text','text':'HELLO WORLD','scroll':True}]}
        frames=r.render_animation(p,{},datetime(2026,11,29),{})
        self.assertGreater(len(frames),1)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'anim.gif';r.save_animation(frames,path)
            with Image.open(path) as im:
                self.assertTrue(im.is_animated);self.assertEqual(im.size,(32,32))
