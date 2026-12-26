"""Render portrait scroll video, narration, chapters and SRT from one storyboard."""
import argparse, math, subprocess as sp
from functools import lru_cache
from plan import read, Path, PROFILE
from timeline import build
from endcard import closing_card, check_last_frame, SECONDS
from ink import active, paint

def clamp(t,lo=0,hi=1):
    return min(hi,max(lo,t))

def ease(t):
    t = clamp(t)
    return t*t*(3-2*t)

def video_assets(data, base, width):
    from PIL import Image, ImageFont
    u = width/1080
    font = base/data.get('font', PROFILE/'zq.ttf')
    label = base/data.get('label_font', font)
    for path in (font, label):
        if not path.is_file():
            raise FileNotFoundError(f'Missing required font: {path}')
        print('Font:', ImageFont.truetype(str(path), 32).getname(), path)
    opacity = data.get('opacity', .23)
    if not 0 < opacity <= 1:
        raise ValueError('Watermark opacity must be in (0,1]')
    with Image.open(base/data.get('watermark', PROFILE/'watermark.png')) as src:
        wm = src.convert('RGBA')
        if src.format != 'PNG' or wm.getchannel('A').getextrema()[0] == 255:
            raise ValueError('Use a transparent watermark PNG')
    card = closing_card(wm, width)
    wm.thumbnail((round(184*u),round(144*u)),Image.Resampling.LANCZOS)
    wm.putalpha(wm.getchannel('A').point(lambda x:round(x*opacity)))
    if not wm.getbbox():
        raise ValueError('Invisible watermark')
    return str(label), str(font), wm, card

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan',type=Path)
    p.add_argument('out',type=Path,help='Fresh output directory')
    p.add_argument('--width',type=int,default=1080)
    p.add_argument('--fps',type=int,default=24)
    p.add_argument('--cache',type=Path)
    p.add_argument('--audio-only',action='store_true')
    a = p.parse_args()
    data = read(a.plan)
    base = a.plan.resolve().parent
    if a.width%10 or a.width<320 or not 1<=a.fps<=60:
        p.error('Width must be a multiple of 10 >= 320, fps must be 1..60')
    if a.out.exists() and any(a.out.iterdir()):
        p.error('Choose a new output directory to preserve previous renders')
    if not a.audio_only:
        assets = video_assets(data,base,a.width)
    a.out.mkdir(exist_ok=True,parents=True)
    closing = 0 if a.audio_only else SECONDS*a.fps
    frames = build(data,base,a.cache or base/'speech',a.out,a.fps,closing)
    if not a.audio_only:
        movie(data,base,a.out,a.width,a.fps,frames,assets)
    print(a.out,frames,'frames,',round(frames/a.fps,3),'s')

