import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import plan
import render


class RequiredAssets(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for module in (plan, render):
            change = patch.object(module, 'PROFILE', self.root)
            change.start()
            self.addCleanup(change.stop)

    def test_voice(self):
        with self.assertRaises(FileNotFoundError):
            plan.reference({'shots':[{}]}, self.root)
        with self.assertRaises(ValueError):
            plan.reference({'reference':'custom.wav'}, self.root)
        self.assertEqual(plan.reference({'shots':[{'audio':'done.wav'}]}, self.root)[2], '')

    def test_font(self):
        with self.assertRaisesRegex(FileNotFoundError, 'zq.ttf'):
            render.video_assets({}, self.root, 540)

    @patch('PIL.ImageFont.truetype')
    def test_watermark(self, font):
        (self.root/'zq.ttf').touch()
        font.return_value.getname.return_value = ('Test', 'Regular')
        with self.assertRaises(FileNotFoundError):
            render.video_assets({}, self.root, 540)
        with self.assertRaises(ValueError):
            render.video_assets({'opacity':0}, self.root, 540)
        for alpha in (0, 255):
            Image.new('RGBA',(5,5),(255,255,255,alpha)).save(self.root/'watermark.png')
            with self.assertRaises(ValueError):
                render.video_assets({}, self.root, 540)
