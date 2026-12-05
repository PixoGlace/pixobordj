"""Image du logo (PNG pixel art) -> SVG ou PNG sur une vraie grille de pixels.\n  python3 assets/tosvg.py assets/pixobordj-source.png docs/static/assets/pixobordj.svg 64\n  python3 assets/tosvg.py assets/pixobordj-source.png animation/logo.png 64"""
import sys
from PIL import Image
from collections import defaultdict
SRC, OUT, K, N = sys.argv[1], sys.argv[2], 8, int(sys.argv[3])
im = Image.open(SRC)
im = im.crop(im.getchannel('A').point(lambda v: 255 if v > 128 else 0).getbbox())
w, h = im.width // K, im.height // K
small = im.resize((w, h), Image.BOX)
alpha = small.getchannel('A').load()
q = small.convert('RGB').quantize(N, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
pal, px = q.getpalette(), q.load()
if OUT.endswith(".png"):   # même grille en PNG, pour le terminal (Sixel) et l'écran du Pi
    out = q.convert("RGBA"); out.putalpha(small.getchannel("A").point(lambda v: 255 if v > 140 else 0))
    out.save(OUT, optimize=True); print(w, h, "png"); sys.exit()
paths = defaultdict(list)
for y in range(h):
    x = 0
    while x < w:
        if alpha[x, y] <= 140: x += 1; continue
        c, x0 = px[x, y], x
        while x < w and px[x, y] == c and alpha[x, y] > 140: x += 1
        paths[c].append(f"M{x0} {y}h{x-x0}v1h{x0-x}z")
body = "".join(f'<path fill="#{pal[3*c]:02x}{pal[3*c+1]:02x}{pal[3*c+2]:02x}" d="{"".join(d)}"/>' for c, d in paths.items())
open(OUT, "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w*2}" height="{h*2}" '
    f'shape-rendering="crispEdges" role="img"><title>PixoBordj</title>{body}</svg>')
print(w, h, len(paths), "couleurs", sum(map(len, paths.values())), "segments")
