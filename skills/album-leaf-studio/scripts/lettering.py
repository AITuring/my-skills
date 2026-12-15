"""Typeset a vertical title on a transparent layer. Read JSON from stdin."""
import json
import sys
from PIL import Image, ImageDraw, ImageFont

p = json.load(sys.stdin)
w, h = p['canvas']
font = ImageFont.truetype(p['font'], 620, index=p.get('index', 0))
layer = Image.new('RGBA', (w, h))
missing = bytes(font.getmask(chr(0x10ffff)))
text = p['text']
sizes = p.get('sizes', [.055]*len(text))
if not text or len(text) != len(sizes):
    raise ValueError('Supply one size for each title character')
for j, ch in enumerate(text):
    if ch.isspace() or bytes(font.getmask(ch)) == missing:
        raise ValueError(f'Check font coverage for {ch!r}')
    l, t, r, b = font.getbbox(ch)
    tile = Image.new('RGBA', (r-l+20, b-t+20))
    ImageDraw.Draw(tile).text((10-l, 10-t), ch, font=font, fill=p.get('color', '#fff6de'))
    if not tile.getbbox():
        raise ValueError(f'Empty glyph {ch}')
    tile = tile.crop(tile.getbbox())
    size = round(sizes[j]*w)
    if not 0 < size <= w:
        raise ValueError('Invalid glyph size')
    scale = size / max(tile.size)
    tile = tile.resize(tuple(max(1, round(v*scale)) for v in tile.size), Image.Resampling.LANCZOS)
    x = round(w*p['x'] - tile.width/2)
    y = round(h*p['y'] + j*w*p['step'] - tile.height/2)
    if x < 0 or y < 0 or x+tile.width > w or y+tile.height > h:
        raise ValueError(f'Title outside page at {ch}')
    layer.alpha_composite(tile, (x, y))
layer.save(sys.stdout.buffer, format='PNG')
