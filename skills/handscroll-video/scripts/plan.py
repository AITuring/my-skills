"""Shared storyboard checks and content-based audio cache."""
import json, re, hashlib
from ink import validate_ink
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / 'assets'

def read(plan):
    data = json.loads(plan.read_text(encoding='utf-8'))
    seen = set()
    lo, hi = data.get('bounds',[0,1])
    if not 0<=lo<hi<=1 or data.get('direction','rtl') not in ('rtl','ltr') or data.get('tail',1.6)<0:
        raise ValueError('Invalid bounds, direction or tail')
    for s in data['shots']:
        key = s['id']
        if not re.fullmatch(r'[a-zA-Z0-9_-]+', key) or key in seen:
            raise ValueError(f'Invalid or duplicated id: {key}')
        seen.add(key)
        if 'label' in s and not isinstance(s['label'],str):
            raise ValueError(f'{key}: use a string label')
        parts = s['captions']
        if not isinstance(parts, list) or not parts or any(not p.strip() or '\n' in p for p in parts):
            raise ValueError(f'{key}: captions must be a non-empty array of single lines')
        validate_ink(s)
        if not s.get('spoken'):
            s['spoken'] = ''.join(t if i==len(parts)-1 or t[-1] in '。，、！？；：…' else t+'，' for i,t in enumerate(parts))
        for pt in ['at', 'focus']:
            if pt in s or pt == 'at':
                if len(s[pt]) != 2 or any(not 0 <= x <= 1 for x in s[pt]):
                    raise ValueError(f'{key}: {pt} requires normalized [x,y]')
        if not 1 <= s.get('zoom', 1) <= 5 or s.get('gap',0) < 0:
            raise ValueError(f'{key}: invalid zoom or gap')
    if not seen:
        raise ValueError('Empty storyboard')
    return data

def reference(data, folder):
    if 'reference' in data:
        p = folder/data['reference']
        text = data['reference_text']
    else:
        p = ASSETS/'youth.wav'
        text = (ASSETS/'youth.txt').read_text(encoding='utf-8').strip()
    return p, text, hashlib.sha256(p.read_bytes()+text.encode()).hexdigest()

def audio_path(folder, cache, s, ref):
    if 'audio' in s:
        return folder/s['audio']
    key = [ref, s['spoken'], s.get('take',0), 'mlx-base-1.7b-4bit-v1']
    tag = hashlib.sha256(json.dumps(key).encode()).hexdigest()[:16]
    return cache/(s['id']+'-'+tag+'.wav')
