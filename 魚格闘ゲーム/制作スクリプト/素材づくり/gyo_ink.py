import json, base64, io, sys
import numpy as np
from PIL import Image, ImageFilter
S = sys.argv[1]; out = sys.argv[2]
rng = np.random.default_rng(7)
def img(u): return Image.open(io.BytesIO(base64.b64decode(u.split(',', 1)[1]))).convert('RGBA')
def blur(a, r): return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), dtype=np.float32) / 255
for id in ['tuna', 'puffer', 'eel', 'mola', 'archer', 'angler']:
    d = json.load(open(f'{S}/gyo/{id}.json'))
    N = np.asarray(img(d['n']), dtype=np.float32) / 255; A = np.asarray(img(d['a']), dtype=np.float32) / 255
    m = N[..., 3]
    nz = np.clip(N[..., 2] * 2 - 1, 0, 1)
    L = (A[..., 0] * 0.3 + A[..., 1] * 0.59 + A[..., 2] * 0.11)
    def nblur(x, r): return blur(x * m, r) / np.maximum(blur(m, r), 1e-3)   # blur inside the body only (no dark rim from the empty background)
    hp = (L - nblur(L, 3)) * (m > 0.5)          # scales, fin rays, stripes
    dark = 1 - nblur(L, 1.2)
    tex = np.clip(0.85 + 3.2 * np.clip(-hp, 0, 1) - 3.0 * np.clip(hp, 0, 1), 0.1, 1.5)
    base = 0.42 + 0.38 * nz ** 1.1 + 0.22 * dark
    grain = blur(rng.random(m.shape).astype(np.float32), 0.7)
    fib = blur(rng.random(m.shape).astype(np.float32), 3.0)
    blot = blur(rng.random(m.shape).astype(np.float32), 18)
    dens = base * tex * (0.8 + 0.4 * fib) * (0.8 + 0.4 * (blot - 0.5) * 4) - 0.45 * (grain - 0.5)
    rim = np.clip(blur(m, 2.5) * 1.3 - 0.15, 0, 1)
    a = np.clip((dens - 0.2) * 1.75, 0, 0.96) * rim
    a = blur(a, 0.5)
    if id == 'eel':
        ys, xs = np.nonzero(a > 0.04); x0, x1 = xs.min(), xs.max(); Hh, Ww = a.shape
        pad = 160; big = np.zeros((Hh + 2 * pad, Ww), np.float32); big[pad:pad + Hh] = a
        xx = np.arange(Ww); off = (np.sin((xx - x0) / max(1, x1 - x0) * 2 * np.pi * 1.25 + 0.4) * 70).astype(int)
        a2 = np.zeros_like(big)
        for x in range(Ww):
            a2[:, x] = np.roll(big[:, x], off[x])
        a = a2
    ys, xs = np.nonzero(a > 0.04); y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    rgba = np.zeros(a.shape + (4,), np.uint8); rgba[..., 0] = 0x16; rgba[..., 1] = 0x14; rgba[..., 2] = 0x12; rgba[..., 3] = (a * 255).astype(np.uint8)
    im = Image.fromarray(rgba).crop((max(0, x0 - 12), max(0, y0 - 12), x1 + 13, y1 + 13))
    im.thumbnail((900, 520), Image.LANCZOS)
    im.save(f'{out}/gyo_{id}.webp', 'WEBP', quality=88, method=6)
    print(id, im.size)
