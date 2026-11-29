import importlib.util
from pathlib import Path
import tempfile
import unittest
from PIL import Image
spec=importlib.util.spec_from_file_location('renderer',Path(__file__).resolve().parents[1]/'custom_components/pixoo_studio/renderer.py')
r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
class RendererTest(unittest.TestCase):
    def test_frame(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'nested/frame.gif';r.save_frame([0xff0000]+[0]*1023,p)
            with Image.open(p) as im:
                self.assertEqual(im.size,(32,32));self.assertEqual(im.convert('RGB').getpixel((0,0)),(255,0,0));self.assertEqual(im.convert('RGB').getpixel((1,0)),(0,0,0))
    def test_invalid(self):
        with self.assertRaises(ValueError):r.save_frame([0], 'unused.gif')
if __name__=='__main__':unittest.main()
