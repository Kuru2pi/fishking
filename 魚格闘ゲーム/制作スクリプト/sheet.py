import sys, os, glob
from PIL import Image, ImageDraw, ImageFont
d, out = sys.argv[1], sys.argv[2]
names = sorted({os.path.basename(p).rsplit('_', 1)[0] for p in glob.glob(d + '/*_0.png')})
W, H = 360, 240
cols = 2  # clips per row (each clip = 4 frames)
rows = (len(names) + cols - 1) // cols
sheet = Image.new('RGB', (cols * 4 * W // 2, rows * (H // 2 + 16)), 'white')
dr = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 13)
except Exception:
    font = None
for i, n in enumerate(names):
    r, c = divmod(i, cols)
    x0, y0 = c * 4 * W // 2, r * (H // 2 + 16)
    dr.text((x0 + 4, y0 + 1), n, fill='black', font=font)
    for j in range(4):
        im = Image.open(f'{d}/{n}_{j}.png').convert('RGB').resize((W // 2, H // 2))
        sheet.paste(im, (x0 + j * W // 2, y0 + 16))
sheet.save(out)
print(out, sheet.size)
