"""Build sample-accurate narration, captions and chapter boundaries."""
import wave, re, json, subprocess as sp
import numpy as np
from plan import reference, audio_path

SR = 24000

def energy(y):
    return np.sqrt(np.mean(y[:len(y)//240*240].reshape(-1,240)**2,axis=1))

def voice(path, count, target):
    with wave.open(str(path)) as w:
        if (w.getnchannels(),w.getsampwidth(),w.getframerate()) != (1,2,SR):
            raise ValueError(f'{path} needs mono 24 kHz PCM16 WAV')
        y = np.frombuffer(w.readframes(w.getnframes()),'<i2').astype('f')/32768
    if len(y)<4800 or abs(y).max()<.002:
        raise ValueError(f'Check silent or very short audio: {path}')
    e = energy(y)
    a,b = np.flatnonzero(e>max(.0007,e.max()*.009))[[0,-1]]
    y = y[max(0,a*240-1550):b*240+2550].copy()
    if target and count*SR/len(y)>target:
        ratio = max(.91,target*len(y)/(SR*count))
        raw = sp.check_output(['ffmpeg','-v','error','-f','f32le','-ar','24000','-ac','1',
            '-i','pipe:','-af',f'atempo={ratio}','-f','f32le','pipe:'],input=y.astype('<f4').tobytes())
        y = np.frombuffer(raw,'<f4').copy()
    e = energy(y)
    y *= min(.086/np.sqrt(np.mean(e[e>e.max()*.047]**2)),.84/abs(y).max())
    fade = np.linspace(0,1,240)
    y[:240] *= fade
    y[-240:] *= fade[::-1]
    return y

def splits(y,s):
    parts = s['captions']
    if 'cuts' in s:
        cuts = [0,*s['cuts'],len(y)/SR]
        if len(cuts)!=len(parts)+1 or any(b-a<.15 for a,b in zip(cuts,cuts[1:])):
            raise ValueError('Invalid subtitle cuts: '+s['id'])
        return cuts
    q = np.log10(np.maximum(energy(y),.0002))
    weights = np.array([len(p) for p in parts])
    gap = min(65,len(q)//(len(parts)+1))
    nodes = [0]
    for j,m in enumerate((np.cumsum(weights)/weights.sum())[:-1]):
        t = np.arange(nodes[-1]+gap,len(q)-gap*(len(parts)-j-1)+1)
        goal = m*len(q)
        score = np.convolve(q,np.ones(9)/9,'same')[t]+1.45*((t-goal)/max(26,len(q)*.10))**2
        nodes.append(int(t[score.argmin()]))
    return [x/100 for x in nodes]+[len(y)/SR]

def stamp(t):
    ms = round(t*1000)
    return f'{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}'

def build(data,folder,cache,out,fps,closing=0):
    digest = reference(data,folder)[2]
    shots = data['shots']
    lines,chapters,report = [],[],[]
    n = 0
    with wave.open(str(out/'voice.wav'),'wb') as mix:
        mix.setparams((1,2,SR,0,'NONE','NONE'))
        for i,s in enumerate(shots):
            path = audio_path(folder,cache,s,digest)
            chars = len(re.findall(r'[一-鿿]',s['spoken']))
            y = voice(path,chars,data.get('target_cps',0 if 'audio' in s else 4.3))
            gap = s.get('gap',.9 if not i else 1.18 if s.get('chapter') else
                        .42 if s.get('label')==shots[i-1].get('label') else .98)
            silence = round(gap*SR)
            mix.writeframes(bytes(2*silence))
            n += silence
            a = s['start'] = n/SR
            if s.get('chapter'):
                chapters.append((round((a-gap/2)*1000) if i else 0,s['chapter']))
            marks = splits(y,s)
            s['subs'] = [[a+l,a+r,text] for l,r,text in zip(marks,marks[1:],s['captions'])]
            lines.extend(s['subs'])
            n += len(y)
            s['end'] = n/SR
            mix.writeframes((y*32767).astype('<i2').tobytes())
            report.append(dict(id=s['id'],start=a,end=n/SR,cps=round(chars*SR/len(y),2),
                               audio=path.name,captions=s['subs']))
        frames = int(np.ceil((n/SR+data.get('tail',1.6))*fps)) + closing
        mix.writeframes(bytes(2*(round(frames*SR/fps)-n)))
    (out/'timeline.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'subtitles.srt').write_text(''.join(f'{i+1}\n{stamp(a)} --> {stamp(b)}\n{t}\n\n'
        for i,(a,b,t) in enumerate(lines)),encoding='utf-8')
    with (out/'chapters.txt').open('w',encoding='utf-8') as f:
        f.write(';FFMETADATA1\n')
        for (a,title),(b,_) in zip(chapters,chapters[1:]+[(round(1000*frames/fps),'')]):
            title = re.sub(r'([\\#;=])',r'\\\1',title.replace('\n',' '))
            f.write(f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={a}\nEND={b}\ntitle={title}\n')
    # Keep voice.wav as a time-aligned premaster for retouches.
    master = ('highpass=f=60,acompressor=threshold=0.153:ratio=1.5:attack=15:release=140:makeup=1.1,'
              'volume=1.97,alimiter=limit=.805:level=false:latency=true')
    sp.run(['ffmpeg','-y','-v','error','-i',str(out/'voice.wav'),'-af',master,'-c:a','aac','-b:a','144k',
            str(out/'voice.m4a')],check=True)
    return frames
