'use strict'
const fs = require('node:fs')
const path = require('node:path')
const { spawnSync } = require('node:child_process')
const sharp = require(require.resolve('sharp', { paths: [process.cwd(), __dirname] }))

// Offset the dissolve below the upper subject. Coordinates are fractions of the overlap.
function mask(w, h, overlap, [base, rise, center, span]) {
  if (![base, rise, center, span].every(Number.isFinite) || span <= 0)
    throw Error('Invalid seam parameters')
  const alpha = Buffer.alloc(w*h, 255)
  for (let x = 0; x < w; x++) {
    const q = x/w
    const pos = base + rise*Math.exp(-Math.pow((q-center)/span, 2)) + .02*Math.sin(q*12)
    const middle = Math.max(.1, Math.min(.9, pos))*(overlap-1)
    const r = Math.min(middle, overlap-1-middle)
    for (let y = 0; y < overlap; y++) {
      const t = Math.max(0, Math.min(1, (y-middle+r)/(2*r)))
      alpha[y*w+x] = Math.round(255*t*t*(3-2*t))
    }
  }
  return alpha
}

function title(p, w, h) {
  const result = spawnSync(process.env.PYTHON || 'python3', [path.join(__dirname, 'lettering.py')], {
    input: JSON.stringify({...p, canvas:[w,h]}), maxBuffer: 32*1024*1024
  })
  if (result.error) throw result.error
  if (result.status) throw Error(result.stderr.toString())
  return result.stdout
}

async function render(plan, output) {
  if (!plan || !output || !/\.jpe?g$/i.test(output)) throw Error('Usage: node poster.cjs plan.json output.jpg')
  const file = name => path.resolve(path.dirname(plan), name)
  const data = JSON.parse(fs.readFileSync(plan, 'utf8'))
  const {width:w, height:H, pages} = data
  if (![1,2].includes(pages.length)) throw Error('Supply one or two pages')
  const overlap = pages.length === 2 ? data.overlap : 0
  const h = pages.length === 1 ? H : (H+overlap)/2
  if (![w,H,h,overlap].every(Number.isInteger) || w < 1 || H <= w ||
      (pages.length === 2 && (overlap < 4 || overlap >= h)))
    throw Error('Check portrait dimensions and even combined height + overlap')
  if (fs.existsSync(output)) throw Error('Choose a new output path')
  const layers = []
  for (const [i,p] of pages.entries()) {
    const src = sharp(file(p.image))
    const meta = await src.metadata()
    if (meta.orientation && meta.orientation !== 1) throw Error('Normalize EXIF orientation first')
    const [x,y,width] = p.crop
    const [left,top,cw,ch] = [x,y,width,width*h/w].map(n => Math.round(n*meta.width/600))
    if (left < 0 || top < 0 || cw <= 0 || left+cw > meta.width || top+ch > meta.height)
      throw Error('Crop exceeds source for ' + p.text)
    const bg = await src.extract({left,top,width:cw,height:ch}).resize(w,h)
      .removeAlpha().toColourspace('srgb')
      .modulate({brightness:data.brightness ?? 1, saturation:data.saturation ?? 1}).png().toBuffer()
    const ink = title({...p,font:file(p.font)},w,h)
    const cx = p.x < .5 ? 0 : 1
    const cy = p.y < .5 ? .16 : .84
    const shade = Number(p.shade ?? .49)
    if (!(shade >= 0 && shade <= 1)) throw Error('shade must be in [0,1]')
    const tone = Buffer.from(`<svg width="${w}" height="${h}" xmlns="http://www.w3.org/2000/svg">
      <defs><radialGradient id="g" cx="${cx}" cy="${cy}" r=".71">
      <stop stop-color="#201914" stop-opacity="${shade}"/>
      <stop offset=".54" stop-color="#30221e" stop-opacity="${shade*.43}"/>
      <stop offset="1" stop-color="#3c281c" stop-opacity="0"/></radialGradient></defs>
      <rect width="100%" height="100%" fill="url(#g)"/></svg>`)
    let input = await sharp(bg).composite([{input:tone},{input:ink}]).png().toBuffer()
    if (i) {
      const rgb = await sharp(input).removeAlpha().png().toBuffer()
      const alpha = mask(w,h,overlap,data.seam ?? [.44,.35,.79,.32])
      input = await sharp(rgb).joinChannel(alpha,{raw:{width:w,height:h,channels:1}}).png().toBuffer()
    }
    layers.push({input,top:i ? h-overlap : 0,left:0})
  }
  await sharp({create:{width:w,height:H,channels:3,background:'#e1d3ba'}}).composite(layers)
    .jpeg({quality:97,chromaSubsampling:'4:4:4'}).toFile(output)
  console.log(output, w, H)
}
render(process.argv[2],process.argv[3]).catch(e => {console.error(e.message); process.exitCode=1})
