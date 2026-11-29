from test_pages import r
from datetime import datetime, timezone
from PIL import Image
from pathlib import Path
import tempfile
import unittest

class VisualOverhaul(unittest.TestCase):
    def test_compact_date(self):
        p={'elements':[{'type':'clock','format':'weekday','font':'compact','align':'center'}]}
        f=r.render_page(p,{},datetime(2026,11,29))
        self.assertEqual(f,r.render_page({'elements':[{'type':'text','text':'SO 29.11.','font':'compact','align':'center'}]},{}))
        self.assertLess(sum(r.glyph_geometry(c,True)[2]+1 for c in 'SO 29.11.')-1,32)
    def test_short_date(self):
        p={'elements':[{'type':'clock','format':'short'}]}
        self.assertEqual(r.render_page(p,{},datetime(2026,11,29)),r.render_page({'elements':[{'type':'text','text':'29.11.26'}]},{}))
    def test_media(self):
        st={'state':'playing','attributes':{'media_duration':120,'media_position':30,'media_position_updated_at':'2026-11-29T20:00:00+00:00'}}
        now=datetime(2026,11,29,20,0,10,tzinfo=timezone.utc)
        self.assertEqual(r.media_values(st,now),(40,80,120))
        st['state']='paused';self.assertEqual(r.media_values(st,now),(30,90,120))
        p={'elements':[{'type':'bar','entity':'media_player.test','mediaSource':'remaining','width':20,'height':1}]}
        self.assertEqual(r.render_page(p,{'media_player.test':st},now).count(0xffffff),15)
    def test_duration_format(self):
        p={'elements':[{'type':'sensor','entity':'sensor.test','timeFormat':'mmss'}]}
        self.assertEqual(r.render_page(p,{'sensor.test':{'state':'75'}}),r.render_page({'elements':[{'type':'text','text':'01:15'}]},{}))
    def test_dynamic_bounds(self):
        p={'elements':[{'type':'bar','entity':'sensor.test','minAttribute':'low','maxAttribute':'high','width':20,'height':1}]}
        self.assertEqual(r.render_page(p,{'sensor.test':{'state':'15','attributes':{'low':10,'high':20}}}).count(0xffffff),10)
    def test_animation_limit(self):
        p={'elements':[{'type':'text','text':'LONG SCROLLING TEXT '*3,'scroll':True}]}
        frames=r.render_animation(p,{},datetime(2026,11,29),{})
        self.assertEqual(len(frames),60)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'a.gif';r.save_animation(frames,path)
            with Image.open(path) as im:self.assertLessEqual(im.n_frames,60);self.assertTrue(im.is_animated)
    def test_image_attribute(self):
        p={'elements':[{'type':'image','entity':'media_player.test','attribute':'entity_picture_local','width':32,'height':32}]}
        self.assertEqual(r.render_page(p,{},pictures={'media_player.test|entity_picture_local':Image.new('RGB',(32,32),'red')}),[0xff0000]*1024)
