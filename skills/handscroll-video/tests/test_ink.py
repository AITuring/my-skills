import json
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from ink import active, paint, validate_ink
from plan import read


class InkTest(unittest.TestCase):
    def setUp(self):
        self.shot = json.loads((ROOT/'references/ink.md').read_text(encoding='utf8')
                               .split('```json')[1].split('```')[0])
        self.shot['subs'] = [(i,i+1,c) for i,c in enumerate(self.shot['captions'],1)]

    def test_seal_impression(self):
        spec = (ROOT/'references/ink.md').read_text(encoding='utf8')
        ink = json.loads(spec.split('```json')[2].split('```')[0])
        validate_ink(dict(self.shot, ink=ink))
        for invalid in [{'mode':'unknown'}, {'redness':-1}]:
            with self.assertRaises(ValueError):
                validate_ink(dict(self.shot, ink=dict(ink, **invalid)))
        im = np.full((200,400,3), [150,170,190], np.uint8)
        im[70:130,170:215] = [85,98,177]
        im[90:107,184:202] = [150,170,190]  # negative space
        im[75:128,205:211] = [39,43,50]  # overprinted ink
        im[70:130,300:345] = [85,98,177]  # outside selection
        for mode in ('seal','seal-gold'):
            out = paint(im, dict(ink, mode=mode), [(ink['cues'][0]['polygons'],1)], 400,200,0,0)
            self.assertGreater(out[83,181,2], 220)
            self.assertEqual(bool(out[83,181,1] > 160), mode == 'seal-gold')
            for x in (193,208,218,315):
                self.assertLess(out[98,x,2], 115)

    def test_validation(self):
        read(ROOT/'assets/example.json')
        validate_ink(self.shot)
        cue = self.shot['ink']['cues'][0]
        for changes in [{'from':0}, {'to':4}, {'polygons':[]},
                        {'polygons':[[[0,0],[1,1],[2,2]]]},
                        {'polygons':[[[0,0],[1,1],[3001,1]]]}]:
            with self.assertRaises(ValueError):
                validate_ink(dict(self.shot, ink=dict(self.shot['ink'], cues=[dict(cue,**changes)])))

    def test_lead_overlap_and_stop(self):
        def count(t):
            return len(list(active(self.shot, t, .75, 4.1)))
        self.assertEqual([count(t) for t in (.7,.9,1,1.99,3.5,4.2)], [0,1,1,2,2,0])
        self.shot['ink']['cues'][0]['to'] = 1
        self.assertEqual(count(2.3), 1)

    def test_only_ink_moves_with_camera(self):
        ink = {'size':[400,200]}
        polys = [[[220,20],[260,20],[260,100],[220,100]],
                 [[160,120],[200,120],[200,180],[160,180]]]
        for dx in (-120,-80):
            im = np.full((200,240,3),210,np.uint8)
            im[24:42,230+dx:237+dx] = 18
            im[140:170,170+dx:177+dx] = 18
            im[55:70,230+dx:237+dx] = [42,45,195]
            im[24:42,202+dx:209+dx] = 18
            out = paint(im, ink, [(polys,1)], 400,200,dx,0)
            for x,y in [(233,30),(173,150)]:
                self.assertGreater(int(out[y,x+dx,2]), 210)
            for x,y in [(233,60),(205,30),(248,82)]:
                self.assertLess(int(out[y,x+dx,2]), 140)
            self.assertIs(paint(im, ink, [(polys,1)], 400,200,400,0), im)


if __name__ == '__main__':
    unittest.main()
