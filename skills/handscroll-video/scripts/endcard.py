"""Shared black closing card for generic and custom handscroll videos."""
from PIL import Image

SECONDS = 2

def closing_card(logo, width):
    bounds = logo.getchannel('A').getbbox()
    if not bounds:
        raise ValueError('Invisible watermark')
    logo = logo.crop(bounds)
    w = round(width * 496 / 1080)
    h = round(width * 426 / 1080)
    ratio = min(w / logo.width, h / logo.height)
    logo = logo.resize((max(1, round(logo.width * ratio)), max(1, round(logo.height * ratio))),
                       Image.Resampling.LANCZOS)
    card = Image.new('RGB', (width, width * 8 // 5), 'black')
    card.paste(logo, ((width-logo.width)//2, (card.height-logo.height)//2),
               logo.getchannel('A').point(lambda a: round(a * .76)))
    return card


def check_last_frame(path, card):
    """Decode through EOF so an extra black frame cannot pass as a logo."""
    import subprocess
    import numpy as np
    raw = subprocess.check_output([
        'ffmpeg', '-v', 'error', '-xerror', '-sseof', '-1.5', '-i', str(path),
        '-map', '0:v:0', '-vf', 'reverse', '-frames:v', '1',
        '-pix_fmt', 'gray', '-f', 'rawvideo', '-'])
    expected = np.asarray(card.convert('L'), dtype=float)
    actual = np.frombuffer(raw, dtype=np.uint8).reshape(expected.shape)
    if expected.max() < 20 or np.abs(actual-expected).sum() > .25*expected.sum():
        raise ValueError('Final frame must show the centered logo on black')
