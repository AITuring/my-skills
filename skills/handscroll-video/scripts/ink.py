"""Highlight photographed ink, in BGR, before captions and watermarks."""
import math


def validate_ink(shot):
    """Keep validation independent of the video dependencies."""
    if 'ink' not in shot:
        return
    ink = shot['ink']
    key = shot['id']

    def number(x):
        return type(x) in (int, float) and math.isfinite(x)

    def check(ok, message):
        if not ok:
            raise ValueError(f'{key}: ink {message}')

    check(isinstance(ink, dict), 'must be an object')
    check(type(ink.get('hold', False)) is bool, 'hold must be boolean')
    check(not ink.get('hold') or shot.get('zoom', 1) == 1, 'hold requires zoom 1')
    check(ink.get('mode', 'ink') in ('ink', 'seal', 'seal-gold'), 'invalid mode')
    size = ink.get('size', [1, 1])
    check(isinstance(size, list) and len(size) == 2 and
          all(number(x) and x > 0 for x in size), 'needs a positive reference size')
    for name, default, limit in [('lead', .33, 2), ('contrast', 32, 255),
                                 ('ceiling', 173, 255), ('dim', .48, 1), ('redness', 11, 255)]:
        value = ink.get(name, default)
        check(number(value) and 0 <= value <= limit, f'invalid {name}')
    cues = ink.get('cues')
    check(isinstance(cues, list) and cues, 'needs cues')
    n = len(shot['captions'])
    for cue in cues:
        check(isinstance(cue, dict), 'invalid cue')
        start, end = cue.get('from'), cue.get('to', n)
        check(type(start) is int and type(end) is int and 1 <= start <= end <= n,
              'use 1-based caption numbers, from <= to')
        polys = cue.get('polygons')
        check(isinstance(polys, list) and polys, 'needs polygons')
        for poly in polys:
            check(isinstance(poly, list) and len(poly) >= 3, 'needs at least three vertices')
            for pt in poly:
                check(isinstance(pt, list) and len(pt) == 2 and
                      all(number(v) and 0 <= v <= limit for v, limit in zip(pt, size)),
                      'vertex outside reference image')
            area = sum(x*v-y*u for (x,y),(u,v) in zip(poly, poly[1:]+poly[:1]))
            check(area != 0, 'zero-area polygon')


def active(shot, t, earliest, latest):
    """Return polygon layers and opacity. Overlap cues to retain preceding lines."""
    ink = shot['ink']
    subs = shot['subs']
    lead = ink.get('lead', .33)
    for cue in ink['cues']:
        a = subs[cue['from']-1][0]
        b = subs[cue.get('to', len(subs))-1][1]
        on, off = max(earliest, a-lead), min(latest, b+.20)
        if on <= t < off:
            # A zero lead or gap must not hide the first spoken frame.
            up = 1 if t >= a else (t-on)/min(.22, a-on)
            down = 1 if t <= b else (off-t)/(off-b)
            f = min(1, up, down)
            if f > 0:
                yield cue['polygons'], f*f*(3-2*f)


def paint(view, ink, layers, sx, sy, tx, ty):
    """Project full-image points with the camera, then isolate brush ink or seal pigment."""
    import cv2
    import numpy as np

    h, w = view.shape[:2]
    scale = np.array([sx, sy])/ink.get('size', [1, 1])
    mask = np.zeros((h, w), np.uint8)
    for polys, alpha in sorted(layers, key=lambda item: item[1]):
        for poly in polys:
            pts = np.rint(np.asarray(poly)*scale+[tx, ty]).astype(np.int32)
            # Separate fills preserve overlaps instead of creating even-odd holes.
            cv2.fillPoly(mask, [pts], round(255*alpha))
    x, y, bw, bh = cv2.boundingRect(mask)
    if not bw:
        return view
    u = w/1080
    pad = math.ceil(58*u)
    roi = np.s_[max(0,y-pad):y+bh+pad, max(0,x-pad):x+bw+pad]
    crop = view[roi]
    mode = ink.get('mode', 'ink')
    if mode == 'ink':
        # Red seals can be dark in grayscale but are bright in the red channel.
        red = crop[:,:,2].astype('f')
        k = 2*round(22*u)+1
        paper = cv2.GaussianBlur(cv2.dilate(red, np.ones((k,k),'uint8')), (0,0), 10*u)
        q = np.clip((paper-red-ink.get('contrast',32))/58, 0, 1)
        q *= np.clip((ink.get('ceiling',173)-red)/35, 0, 1)
    else:
        # Warm paper often has R > G > B. Measure excess red beyond that
        # slope, suppressing neutral black strokes even over a red impression.
        blue, green, red = cv2.split(crop.astype('f'))
        excess = np.minimum(red-green, red-2*green+blue)
        excess = cv2.GaussianBlur(excess, (0,0), max(.6, 1.4*u))
        q = np.clip((excess-ink.get('redness',11))/24, 0, 1)
        q *= np.clip((red-75)/60, 0, 1)
    q *= mask[roi] > 0
    _, labels, stats, _ = cv2.connectedComponentsWithStats(np.uint8(q > .045))
    q *= (stats[:,4] > max(1,round(16*u*u)))[labels]
    if not q.any():
        return view
    amount = mask[roi].astype('f')/255
    opacity = float(amount[q > 0].max())
    q *= amount
    glow = cv2.GaussianBlur(q,(0,0),(7 if mode == 'ink' else 4)*u)[:,:,None]
    out = cv2.convertScaleAbs(view, alpha=1-opacity*(1-ink.get('dim',.48)))
    if mode == 'seal':
        base = out[roi] + glow*np.float32([2,22,68])
        lit = np.float32([52,72,238]) + (red[:,:,None]-180)*.55
    else:
        base = out[roi] + glow*np.float32([2,50,91])
        if mode == 'seal-gold':
            lit = np.float32([143,219,255]) + (red[:,:,None]-180)*.55
        else:
            lit = np.float32([143,219,255]) + (crop.astype('f')-84)*.28
    out[roi] = np.clip(base+(lit-base)*q[:,:,None],0,255).astype('uint8')
    return out
