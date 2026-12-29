"""Seal selected deliverables, copy without overwrite, verify by rereading."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import zipfile


def require(ok, msg):
    if not ok:
        raise ValueError(str(msg))


def canonical(p):
    p = Path(p)
    require(p.is_absolute() and p == p.resolve(strict=True), f"路径不存在或含链接、回退段 {p}")
    if p.parts[:2] == ('/', 'Volumes'):
        require(len(p.parts) > 2 and Path(*p.parts[:3]).is_mount(), f"外盘未挂载 {p}")
    return p


def digest(p, fresh=False):
    p = canonical(p)
    st = p.stat()
    require(p.is_file() and st.st_size > 0, f"空文件或类型错误 {p}")
    h = hashlib.sha256()
    with p.open('rb',buffering=0) as f:
        if fresh and sys.platform == 'darwin':
            fcntl.fcntl(f.fileno(),getattr(fcntl,'F_NOCACHE',48),1)
        while chunk := f.read(4 << 20):
            h.update(chunk)
    end = p.stat()
    require((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns) ==
            (end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns), f"读取中文件变化 {p}")
    return h.hexdigest()


def emit(p, obj):
    with Path(p).open('x',encoding='utf8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2)
        f.flush()
        os.fsync(f.fileno())


def validate(doc):
    seen = set()
    for item in doc['files']:
        s = item['name']
        p = Path(s)
        require(s == str(p) and p.parts and not p.is_absolute() and '..' not in p.parts
                and s.casefold() not in seen and not p.name.startswith('.')
                and p.suffix.lower() != '.part', f"清单路径重复或不安全 {s}")
        seen.add(s.casefold())
        require(item['type'] in ('image','record') and item['size'] > 0 and
                re.fullmatch('[0-9a-f]{64}',item['sha256']), s)
        if item['type']=='image':
            require(p.suffix.lower() in ('.jpg','.jpeg','.tif','.tiff'),s)
    require(any(i['type']=='image' for i in doc['files']),"成片清单为空")
    return doc


def manifest(path):
    return validate(json.loads(Path(path).read_text(encoding='utf8')))


def verify_one(p, item):
    require(canonical(p).stat().st_size == item['size'] and
            digest(p,True) == item['sha256'], f"文件校验失败 {p}")
    if p.suffix.lower()=='.zip':
        with zipfile.ZipFile(p) as z:
            require(z.testzip() is None, f"压缩包错误 {p}")


def entries(doc, root, jpg):
    if root.parts[:2] == ('/', 'Volumes'):
        require(len(root.parts) > 3 and not root.is_mount(),
                '请在外盘根目录下指定作品文件夹，不能直接归档到盘根目录')
        require(not jpg, '外盘归档必须保留 JPG、TIFF 和拼接记录，不能使用 --jpg-only')
        images = [Path(i['name']) for i in doc['files'] if i['type']=='image']
        records = [Path(i['name']) for i in doc['files'] if i['type']=='record']
        require(records, '外盘归档缺少拼接记录')
        def pair(group, label):
            formats = {p.suffix.lower() for p in group}
            require(formats & {'.jpg','.jpeg'} and formats & {'.tif','.tiff'},
                    f'外盘{label}缺少 JPG 或 TIFF')
        pair(images, '归档')
        for label,tags in [('画心',('画心','帖心')),('全卷',('全卷',))]:
            group = [p for p in images if any(tag in str(p) for tag in tags)]
            if group:
                pair(group, label)
    items = [(root/Path(i['name']).name if jpg else root/i['name'], i)
             for i in doc['files'] if not jpg or (i['type']=='image' and
             Path(i['name']).suffix.lower() in ('.jpg','.jpeg'))]
    require(items and len(items)==len({str(p).casefold() for p,_ in items}),"无可复制文件或重名")
    return items


def verify(doc, root, jpg=False):
    for p,item in entries(doc,canonical(root),jpg):
        verify_one(p,item)


def seal(a):
    base = canonical(a.root)
    files = []
    for kind,names in [('image',a.images),('record',a.records)]:
        for name in names:
            p = canonical(base/name)
            files.append(dict(name=str(p.relative_to(base)),type=kind,
                              size=p.stat().st_size,sha256=digest(p)))
    doc = validate(dict(root=str(base),files=files))
    emit(a.manifest,doc)
    print(len(files),'files',digest(a.manifest.absolute()))


def copy(a,doc):
    base = canonical(doc['root'])
    dest = a.at
    require(dest.is_absolute() and dest != base and '..' not in dest.parts,dest)
    if not dest.exists():
        canonical(dest.parent)
        require(dest.parent!=Path('/Volumes'),"不能在未挂载的位置建卷")
    else:
        canonical(dest)
    targets = entries(doc,dest,a.jpg_only)
    for p,item in targets:
        require(p.resolve()==p and p!=base/item['name'],p)
        verify_one(base/item['name'],item)
        if os.path.lexists(p):
            verify_one(p,item)
        print('已有且一致' if p.exists() else '待复制',p)
    if not a.apply:
        print('仅预检')
        return
    if not dest.exists():
        canonical(dest.parent)
        dest.mkdir()
    for p,item in targets:
        if not os.path.lexists(p):
            folder=canonical(dest)
            for part in p.parent.relative_to(dest).parts:
                folder=folder/part
                folder.mkdir(exist_ok=True)
                canonical(folder)
            tmp = p.with_name('.'+p.name+'.part')
            require(not os.path.lexists(tmp),f'检查已有临时文件 {tmp}')
            with (base/item['name']).open('rb') as src,tmp.open('xb') as dst:
                while chunk := src.read(4 << 20):
                    require(dst.write(chunk)==len(chunk),f'写入不完整 {tmp}')
                dst.flush()
                os.fsync(dst.fileno())
            verify_one(tmp,item)
            move_exclusive(tmp,p)
        verify_one(p,item)
    print('回读通过',len(targets))


def move_exclusive(src,dst):
    import ctypes
    require(not os.path.lexists(dst) and canonical(src).stat().st_dev==
            canonical(dst.parent).stat().st_dev, f"不同卷或目标已存在 {dst}")
    if sys.platform == 'darwin':
        fn = ctypes.CDLL(None,use_errno=True).renamex_np
        if fn(os.fsencode(src),os.fsencode(dst),4):  # RENAME_EXCL
            raise OSError(ctypes.get_errno(),str(dst))
    else:
        os.link(src,dst)
        src.unlink()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    cmd=parser.add_subparsers(dest='cmd',required=True)
    for k in ('seal','copy','verify'):
        p=cmd.add_parser(k)
        p.add_argument('manifest',type=Path)
        if k=='seal':
            p.add_argument('root',type=Path)
            p.add_argument('--images',nargs='+',required=True)
            p.add_argument('--records',nargs='*',default=[])
        else:
            p.add_argument('at',type=Path)
            p.add_argument('--jpg-only',action='store_true')
            if k=='copy':
                p.add_argument('--apply',action='store_true')
    a=parser.parse_args()
    if a.cmd=='seal':
        seal(a)
    elif a.cmd=='copy':
        copy(a,manifest(a.manifest))
    else:
        verify(manifest(a.manifest),a.at,a.jpg_only)
        print('回读通过',a.at)
