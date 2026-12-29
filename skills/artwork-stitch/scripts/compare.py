"""Build an offline wipe comparison from matching RGB TIFF masters without loading full canvases."""
import argparse
import base64
from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image
import tifffile


def crops(path, boxes):
    with tifffile.TiffFile(path) as tf:
        pg = tf.pages[0]
        if (pg.photometric != 2 or pg.planarconfig != 1 or len(pg.shape)!=3
                or pg.shape[2]!=3 or pg.dtype not in (np.uint8,np.uint16)
                or pg.tags.valueof(274,default=1)!=1):
            raise ValueError('需要已旋正的 8 或 16 位 RGB TIFF')
        h,w,_ = pg.shape
        arrays=[]
        for label,x,y,bw,bh in boxes:
            if min(x,y)<0 or min(bw,bh)<1 or x+bw>w or y+bh>h:
                raise ValueError(f'超出母版范围 {label}')
            arrays.append(np.empty((bh,bw,3),dtype=pg.dtype))
        counts=[0]*len(boxes)
        for block,ix,_ in pg.segments(maxworkers=1):
            by,bx=ix[2:4]
            if block is None:
                raise ValueError('母版有空块')
            for i,(_,x,y,bw,bh) in enumerate(boxes):
                l=max(x,bx);r=min(x+bw,bx+block.shape[2])
                u=max(y,by);v=min(y+bh,by+block.shape[1])
                if r>l and v>u:
                    arrays[i][u-y:v-y,l-x:r-x]=block[0,u-by:v-by,l-bx:r-bx]
                    counts[i]+=(v-u)*(r-l)
        png=[]
        for n,a in zip(counts,arrays):
            if n!=a.shape[0]*a.shape[1]:
                raise ValueError('裁片解码不完整')
            if a.dtype==np.uint16:
                a=((a.astype('uint32')+128)//257).astype('uint8')
            bio=BytesIO()
            Image.fromarray(a).save(bio,format='PNG',icc_profile=pg.tags.valueof(34675))
            png.append('data:image/png;base64,'+base64.b64encode(bio.getvalue()).decode())
        return (w,h),png


PAGE="""<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>原尺寸局部对比</title>
<style>body{max-width:960px;margin:auto;padding:20px;background:#f7f4ec;color:#382b20;font:16px/1.6 system-ui}
h1{font:600 26px serif}select,button{font:inherit;margin:4px;padding:4px 10px}
#view{position:relative;max-width:100%;margin:12px 0;touch-action:pan-y;cursor:ew-resize}
img{width:100%;display:block;pointer-events:none}#old,#rule{position:absolute;top:0;left:0}
#rule{height:100%;width:1px;background:white;box-shadow:0 0 3px #333}input{width:100%;accent-color:#812f23}
small{display:block}</style><h1>原尺寸局部对比</h1>
<select id="pick" aria-label="位置"></select><small id="labels"></small>
<div id="view"><img id="new" alt="新版"><img id="old" alt="前版"><div id="rule"></div></div>
<input id="amount" type="range" min="0" max="100" aria-label="前版显示比例" value="50">
<button onclick="split(100)">只看前版</button><button onclick="split(50)">左右对比</button><button onclick="split(0)">只看新版</button>
<small id="info"></small>
<script>
const data=PAYLOAD, el=id=>document.getElementById(id), v=el('view'), p=el('pick'), a=el('amount');
el('labels').textContent='左侧为 '+data.left+'　右侧为 '+data.right;
function split(n){a.value=n;el('old').style.clipPath='inset(0 '+(100-a.value)+'% 0 0)';el('rule').style.left=a.value+'%';el('rule').hidden=a.value==0||a.value==100}
function display(){const i=p.selectedIndex,[label,x,y,w,h]=data.boxes[i];v.style.width=w+'px';
el('old').src=data.a[i];el('new').src=data.b[i];
el('info').textContent='x '+x+'　y '+y+'　'+w+' × '+h+' px，窄屏等比缩放';split(a.value)}
data.boxes.forEach((box,i)=>p.add(new Option(box[0],i)));p.onchange=display;a.oninput=()=>split(a.value);
function drag(e){const r=v.getBoundingClientRect();split((e.clientX-r.left)*100/r.width)}
v.onpointerdown=e=>{v.setPointerCapture(e.pointerId);drag(e)};v.onpointermove=e=>{if(v.hasPointerCapture(e.pointerId))drag(e)};
display()</script></html>"""


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('old','new','output'):
        p.add_argument(field,type=Path)
    p.add_argument('--crop',nargs=5,action='append',required=True,metavar=('LABEL','X','Y','W','H'))
    p.add_argument('--labels',nargs=2)
    args=p.parse_args()
    boxes=[[label,*map(int,coords)] for label,*coords in args.crop]
    size,a=crops(args.old,boxes)
    size2,b=crops(args.new,boxes)
    if size!=size2:
        p.error('画布大小不一致，请先检查裁切和配准')
    left,right=args.labels or [args.old.name,args.new.name]
    data=json.dumps(dict(boxes=boxes,a=a,b=b,left=left,right=right),ensure_ascii=False).replace('<','\\u003c')
    with args.output.open('x',encoding='utf8') as f:
        f.write(PAGE.replace('PAYLOAD',data))
