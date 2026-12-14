"""Offline Mandarin listening queue. ASR is a flag, never a decision."""
import argparse, json, re, wave
from pathlib import Path
import numpy as np
import sherpa_onnx as sh
from scipy.signal import resample_poly
from pypinyin import lazy_pinyin

def han(s):
    return ''.join(re.findall(r'[一-鿿]',s))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--asr',type=Path,required=True)
    a = p.parse_args()
    rec = sh.OfflineRecognizer.from_paraformer(paraformer=str(a.asr/'model.int8.onnx'),
        tokens=str(a.asr/'tokens.txt'),num_threads=3)
    rows = json.loads((a.out/'timeline.json').read_text(encoding='utf-8'))
    with wave.open(str(a.out/'voice.wav')) as w:
        for row in rows:
            start,end = [round(row[k]*w.getframerate()) for k in ('start','end')]
            w.setpos(start)
            y = np.frombuffer(w.readframes(end-start),'<i2').astype('f')/32768
            stream = rec.create_stream()
            stream.accept_waveform(16000,resample_poly(y,2,3))
            rec.decode_stream(stream)
            heard = stream.result.text
            text = ''.join(t for _,_,t in row['captions'])
            row['heard'] = heard
            row['review'] = lazy_pinyin(han(text)) != lazy_pinyin(han(heard)) or not 2.5<=row['cps']<=4.8
            if row['review']:
                print(row['id'],round(row['start'],2),text,'→',heard,flush=True)
    (a.out/'listen.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
    print(sum(r['review'] for r in rows),'of',len(rows),'flagged')

if __name__=='__main__':
    main()
