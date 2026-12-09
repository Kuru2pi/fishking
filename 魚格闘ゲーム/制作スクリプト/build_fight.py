"""Bundle the fish fighting game into ONE html file that runs by double-click (file://), offline.

three.js r160 + GLTFLoader are inlined as data: URLs in an import map, the five GLB models and the
select-screen thumbnails are embedded as base64, and Zen Kaku Gothic New (Medium/Bold) is subset to the
characters the page uses and embedded as woff2.

usage: python3 build_fight.py <template.html> <three_vendor_dir> <glb_dir> <thumb_dir> <out.html> <font_medium> <font_bold> [prop_dir] [--debug]
  (prop_dir is only read when the template still has __PROP_*__ placeholders)
  glb_dir   = folder with one <fish>.glb for every __GLB_<FISH>__ in the template
  うた/     = next to the template: title.m4a sea.m4a battle.m4a (made by sing.py)
  prop_dir  = (optional 8th arg) folder with palm.glb rock.glb boat.glb hut.glb; default: ../props next to glb_dir
  thumb_dir = folder with the same names as .png
  --debug   = also expose window.__dbg for automated testing
"""
import base64, io, os, re, sys

args = [a for a in sys.argv[1:] if not a.startswith("--")]
debug = "--debug" in sys.argv
template, three_dir, glb_dir, thumb_dir, out, font_m, font_b = args[:7]
PROPS = ["palm", "rock", "boat", "hut"]


def data_url(text):
    return "data:text/javascript;base64," + base64.b64encode(text.encode("utf-8")).decode("ascii")


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def b64file(p):
    with open(p, "rb") as f:
        return base64.b64encode(f.read()).decode("ascii")


def subset_font(path, chars):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    font = TTFont(path)
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["*"]
    sub = subset.Subsetter(opts)
    sub.populate(text=chars)
    sub.subset(font)
    font.flavor = "woff2"
    buf = io.BytesIO()
    font.save(buf)
    return "data:font/woff2;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


html = read(template)
FISH = [m.lower() for m in re.findall(r"__GLB_([A-Z0-9]+)__", html)]   # every fish the page asks for
chars = "".join(sorted(set(html) | set(chr(c) for c in range(0x20, 0x7f)) | set("0123456789…・　")))

three = read(os.path.join(three_dir, "build", "three.module.js"))
bgu = read(os.path.join(three_dir, "examples", "jsm", "utils", "BufferGeometryUtils.js"))
gltf = read(os.path.join(three_dir, "examples", "jsm", "loaders", "GLTFLoader.js"))
gltf = gltf.replace("'../utils/BufferGeometryUtils.js'", "'three/addons/utils/BufferGeometryUtils.js'")
assert "three/addons/utils/BufferGeometryUtils.js" in gltf

subs = [("__THREE__", data_url(three)), ("__BGU__", data_url(bgu)), ("__GLTF__", data_url(gltf)),
        ("__FONT_M__", subset_font(font_m, chars)), ("__FONT_B__", subset_font(font_b, chars))]
if "__FONT_K__" in html:   # the heavy weight for headings, numbers and names: it sits next to the bold file
    subs.append(("__FONT_K__", subset_font(os.path.join(os.path.dirname(font_b), "ZenKakuGothicNew-Black.woff2"), chars)))
for f in FISH:
    g = b64file(os.path.join(glb_dir, f + ".glb"))
    subs.append(("__GLB_%s__" % f.upper(), "\n".join(g[i:i + 4096] for i in range(0, len(g), 4096))))
    subs.append(("__THUMB_%s__" % f.upper(), "data:image/png;base64," + b64file(os.path.join(thumb_dir, f + ".png"))))

for k in sorted(set(re.findall(r"__IMG_([A-Z0-9_]+)__", html))):   # v7: other pictures (gyotaku prints, washi paper) from the thumb folder
    for ext, mime in (("webp", "image/webp"), ("png", "image/png"), ("jpg", "image/jpeg")):
        fp = os.path.join(thumb_dir, k.lower() + "." + ext)
        if os.path.exists(fp):
            subs.append(("__IMG_%s__" % k, "data:%s;base64,%s" % (mime, b64file(fp)))); break
    else:
        raise SystemExit("missing picture: " + k)
for c in re.findall(r"__CHAR_([A-Z]+)__", html):   # people (the anglers): glb only, no thumbnail
    g = b64file(os.path.join(glb_dir, c.lower() + ".glb"))
    subs.append(("__CHAR_%s__" % c, "\n".join(g[i:i + 4096] for i in range(0, len(g), 4096))))

for k in re.findall(r"__VOX_([A-Z]+)__", html):   # the sung tracks (sing.py) sit in うた/ next to the template
    subs.append(("__VOX_%s__" % k, b64file(os.path.join(os.path.dirname(os.path.abspath(template)), "うた", k.lower() + ".m4a"))))

prop_dir = os.path.join(os.path.dirname(os.path.abspath(glb_dir)), "props") if len(args) < 8 else args[7]
for f in (PROPS if "__PROP_" in html else []):   # the stage props are built in the page itself now
    g = b64file(os.path.join(prop_dir, f + ".glb"))
    subs.append(("__PROP_%s__" % f.upper(), "\n".join(g[i:i + 4096] for i in range(0, len(g), 4096))))

for key, val in subs:
    assert html.count(key) == 1 or key.startswith("__IMG_"), key
    html = html.replace(key, val)
if debug:
    html = html.replace('<script type="module">', '<script>window.__DEBUG = true;</script>\n<script type="module">', 1)

with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print("built", out, round(os.path.getsize(out) / 1e6, 2), "MB")
