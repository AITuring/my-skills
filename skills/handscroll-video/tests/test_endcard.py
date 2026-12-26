import sys
import unittest
from unittest.mock import patch
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from endcard import closing_card, check_last_frame


class EndCardTest(unittest.TestCase):
    def test_full_centered_mark(self):
        logo = Image.new('RGBA', (100, 100))
        logo.paste('white', (30, 10, 70, 40))
        logo.paste('white', (10, 60, 90, 70))
        card = closing_card(logo, 1080)
        self.assertEqual(card.getbbox(), (292, 678, 788, 1050))
        self.assertEqual(card.getpixel((540, 1030)), (194,)*3)
        self.assertEqual(card.getpixel((0, 0)), (0,)*3)
        with patch('subprocess.check_output', return_value=bytes(1080*1728)):
            with self.assertRaises(ValueError):
                check_last_frame('blank.mp4', card)
