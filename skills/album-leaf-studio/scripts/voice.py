"""Render an ordered spoken/caption plan with local MLX Qwen3-TTS Base."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import wave

import numpy as np

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
SR = 24000


def save(path, samples):
    tmp = path.with_suffix('.part')
    with wave.open(str(tmp), 'wb') as stream:
        stream.setparams((1, 2, SR, 0, 'NONE', ''))
        stream.writeframes((np.clip(samples, -.995, .995)*32767).astype('<i2').tobytes())
    tmp.replace(path)


def take(path, tighten):
    with wave.open(str(path)) as stream:
        if stream.getparams()[:3] != (1, 2, SR):
            raise ValueError(f'Expected mono 24 kHz PCM16: {path}')
        x = np.frombuffer(stream.readframes(stream.getnframes()), '<i2') / 32768.
    frames = x[:len(x)//240*240].reshape(-1, 240)
    active = np.flatnonzero(np.mean(frames**2, axis=1) > .009**2)
    if not len(active):
        raise ValueError(f'Silent take: {path}')
    x = x[max(0, active[0]-5)*240:(active[-1]+9)*240].copy()
    if tighten:
        # Keep quiet consonants at each end of a pause. Only shorten internal silence.
        frames = x[:len(x)//240*240].reshape(-1, 240)
        loud = np.flatnonzero(np.mean(frames**2, axis=1) > .004**2)
        for left, right in reversed(list(zip(loud, loud[1:]))):
            if right-left > 25:
                a, b = (left+10)*240, (right-10)*240
                ramp = np.linspace(0, 1, 120)
                x[a-120:a] *= 1-ramp
                x[b:b+120] *= ramp
                x = np.concatenate((x[:a], x[b:]))
    n = min(360, len(x)//2)
    x[:n] *= np.linspace(0, 1, n)
    x[-n:] *= np.linspace(1, 0, n)
    return x * min(.105 / np.sqrt(np.mean(x*x)), .98 / np.max(abs(x)))


def stamp(sample):
    sec, ms = divmod(round(sample * 1000 / SR), 1000)
    return f'{sec//3600:02}:{sec//60%60:02}:{sec%60:02},{ms:03}'


def synth(jobs, model_path, ref, text):
    if not model_path or not (Path(model_path)/'config.json').is_file():
        raise ValueError('Provide a local MLX Qwen3-TTS Base directory via --model or QWEN3_TTS_BASE')
    os.environ.update(HF_HUB_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
    import mlx.core as mx
    from mlx_audio.tts.utils import load
    model = load(str(Path(model_path).resolve()))
    for row, dest in jobs:
        mx.random.seed(int(dest.stem[-7:], 16))
        result = next(iter(model.batch_generate(
            texts=[row['spoken']], ref_audio=str(ref.resolve()), ref_text=text,
            lang_code='chinese', temperature=.63, top_k=45, top_p=.94,
            verbose=False, max_tokens=max(160, len(row['spoken'])*7+60))))
        x = np.asarray(result.audio).reshape(-1)
        if result.sample_rate != SR or len(x) < 4800 or not np.isfinite(x).all() or abs(x).max() < .01:
            raise ValueError(f"Check take {row['id']}")
        save(dest, x)
        print(dest.name, round(len(x)/SR, 2), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--model', default=os.getenv('QWEN3_TTS_BASE'))
    p.add_argument('--only', nargs='+', help='Generate selected WAV takes without touching the mix')
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    rows = json.loads(a.plan.read_text(encoding='utf8'))
    ref = ASSETS/'b.wav'
    text = (ASSETS/'b.txt').read_text(encoding='utf8').strip()
    base = hashlib.sha256(ref.read_bytes()+text.encode()).hexdigest()
    seen, paths, jobs = set(), [], []
    if not rows:
        p.error('Empty plan')
    for r in rows:
        k = r['id']
        if k in seen or not re.fullmatch(r'[\w-]+', k) or not r['caption'].strip():
            p.error(f'Invalid or duplicate shot: {k}')
        seen.add(k)
        if not 0 <= r.get('gap', .18) <= 30:
            p.error(f'Invalid gap: {k}')
        prev = 0
        for t, caption in r.get('more', []):
            if not t > prev or not caption.strip():
                p.error(f'Invalid caption offset: {k}')
            prev = t
        if r.get('audio'):
            dest = a.plan.parent / r['audio']
            if not dest.is_file():
                raise FileNotFoundError(dest)
        else:
            if not r['spoken'].strip():
                p.error(f'Empty speech: {k}')
            spec = [base, r['spoken'], r.get('take', 1), a.model, 'B-v1']
            tag = hashlib.sha256(json.dumps(spec).encode()).hexdigest()[:16]
            dest = a.output/'takes'/f'{k}-{tag}.wav'
            if not dest.is_file() and (not a.only or k in a.only):
                jobs.append((r, dest))
        paths.append(dest)
    if a.only and set(a.only)-seen:
        p.error('Unknown id')
    print(len(rows), 'shots,', len(jobs), 'new takes')
    if a.check:
        return
    (a.output/'takes').mkdir(parents=True, exist_ok=True)
    if jobs:
        synth(jobs, a.model, ref, text)
    if a.only:
        for row, path in zip(rows, paths):
            if row['id'] in a.only:
                print(path)
        return
    parts = [np.zeros(3600)]
    cursor, cues, timeline = 3600, [], []
    for row, path in zip(rows, paths):
        x = take(path, row.get("tighten", not row.get("audio")))
        end = cursor + len(x)
        timeline.append(dict(id=row['id'], start=cursor/SR, end=end/SR, file=path.name))
        for t, label in [[0, row['caption']], *row.get('more', [])]:
            at = cursor + round(t*SR)
            if at >= end or (cues and stamp(at)==stamp(cues[-1][0])):
                raise ValueError(f"Retune caption offset for {row['id']}")
            cues.append((at, label))
        gap = round(row.get('gap', .18)*SR)
        parts.extend([x, np.zeros(gap)])
        cursor = end + gap
    srt = ''.join(f'{j+1}\n{stamp(t)} --> {stamp(cues[j+1][0] if j+1<len(cues) else end)}\n{s}\n\n'
                  for j, (t, s) in enumerate(cues))
    save(a.output/'voice.wav', np.concatenate(parts))
    (a.output/'voice.srt').write_text(srt, encoding='utf8')
    (a.output/'timeline.json').write_text(json.dumps(timeline, ensure_ascii=False, indent=2), encoding='utf8')


if __name__ == '__main__':
    main()
