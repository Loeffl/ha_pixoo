import importlib.util
import json
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]/'custom_components/pixoo_studio'
spec=importlib.util.spec_from_file_location('renderer',ROOT/'renderer.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
class Pages(unittest.TestCase):
    def frame(self,*elements,states=None):
        return r.render_page({'elements':list(elements)},states or {})
    def test_exclamation(self):
        f=self.frame({'type':'text','text':'!','color':'#ffffff'})
        self.assertEqual([f[y*32+1] for y in range(5)],[0xffffff]*3+[0,0xffffff])
    def test_bar_directions(self):
        e={'type':'bar','entity':'sensor.temp','min':10,'max':30,'width':10,'height':4,'color':'#ff0000'}
        states={'sensor.temp':{'state':'20'}}
        for direction in ('right','left','up','down'):
            f=self.frame(dict(e,direction=direction),states=states)
            self.assertEqual(f.count(0xff0000),20)
            self.assertEqual(f[0]==0xff0000,direction in ('right','down'))
    def test_reverse_range(self):
        f=self.frame({'type':'bar','entity':'sensor.x','min':110,'max':80,'width':30,'height':1,'color':'#00ff00'},states={'sensor.x':{'state':'100'}})
        self.assertEqual(f.count(0x00ff00),10)
    def test_missing_sensor(self):
        f=self.frame({'type':'bar','entity':'sensor.x','width':10,'height':1,'color':'#ff0000'})
        self.assertEqual(f.count(0xff0000),0)
    def test_layers(self):
        f=self.frame({'type':'rect','width':5,'height':5,'color':'#ff0000'},{'type':'pixels','pixels':{'0,0':'#00ff00'}})
        self.assertEqual(f[0],0x00ff00);self.assertEqual(f[1],0xff0000)
    def test_font_sync(self):
        line=(ROOT/'panel.js').read_text().splitlines()[0]
        self.assertEqual(json.loads(line.removeprefix('const glyphs = ').removesuffix(';')),r.GLYPHS)
    def test_alignment(self):
        f=self.frame({'type':'text','text':'I','align':'center','color':'#ffffff'})
        self.assertEqual(f[14:17],[0xffffff]*3)
    def test_threshold(self):
        f=self.frame({'type':'bar','entity':'sensor.x','width':10,'height':1,'threshold':20,'highColor':'#ff0000','color':'#00ff00','max':30},states={'sensor.x':{'state':'21'}})
        self.assertEqual(f.count(0xff0000),7)
    def test_sensor_unit(self):
        e={'type':'sensor','entity':'sensor.temp','decimals':1,'unitMode':'auto','unitSpace':False}
        states={'sensor.temp':{'state':'20.5','attributes':{'unit_of_measurement':'°C'}}}
        self.assertEqual(self.frame(e,states=states),self.frame({'type':'text','text':'20.5°C'}))
    def test_legacy_sensor(self):
        self.assertEqual(self.frame({'type':'sensor','entity':'sensor.x','suffix':'W'},states={'sensor.x':{'state':'38'}}),self.frame({'type':'text','text':'38W'}))
