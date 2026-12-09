# tileable washi: warm off-white, soft mottling, and long kozo fibres (lighter and darker), seamless by wrapping
import numpy as np, sys
from PIL import Image, ImageFilter, ImageDraw
out = sys.argv[1]; N = 512; rng = np.random.default_rng(3)
def wblur(a, r):   # blur with wrap-around, so the tile stays seamless
    t = np.tile(a, (3, 3)); lo, hi = t.min(), t.max(); u8 = Image.fromarray(((t - lo) / (hi - lo + 1e-6) * 255).astype(np.uint8))
    return np.asarray(u8.filter(ImageFilter.GaussianBlur(r)), np.float32)[N:2 * N, N:2 * N]
base = np.array([0xF3, 0xEE, 0xE3], np.float32)
mot = wblur(rng.random((N, N)) * 255, 40) ; mot = (mot - mot.mean()) / (mot.std() + 1e-6)
fine = wblur(rng.random((N, N)) * 255, 0.8); fine = (fine - fine.mean()) / (fine.std() + 1e-6)
fib = Image.new('L', (N * 3, N * 3), 128); d = ImageDraw.Draw(fib)
for _ in range(900):
    x, y = rng.random(2) * N + N; ang = rng.random() * np.pi; L = rng.uniform(20, 120); pts = []
    for k in range(12):
        ang += rng.normal(0, 0.18); pts.append((x, y)); x += np.cos(ang) * L / 12; y += np.sin(ang) * L / 12
    v = 128 + (rng.choice([-1, 1]) * rng.uniform(10, 26))
    for ox in (-N, 0, N):
        for oy in (-N, 0, N):
            d.line([(px + ox, py + oy) for px, py in pts], fill=int(v), width=1)
fb = np.asarray(fib.filter(ImageFilter.GaussianBlur(0.6)), np.float32)[N:2 * N, N:2 * N] - 128
img = base[None, None] + mot[..., None] * 2.2 + fine[..., None] * 1.6 + fb[..., None] * 0.35
Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save(out, 'WEBP', quality=86)
print('ok')
