"""Plan a planar mosaic against an overview and render a checked tiled RGB master."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import time

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[key] = "1"
import cv2 as cv
import numpy as np
from PIL import Image, ImageCms, ImageOps

cv.setNumThreads(1)
TILE = 1024
PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))
ICC = PROFILE.tobytes()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decode(path):
    if path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
        with Image.open(path) as src:
            a = ImageOps.exif_transpose(src)
            profile = a.info.get("icc_profile")
            if profile:
                a = ImageCms.profileToProfile(a, ImageCms.ImageCmsProfile(io.BytesIO(profile)),
                                              PROFILE, outputMode="RGB")
            require(a.mode == "RGB", f"Expected opaque RGB: {path}")
            return np.asarray(a, dtype=np.uint16) * 257
    import rawpy
    with rawpy.imread(str(path)) as raw:
        return raw.postprocess(output_bps=16, no_auto_bright=True, use_camera_wb=True,
                               gamma=(2.4, 12.92), output_color=rawpy.ColorSpace.sRGB)


def features(rgb):
    h, w = rgb.shape[:2]
    scale = min(1., 3000 / max(h, w))
    small = cv.resize(rgb, (round(w*scale), round(h*scale)), interpolation=cv.INTER_AREA)
    y = cv.convertScaleAbs(cv.cvtColor(small, cv.COLOR_RGB2GRAY), alpha=1/257)
    y = cv.createCLAHE(2, (16, 16)).apply(y)
    keys, descriptors = cv.SIFT_create(10000, contrastThreshold=.012).detectAndCompute(y, None)
    require(len(keys) >= 24, "Insufficient texture for automatic registration")
    points = (np.float32([k.pt for k in keys]) + .5) * [w/y.shape[1], h/y.shape[0]] - .5
    return points, descriptors, scale


def project(matrix, points):
    p = np.asarray(points, dtype=float).reshape(-1, 2)
    q = np.c_[p, np.ones(len(p))] @ matrix.T
    require(np.all(q[:, 2] > 1e-9) or np.all(q[:, 2] < -1e-9), "Projective horizon in frame")
    return q[:, :2] / q[:, 2:]


def match(rgb, reference):
    a, desc, _ = features(rgb)
    b, target, scale = reference
    matcher = cv.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=80))
    pairs = [m for m, n in matcher.knnMatch(desc, target, k=2) if m.distance < .72*n.distance]
    require(len(pairs) >= 24, "Too few matches to overview")
    u = a[[m.queryIdx for m in pairs]]
    v = b[[m.trainIdx for m in pairs]]
    H, mask = cv.findHomography(u, v, cv.RANSAC, 2.5/scale)
    require(H is not None and mask.sum() >= 20 and mask.mean() > .35, "Weak consensus")
    keep = mask.ravel().astype(bool)
    h, w = rgb.shape[:2]
    area = cv.contourArea(cv.convexHull(u[keep].astype('f'))) / (w*h)
    require(area > .06, "Matches clustered in too small an area")
    residual = np.linalg.norm(project(H, u[keep]) - v[keep], axis=1)
    return H, dict(inliers=int(keep.sum()), area=area, p90_reference_px=float(np.percentile(residual, 90)))


def plan(args):
    folder = args.work
    folder.mkdir(parents=True, exist_ok=False)
    sources = [p.resolve(strict=True) for p in [args.overview, *args.frames]]
    require(len(sources) == len(set(sources)), "Duplicate inputs")
    items, densities = [], []
    for i, path in enumerate(sources):
        print("register", i, path.name, flush=True)
        st = path.stat()
        rgb = decode(path)
        end = path.stat()
        require((st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns) ==
                (end.st_dev,end.st_ino,end.st_size,end.st_mtime_ns), f"Source changed: {path}")
        h, w = rgb.shape[:2]
        if i == 0:
            ref = features(rgb)
            width, height = w, h
            H, report = np.eye(3), {}
        else:
            H, report = match(rgb, ref)
        box = project(H, [[0, 0], [w, 0], [w, h], [0, h]])
        require(cv.contourArea(box.astype('f'), oriented=True) > 0, "Reflected frame")
        center = project(H, [[w/2, h/2], [w/2+1, h/2], [w/2, h/2+1]])
        density = abs(np.linalg.det(center[1:]-center[0])) ** -.5
        densities.append(density)
        np.save(folder/f"{i}.npy", rgb)
        items.append(dict(cache=f"{i}.npy", source=path.name, path=str(path),
                          bytes=st.st_size, mtime_ns=st.st_mtime_ns, width=w, height=h,
                          density=density, matrix=H.tolist(), **report))
        del rgb
    # Keep the overview's framing. Proxies influence matching only.
    s = max(1., float(np.median(densities[1:])))
    size = [round(width*s), round(height*s)]
    sx, sy = size[0]/width, size[1]/height
    S = np.array([[sx, 0, (sx-1)/2], [0, sy, (sy-1)/2], [0, 0, 1]])
    if args.quad:
        q = np.float32(args.quad).reshape(4, 2)
        require(cv.isContourConvex(q) and cv.contourArea(q, oriented=True) > 0,
                "Use clockwise corners from top left in oriented overview pixels")
        sides = np.linalg.norm(q - np.roll(q, -1, axis=0), axis=1)
        cw = float((sides[0]+sides[2])*.5*s)
        ch = float((sides[1]+sides[3])*.5*s)
        if args.aspect:
            require(args.aspect > 0, "Aspect is physical width divided by height")
            cw, ch = max(cw, ch*args.aspect), max(ch, cw/args.aspect)
        size = [round(cw)+1, round(ch)+1]
        S = cv.getPerspectiveTransform(q, np.float32([[0,0],[size[0]-1,0],
                                                       [size[0]-1,size[1]-1],[0,size[1]-1]]))
    else:
        require(args.aspect is None, "--aspect requires --quad")
    for item in items:
        if "p90_reference_px" in item:
            item["p90_canvas_px_estimate"] = item["p90_reference_px"] * s
            if item["p90_canvas_px_estimate"] > 1.5:
                print("Check residuals at full size before fusion:", item["source"], flush=True)
        item["matrix"] = (S @ item["matrix"]).tolist()
    doc = dict(width=size[0], height=size[1], frames=items)
    (folder/"plan.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf8")
    print(doc["width"], doc["height"], "Review plan.json before rendering")


def blur(x, sigma):
    return cv.GaussianBlur(x, (0, 0), sigma)


def refine(rgb, amount):
    # V6 luminance pass. Input range 0..255. Never synthesize missing marks.
    y = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
    low = blur(y, 1.04)
    fine = y - low
    mid = low - blur(y, 3.55)
    strength = np.clip((cv.blur(mid*mid, (33, 33))-2)/62, 0, 1)
    d = .82*blur(fine, .72)
    for _ in range(2):
        d += .82*blur(fine-blur(d, 1.04), .72)
    adj = d*(.84-.44*strength) + (.11-.06*strength)*fine + .23*mid
    gate = np.clip((y-9)/28, 0, 1)*np.clip((244-y)/32, 0, 1)
    gate *= 1-.55*np.clip((cv.blur(y, (29, 29))-130)/54, 0, 1)
    return rgb + (amount*gate*np.clip(adj, -9, 9))[:, :, None]


def tile(frames, x, y, width, height, amount, canvas, counts):
    pad = 64
    h, w = height+2*pad, width+2*pad
    total = np.zeros((h, w, 3), 'f')
    den = np.zeros((h, w), 'f')
    for i, (src, matrix, bounds, weight) in enumerate(frames):
        left, top, right, bottom = bounds
        if right < x-pad or bottom < y-pad or left >= x+width+pad or top >= y+height+pad:
            continue
        M = matrix.copy()
        M[:2] -= np.array([[x-pad], [y-pad]]) * M[2]
        inv = np.linalg.inv(M)
        yy, xx = np.ogrid[:h, :w]
        u, v = xx.astype('f'), yy.astype('f')
        a, b, c = inv.astype('f')
        z = c[0]*u+c[1]*v+c[2]
        z[np.abs(z) < 1e-9] = np.nan
        X = (a[0]*u+a[1]*v+a[2])/z
        Y = (b[0]*u+b[1]*v+b[2])/z
        edge = np.minimum(np.minimum(X, src.shape[1]-1-X), np.minimum(Y, src.shape[0]-1-Y))
        alpha = np.where(edge >= -.5, np.clip((edge+1)/96, .005, 1), 0)
        rgb = cv.warpPerspective(src, M, (w, h), flags=cv.INTER_CUBIC,
                                 borderMode=cv.BORDER_REPLICATE).astype('f')/257
        gray = cv.cvtColor(rgb, cv.COLOR_RGB2GRAY)
        band = blur(gray, 1.2)-blur(gray, 3.6)
        score = cv.blur(band*band, (33, 33))
        alpha *= weight*(1+np.minimum(score, 80)/8)**1.4
        counts[i] += int(np.count_nonzero(alpha[pad:-pad, pad:-pad] > 0))
        total += rgb*alpha[:, :, None]
        den += alpha
    core = np.s_[pad:-pad, pad:-pad]
    require(np.all(den[core] > 0), f"Coverage hole at tile {x},{y}")
    rgb = total/np.maximum(den[:, :, None], 1e-12)
    # Replicate the canvas boundary so sharpening never samples an empty margin.
    if x == 0:
        rgb[:, :pad] = rgb[:, pad:pad+1]
    if y == 0:
        rgb[:pad] = rgb[pad:pad+1]
    if x+width == canvas[0]:
        rgb[:, -pad:] = rgb[:, -pad-1:-pad]
    if y+height == canvas[1]:
        rgb[-pad:] = rgb[-pad-1:-pad]
    if amount:
        rgb = refine(rgb, amount)
    return np.clip(rgb[core]*257+.5, 0, 65535).astype('uint16')


def digest(a):
    return hashlib.sha256(a.tobytes()).hexdigest()


def render(args):
    import tifffile as tf
    doc = json.loads((args.work/"plan.json").read_text(encoding='utf8'))
    W, H = doc["width"], doc["height"]
    require(W > 0 and H > 0 and 0 <= args.amount <= 1, "Invalid dimensions or strength")
    require(args.tiff_only or max(W, H) <= 65500, "Use --tiff-only and plan split JPEGs")
    if not args.tiff_only:
        require(shutil.which("cjpeg") and shutil.which("djpeg"), "Install libjpeg-turbo tools")
    frames = []
    for i, item in enumerate(doc["frames"]):
        src = np.load(args.work/item["cache"], mmap_mode="r", allow_pickle=False)
        h, w = item["height"], item["width"]
        require(src.shape == (h,w,3) and src.dtype == np.uint16, "Incorrect cache")
        M = np.array(item["matrix"], float)
        box = project(M, [[-.5,-.5],[w-.5,-.5],[w-.5,h-.5],[-.5,h-.5]])
        weight = item.get("weight", .12 if not i else 1.)
        require(np.isfinite(weight) and weight >= 0, "Invalid weight")
        frames.append((src, M, [*box.min(0), *box.max(0)], weight))
    args.out.mkdir(parents=True, exist_ok=False)
    master = args.out/"master.tif.part"
    hashes = []
    counts = [0] * len(frames)
    def tiles():
        for y in range(0,H,TILE):
            for x in range(0,W,TILE):
                a = tile(frames, x, y, min(TILE,W-x), min(TILE,H-y), args.amount, (W,H), counts)
                hashes.append(digest(a))
                yield a
                time.sleep(.04)
            print(y//TILE+1, "of", (H+TILE-1)//TILE, flush=True)
    tf.imwrite(master, tiles(), shape=(H,W,3), dtype="uint16", photometric="rgb",
               tile=(TILE,TILE), bigtiff=True, compression="deflate", predictor=2,
               metadata=None, iccprofile=ICC, maxworkers=1)
    jpg = args.out/"full.jpg.part"
    with tf.TiffFile(master) as f:
        p = f.pages[0]
        require(f.is_bigtiff and p.is_tiled and p.shape == (H,W,3) and
                p.tags[34675].value == ICC and len(p.dataoffsets) == len(hashes), "TIFF structure mismatch")
        def check(stream=None):
            if stream:
                stream.write(f"P6\n{W} {H}\n255\n".encode())
                strip = np.empty((min(H,TILE),W,3),'uint8')
            count = 0
            for chunk, index, _ in p.segments(maxworkers=1, buffersize=32<<20):
                y, x = index[2:4]
                a = chunk[0,:H-y,:W-x]
                require(count == y//TILE*((W+TILE-1)//TILE)+x//TILE and
                        digest(a) == hashes[count], f"Tile mismatch at {x},{y}")
                count += 1
                if stream:
                    h,w = a.shape[:2]
                    strip[:h,x:x+w] = cv.convertScaleAbs(a,alpha=1/257)
                    if x+w == W:
                        stream.write(memoryview(strip[:h]).cast("B"))
            require(count == len(hashes), "Incomplete readback")
        if args.tiff_only:
            check()
        else:
            profile = args.out/"srgb.icc"
            profile.write_bytes(ICC)
            with subprocess.Popen(["cjpeg","-strict","-quality","99","-sample","1x1,1x1,1x1",
                                   "-icc",str(profile),"-outfile",str(jpg)],stdin=subprocess.PIPE) as enc:
                check(enc.stdin)
            require(enc.returncode == 0, "JPEG encode failed")
            subprocess.run(["djpeg","-strict","-outfile",os.devnull,str(jpg)],check=True)
            Image.MAX_IMAGE_PIXELS = None  # Only our own freshly encoded output.
            with Image.open(jpg) as im:
                require(im.size == (W,H) and im.info.get("icc_profile") == ICC, "JPEG mismatch")
            jpg.rename(args.out/"full.jpg")
    master.rename(args.out/"master.tif")
    (args.out/"tiles.sha256").write_text("\n".join(hashes)+"\n")
    usage = dict(width=W, height=H, amount=args.amount,
                 sources=[v.get("path") for v,n in zip(doc["frames"],counts) if n],
                 basis=[{k:v.get(k) for k in ("path","bytes","mtime_ns")}
                        for v,n in zip(doc["frames"],counts) if n],
                 core_pixels=counts, plan_sha256=hashlib.sha256((args.work/"plan.json").read_bytes()).hexdigest())
    (args.out/"contributors.json").write_text(json.dumps(usage, ensure_ascii=False, indent=2),encoding="utf8")
    print("Verified",len(hashes),"tiles",W,H)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(required=True)
    p = subs.add_parser("plan")
    p.add_argument("work", type=Path)
    p.add_argument("overview", type=Path)
    p.add_argument("frames", type=Path, nargs="+")
    p.add_argument("--quad", type=float, nargs=8, help="TL TR BR BL, oriented overview pixels")
    p.add_argument("--aspect", type=float, help="Physical width / height of that rectangle")
    p.set_defaults(run=plan)
    r = subs.add_parser("render")
    r.add_argument("work", type=Path)
    r.add_argument("out", type=Path)
    r.add_argument("--amount", type=float, default=0.)
    r.add_argument("--tiff-only", action="store_true")
    r.set_defaults(run=render)
    opts = parser.parse_args()
    try:
        opts.run(opts)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