def movie(data,base,out,W,fps,frames,assets):
    import cv2
    import numpy as np
    from PIL import Image,ImageDraw,ImageFont
    H,A = W*8//5,round(W*1406/1080)
    u = W/1080
    body = frames - SECONDS*fps
    duration = body/fps
    src = cv2.imread(str(base/data['image']),cv2.IMREAD_COLOR)
    if src is None:
        raise ValueError('Cannot decode source image')
    h,w = src.shape[:2]
    span = W*h/(A*w)
    left,right = data.get('bounds',[0,1])
    if span>right-left+1e-7:
        raise ValueError('Use a wider handscroll source')
    shots = data['shots']
    # Limit the working bitmap to the largest useful scale; warp only visible pixels.
    # Retain normalized source coordinates even for a regional pilot.
    xbase = max(0,int(left*w)-1)
    src = src[:,xbase:min(w,math.ceil(right*w)+1)]
    fraction = src.shape[1]/w
    origin = xbase/w
    scale = min(1,A*max(s.get('zoom',1) for s in shots)/h)
    if scale<1:
        src = cv2.resize(src,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
    h,w = src.shape[:2]
    w = w/fraction
    rtl = data.get('direction','rtl')=='rtl'
    start,end = right-span/2,left+span/2
    if not rtl:
        start,end = end,start
    knots = [(0,start)]
    for index, s in enumerate(shots):
        cx = clamp(s.get('center',s['at'][0]),left+span/2,right-span/2)
        if s.get('ink', {}).get('hold'):
            # Dwell while reading. The pan to this passage belongs in the gap.
            prev = shots[index-1]['end'] if index else 0
            arrive = max(prev, s['start']-s['ink'].get('lead', .33))
            knots.extend([(arrive, cx), (s['end'], cx)])
        else:
            knots.append(((s['start']+s['end'])/2,cx))
    knots.append((duration,end))
    for (t0,x0),(t1,x1) in zip(knots,knots[1:]):
        if t1 <= t0:
            continue
        speed = (x1-x0)/(t1-t0)/span
        if abs(speed)>.125 or (speed if rtl else -speed)>.005:
            print(f'Check camera at {t0:.1f}s: {speed:+.3f} view widths/sec',flush=True)
    label_font, subtitle_font, wm, card = assets
    paper,gold = '#fff7e2','#f7d89f'
    @lru_cache(256)
    def sprite(text,number=None,label=False):
        size = round((49 if label else 45)*u)
        margin = round(12*u)
        extra = round(66*u) if number is not None else 0
        while True:
            font = ImageFont.truetype(label_font if label else subtitle_font,size)
            tw = math.ceil(font.getlength(text))
            if tw+extra<=W*.90:
                break
            size -= 1
            if size<round(34*u):
                raise ValueError('Split long text: '+text)
        sw = tw+extra+2*margin
        sh = round((88 if label else 75)*u)
        im = Image.new('RGBA',(sw,sh))
        d = ImageDraw.Draw(im)
        y = sh*.44 if label else sh*.5
        if extra:
            x = margin+round(25*u)
            r = round(25*u)
            d.rounded_rectangle((x-r,y-r,x+r,y+r),radius=2,fill='#923c27',outline=gold,width=max(1,round(u)))
            d.text((x,y),str(number).zfill(2),font=ImageFont.truetype(label_font,round(29*u)),fill=paper,anchor='mm')
        d.text((extra+margin,y),text,font=font,fill=paper,anchor='lm',stroke_width=max(1,round(2*u)),
               stroke_fill=(47,28,16,210))
        if label:
            d.line((margin,sh-3,sw-margin,sh-3),fill=gold,width=max(1,round(2*u)))
        return im
    def overlay(im,layer,x,y,opacity=1):
        if opacity<1:
            layer = layer.copy()
            layer.putalpha(layer.getchannel('A').point(lambda v:round(v*opacity)))
        im.paste(layer,(round(x-layer.width/2),round(y-layer.height/2)),layer)
    def draw(t,i,j):
        s = shots[i]
        a,b = s['start'],s['end']
        t0,x0 = knots[j]
        t1,x1 = knots[j+1]
        f = (t-t0)/(t1-t0)
        cx = x0+(x1-x0)*(.65*f+.35*ease(f))
        z = s.get('zoom',1)
        dwell = min(1.8,(b-a)*.40)
        q = ease(min(t-a,b-t)/dwell) if z>1 else 0
        zoom = 1+(z-1)*q
        fx,fy = s.get('focus',s['at'])
        # Interpolate the view rectangle; keep the vertical limits uncropped at 1x.
        ratio = (1-1/zoom)/(1-1/z) if z>1 else 0
        cx += ratio*(clamp(fx,left+span/(2*z),right-span/(2*z))-cx)
        cy = .5+ratio*(clamp(fy,.5/z,1-.5/z)-.5)
        sx,sy = W*zoom/span,A*zoom
        tx,ty = W/2-cx*sx,A/2-cy*sy
        # Keep each input tile below OpenCV's 32767-pixel remap limit on long scrolls.
        ix = max(0,math.floor((-tx/sx-origin)*w)-2)
        ex = min(src.shape[1],math.ceil(((W-tx)/sx-origin)*w)+2)
        mat = np.array([[sx/w,0,tx+(origin+ix/w)*sx],[0,sy/h,ty]])
        view = cv2.warpAffine(src[:,ix:ex],mat,(W,A),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        # During silence, finish the previous highlight before leading the next.
        for idx in ([i-1, i] if i and t < a else [i]):
            shot = shots[idx]
            if "ink" not in shot:
                continue
            prev = shots[idx-1]["end"] if idx else 0
            nxt = shots[idx+1] if idx+1 < len(shots) else None
            stop = nxt["start"] if nxt else duration
            if nxt and "ink" in nxt:
                stop = max(shot["end"], stop-nxt["ink"].get("lead", .33))
            layers = list(active(shot, t, prev, stop))
            if layers:
                view = paint(view, shot["ink"], layers, sx, sy, tx, ty)
        im = Image.new('RGB',(W,H),'#2f231c')
        im.paste(Image.fromarray(cv2.cvtColor(view,cv2.COLOR_BGR2RGB)))
        overlay(im,wm,W*(.5+.35*math.sin(.177*t-.6)+.023*math.sin(.31*t)),
                A*(.5+.36*math.sin(.227*t+1.1)+.045*math.sin(.126*t)))
        if a<=t<b:
            px,py = s['at'][0]*sx+tx,s['at'][1]*sy+ty
            if s.get('label') and not (8*u<px<W-8*u and 8*u<py<A-8*u) and not s.get('_warn'):
                print(f"Check label {s['id']} off-screen at {t:.2f}s",flush=True)
                s['_warn'] = True
            if s.get('label') and 8*u<px<W-8*u and 8*u<py<A-8*u:
                label = sprite(s['label'],s.get('number'),True)
                dx,dy = s.get('offset',[0,-.14 if py>A*.22 else .14])
                lx = clamp(px+dx*W,label.width/2+10*u,W-label.width/2-10*u)
                ly = clamp(py+dy*A,label.height/2+18*u,A-label.height/2-18*u)
                tip = ly+label.height/2-3 if ly<py else ly-label.height/2+3
                fade = ease(min(t-a,b-t)/.32)
                d = ImageDraw.Draw(im,'RGBA')
                for color,width in [((49,29,13,150),4),((247,216,159,255),2)]:
                    d.line((lx,tip,px,py),fill=(*color[:3],round(color[3]*fade)),width=max(1,round(width*u)))
                r = 9*u
                d.ellipse((px-r,py-r,px+r,py+r),fill=(144,55,25,round(255*fade)),
                          outline=(255,233,178,round(255*fade)),width=max(1,round(2*u)))
                overlay(im,label,lx,ly,fade)
            for l,r,text in s['subs']:
                if l<=t<r:
                    overlay(im,sprite(text),W/2,1470*u,ease(min(t-l,r-t)/.075))
                    break
        return im
    cmd = ['ffmpeg','-nostdin','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}',
           '-r',str(fps),'-i','pipe:0','-i',str(out/'voice.m4a'),'-f','ffmetadata','-i',str(out/'chapters.txt'),
           '-map','0:v','-map','1:a','-map_chapters','2','-c:v','libx264','-crf','21','-preset','veryfast',
           '-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(out/'film.mp4')]
    with sp.Popen(cmd,stdin=sp.PIPE) as proc:
        i = j = 0
        fade = min(.72, max(0, duration-shots[-1]['end']))
        for k in range(body):
            t = k/fps
            while j+2<len(knots) and t>=knots[j+1][0]:
                j += 1
            while i+1<len(shots) and t>=shots[i]['end']:
                i += 1
            frame = draw(t,i,j)
            if fade and t >= duration-fade:
                gain = ease((duration-t)/fade)
                frame = frame.point(lambda x: round(x*gain))
            proc.stdin.write(frame.tobytes())
        still = card.tobytes()
        for _ in range(SECONDS*fps):
            proc.stdin.write(still)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('Encoding failed')
    sp.run(['ffmpeg','-v','error','-xerror','-i',str(out/'film.mp4'),'-map','0:v','-map','0:a',
            '-f','null','-'],check=True)

    check_last_frame(out/"film.mp4", card)


if __name__=='__main__':
    main()
