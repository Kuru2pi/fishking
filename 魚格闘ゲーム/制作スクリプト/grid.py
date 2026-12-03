import sys, glob, os
from PIL import Image
d, out = sys.argv[1], sys.argv[2]
fs = sorted(glob.glob(os.path.join(d, '*.png')))
acts = sorted(set(os.path.basename(f).rsplit('_', 1)[0] for f in fs))
w, h = Image.open(fs[0]).size
S = Image.new('RGB', (w * 4, h * len(acts)), 'white')
for i, a in enumerate(acts):
    for j in range(4):
        p = os.path.join(d, '%s_%d.png' % (a, j))
        if os.path.exists(p): S.paste(Image.open(p).convert('RGB'), (j * w, i * h))
S.save(out)
