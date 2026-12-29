"""Plan and verify a reviewed, explicit list of artwork sources. No directory inference."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from archive import canonical, digest, emit, manifest, require, verify

RAW = {'.arw','.nef','.nrw','.cr2','.cr3','.raf','.orf','.rw2','.dng','.3fr','.fff','.iiq','.pef','.srw'}
JPG = {'.jpg','.jpeg'}


def read(p):
    return json.loads(canonical(Path(p).absolute()).read_text(encoding='utf8'))


def make_plan(a):
    review = read(a.review)
    roots = {canonical(p) for p in review['roots']}
    require(roots and all(p.is_dir() and p.name!='已修' and not p.is_mount()
                          and p!=Path.home() for p in roots), '只指定已核实的拍摄目录')
    title = review['artwork']
    require(title.strip() and not any(x in title for x in '/:\n\r\0'), '作品名无效')
    evidence=set()
    for u in a.usage:
        layer=read(u)
        paths=layer['sources']
        if a.move_used:
            for v in layer.get('basis',[]):
                require(v.get('path') in paths and v.get('path'), '旧计划缺原片路径，请核对来源')
                st=canonical(v['path']).stat()
                require((st.st_size,st.st_mtime_ns)==(v.get('bytes'),v.get('mtime_ns')),
                        f"拼接后原片已变化 {v['path']}")
        require(isinstance(paths,list) and all(isinstance(p,str) and Path(p).is_absolute()
                for p in paths), f'请先将素材编号或旧文件名还原成绝对路径 {u}')
        evidence.update(paths)
    used={r['path'] for r in review['files'] if r['status']=='used'}
    require(used and evidence==used, f'成片来源和入选表不符，检查差集 {sorted(used^evidence)}')
    require(a.move_used or a.trash_unused,'须指定至少一种已授权范围')
    doc=manifest(a.manifest)
    verify(doc,a.at)
    entries=[]
    seen=set()
    for r in review['files']:
        status=r['status']
        require(status in ('used','unused','hold','check') and r['reason'].strip(),r)
        p=Path(r['path'])
        require(p.is_absolute() and p.parent in roots and p.suffix.lower() in RAW|JPG|{'.png'},p)
        action='hold'
        if status=='used' and a.move_used:
            action='move'
        if status=='unused' and a.trash_unused:
            action='trash'
        for q in [p]+[Path(s) for s in r.get('companions',[])]:
            require(q.parent==p.parent and not q.name.startswith('.') and
                    q.stem.casefold()==p.stem.casefold() and
                    (q==p or q.suffix.lower()=='.xmp' or
                     (p.suffix.lower() in RAW and q.suffix.lower() in JPG)),q)
            key=str(q).casefold()
            require(key not in seen, f'重复路径 {q}')
            seen.add(key)
            entry=dict(src=str(q),primary=str(p),status=status,action=action,reason=r['reason'])
            if action!='hold':
                st=canonical(q).stat()
                require(st.st_nlink==1 and st.st_size>0 and q.is_file(),q)
                tag='已修' if action=='move' else f'{title}-未用原片-{q.parent.name}'
                folder=q.parent/tag
                if os.path.lexists(folder):
                    require(action=='move' and canonical(folder).is_dir(),folder)
                dest=folder/q.name
                require(not os.path.lexists(dest),f'目标冲突 {dest}')
                entry.update(dst=str(dest),bytes=st.st_size,device=st.st_dev,
                             mtime=st.st_mtime_ns,sha256=digest(q))
            entries.append(entry)
    keep={str(a.at/f['name']).casefold() for f in doc['files']}
    require(not seen.intersection(keep),'成片或记录被列为源片')
    plan=dict(artwork=title,at=str(a.at),finals=doc,entries=entries)
    emit(a.plan,plan)
    print('原片',dict(Counter(t['action'] for t in entries if t['src']==t['primary'])))
    print('含明确配套',dict(Counter(t['action'] for t in entries)))
    print('计划 SHA-256',digest(a.plan.absolute()))


def check(t,p,before=False):
    st=canonical(p).stat()
    require(st.st_dev==t['device'] and st.st_size==t['bytes'] and st.st_nlink==1
            and (not before or st.st_mtime_ns==t['mtime']) and digest(p,True)==t['sha256'],p)


def run(plan,log,native):
    actions=[t for t in plan['entries'] if t['action']!='hold']
    groups=defaultdict(set)
    for t in actions:
        p,q=Path(t['src']),Path(t['dst'])
        tag='已修' if t['action']=='move' else plan['artwork']+'-未用原片-'+p.parent.name
        require(t['action'] in ('move','trash') and q==p.parent/tag/p.name
                and q.parent.parent==p.parent and not os.path.lexists(q),q)
        if t['action']=='trash':
            require(t['status']=='unused' and not os.path.lexists(q.parent),q.parent)
            groups[q.parent].add(q.name)
        else:
            require(t['status']=='used' and (not os.path.lexists(q.parent)
                    or canonical(q.parent).is_dir()),q.parent)
        check(t,p,True)
    def event(*row):
        csv.writer(log).writerow(row)
        log.flush()
        os.fsync(log.fileno())
    event('状态','原路径或分组','目标或系统返回位置','SHA-256 或文件数')
    created=set()
    for t in sorted(actions,key=lambda t:t['action']):
        p,q=Path(t['src']),Path(t['dst'])
        if q.parent not in created:
            q.parent.mkdir(exist_ok=t['action']=='move')
            created.add(q.parent)
        require(canonical(q.parent).stat().st_dev==t['device'] and not os.path.lexists(q),q)
        check(t,p,True)
        event('即将移动',str(p),str(q),t['sha256'])
        native('move',p,q)
        require(not os.path.lexists(p),p)
        check(t,q)
        event('已修' if t['action']=='move' else '待移至废纸篓',str(p),str(q),t['sha256'])
    if groups:
        verify(plan['finals'],Path(plan['at']))
    for folder,names in groups.items():
        for t in actions:
            if Path(t['dst']).parent==folder:
                check(t,Path(t['dst']))
        got={f.name for f in canonical(folder).iterdir()}
        require(names<=got and got-names<={'._'+n for n in names},f'分组出现额外或缺失文件 {folder}')
        event('即将移至废纸篓',str(folder),'',len(names))
        target=native('trash',folder)
        require(not os.path.lexists(folder),folder)
        event('已移至废纸篓',str(folder),target,len(names))


def report(doc,journal,output):
    with journal.open(encoding='utf-8-sig',newline='') as stream:
        events=list(csv.reader(stream))[1:]
    moved={src:dst for status,src,dst,_ in events if status in ('已修','待移至废纸篓')}
    trashed={src:dst for status,src,dst,_ in events if status=='已移至废纸篓'}
    rows=[]
    for t in doc['entries']:
        original=t['src']
        action=t['action']
        dest=original
        status='原位保留'
        if action!='hold':
            require(moved.get(original)==t['dst'] and not os.path.lexists(original),original)
            q=Path(t['dst'])
            if action=='move':
                require(q.is_file() and q.stat().st_size==t['bytes'],q)
                dest=str(q)
                status='已修'
            else:
                folder=trashed[str(q.parent)]
                require(not os.path.lexists(q.parent),q.parent)
                dest=str(Path(folder)/q.name) if folder!='TRASHED' else '系统未返回路径'
                status='系统废纸篓'
        rows.append([t['primary'],t['status'],t['reason'],original,status,dest,
                     t.get('bytes',''),t.get('sha256','')])
    with output.open('x',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['主片原路径','分类','依据','文件原路径','操作结果','整理后位置或系统返回路径','字节数','SHA-256'])
        writer.writerows(rows)


def apply(a):
    require(sys.platform=='darwin','仅支持 macOS 原生移动和废纸篓')
    raw=canonical(a.plan.absolute()).read_bytes()
    import hashlib
    require(hashlib.sha256(raw).hexdigest()==a.sha256,'计划摘要不符')
    doc=json.loads(raw)
    expected={t['action'] for t in doc['entries']}-{'hold'}
    flags={k for k,v in [('move',a.move_used),('trash',a.trash_unused)] if v}
    require(expected and expected==flags,'授权范围与实际动作不一致')
    verify(doc['finals'],Path(doc['at']))
    require(not os.path.lexists(a.report) and a.report.resolve()!=a.journal.resolve()
            and a.report.parent.is_dir(),a.report)
    with tempfile.TemporaryDirectory() as w:
        helper=Path(w)/'files'
        subprocess.run(['/usr/bin/clang','-framework','Foundation',str(Path(__file__).with_name('files.m')),
                        '-o',str(helper)],check=True)
        def native(*args):
            return subprocess.check_output([helper,*args],text=True).strip()
        with a.journal.open('x',encoding='utf-8-sig',newline='') as log:
            run(doc,log,native)
    report(doc,a.journal,a.report)
    print('已核对',a.journal,a.report)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(required=True)
    for verb in ('plan','apply'):
        p=sub.add_parser(verb)
        p.add_argument('plan',type=Path)
        p.add_argument('--move-used',action='store_true')
        p.add_argument('--trash-unused',action='store_true')
        if verb=='plan':
            p.add_argument('--review',type=Path,required=True)
            p.add_argument('--usage',nargs='+',type=Path,required=True)
            p.add_argument('--manifest',type=Path,required=True)
            p.add_argument('--at',type=Path,required=True)
            p.set_defaults(fn=make_plan)
        else:
            p.add_argument('--journal',type=Path,required=True)
            p.add_argument('--sha256',required=True)
            p.add_argument('--report',type=Path,required=True)
            p.set_defaults(fn=apply)
    args=parser.parse_args()
    args.fn(args)
