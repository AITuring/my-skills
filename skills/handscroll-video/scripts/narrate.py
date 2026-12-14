"""Generate missing Qwen3-TTS takes with an offline MLX Base model."""
import os, argparse, wave, hashlib
from plan import read, reference, audio_path, Path

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan',type=Path)
    p.add_argument('--model',default=os.getenv('QWEN3_TTS_BASE'))
    p.add_argument('--batch',type=int,default=5)
    p.add_argument('--only',nargs='+',help='Shot ids for a pilot or retake')
    p.add_argument('--cache',type=Path)
    a = p.parse_args()
    base = a.plan.resolve().parent
    cache = a.cache or base/'speech'
    data = read(a.plan)
    wav, reftext, digest = reference(data,base)
    jobs = []
    if a.only and set(a.only)-{s['id'] for s in data['shots']}:
        p.error('Unknown shot id')
    for s in data['shots']:
        if a.only and s['id'] not in a.only:
            continue
        dest = audio_path(base,cache,s,digest)
        if not dest.is_file():
            if 'audio' in s:
                raise FileNotFoundError(dest)
            jobs.append((s['spoken'],dest))
    print('New takes:',len(jobs),flush=True)
    if not jobs:
        return
    if a.batch < 1 or not a.model or not (Path(a.model)/'config.json').is_file():
        p.error('Provide --model pointing to a local Qwen3-TTS MLX Base directory and --batch >= 1')
    cache.mkdir(parents=True,exist_ok=True)
    os.environ.update(HF_HUB_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    import numpy as np
    import mlx.core as mx
    from mlx_audio.tts.utils import load
    model = load(str(Path(a.model).resolve()))
    jobs.sort(key=lambda it: -len(it[0]))
    for i in range(0,len(jobs),a.batch):
        group = jobs[i:i+a.batch]
        mx.random.seed(int(hashlib.sha256('|'.join(f.name for _,f in group).encode()).hexdigest()[:7],16))
        results = model.batch_generate(texts=[t for t,_ in group],ref_audio=str(wav.resolve()),
            ref_text=reftext,lang_code='chinese',temperature=.68,top_k=45,top_p=.94,
            verbose=False,max_tokens=len(group[0][0])*6+55)
        for r in results:
            _,dest = group[r.sequence_idx]
            x = np.asarray(r.audio,dtype='f').reshape(-1)
            if r.sample_rate != 24000 or len(x)<4800 or not np.isfinite(x).all() or abs(x).max()<.002:
                raise ValueError(f'Check take {dest}')
            tmp = dest.with_suffix('.part')
            with wave.open(str(tmp),'wb') as out:
                out.setparams((1,2,24000,0,'NONE','NONE'))
                out.writeframes((np.clip(x,-.999,.999)*32767).astype('<i2').tobytes())
            tmp.replace(dest)
            print(dest,round(len(x)/24000,2),flush=True)
    if any(not f.is_file() for _,f in jobs):
        raise RuntimeError('Some takes were missing. Re-run to resume.')

if __name__=='__main__':
    main()
