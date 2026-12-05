"""Mascotte homelab en pixel art : un petit serveur avec un visage sur son écran.
Dessinée à 48x48 puis agrandie x4 (pixels nets)."""
import json, os, random
from PIL import Image, ImageDraw

S, Z = 48, 4
OUT = 'homelab'
INK   = (11, 11, 18, 255)
BODY  = (58, 63, 85, 255);  BODY_D = (40, 44, 62, 255);  BODY_L = (86, 92, 120, 255)
SCR   = (9, 12, 18, 255)
SLOT  = (24, 27, 38, 255)
WHITE = (230, 237, 243, 255)
COL = {  # couleur principale, couleur sombre
 'ok':    ((95, 211, 138, 255), (34, 90, 58, 255)),
 'warn':  ((227, 179, 65, 255), (110, 80, 20, 255)),
 'load':  ((255, 123, 58, 255), (120, 45, 15, 255)),
 'dead':  ((229, 83, 75, 255), (90, 28, 28, 255)),
 'sleep': ((108, 182, 255, 255), (35, 60, 100, 255)),
 'update':((95, 211, 181, 255), (30, 85, 75, 255)),
}
GREY = (120, 124, 140, 255); SMOKE = (70, 72, 84, 255); SMOKE_L = (150, 152, 165, 255)

def px(d, pts, c):
    for x, y in pts: d.point((x, y), c)

def rect(d, x0, y0, x1, y1, c): d.rectangle((x0, y0, x1, y1), fill=c)

def server(d, ox, oy, state, leds, dim=False):
    body, bd, bl = (BODY, BODY_D, BODY_L)
    if dim: body, bd, bl = (44, 46, 56, 255), (32, 33, 42, 255), (60, 62, 74, 255)
    x0, y0, x1, y1 = 10 + ox, 8 + oy, 37 + ox, 43 + oy
    # pieds
    for fx in (x0 + 2, x1 - 6):
        rect(d, fx, y1 + 1, fx + 4, y1 + 3, INK); rect(d, fx + 1, y1 + 1, fx + 3, y1 + 2, bd)
    # antenne
    rect(d, x1 - 6, y0 - 4, x1 - 4, y0 - 1, INK); rect(d, x1 - 5, y0 - 4, x1 - 5, y0, bl)
    # corps (contour + coins arrondis)
    rect(d, x0, y0 + 1, x1, y1 - 1, INK); rect(d, x0 + 1, y0, x1 - 1, y1, INK)
    rect(d, x0 + 1, y0 + 1, x1 - 1, y1 - 1, body)
    rect(d, x0 + 1, y0 + 1, x1 - 1, y0 + 1, bl); rect(d, x0 + 1, y0 + 1, x0 + 1, y1 - 1, bl)
    rect(d, x1 - 1, y0 + 2, x1 - 1, y1 - 1, bd); rect(d, x0 + 2, y1 - 1, x1 - 1, y1 - 1, bd)
    # écran
    rect(d, x0 + 3, y0 + 3, x1 - 3, y0 + 16, INK)
    rect(d, x0 + 4, y0 + 4, x1 - 4, y0 + 15, SCR)
    # baies disques
    for i in range(3):
        yy = y0 + 19 + i * 5
        rect(d, x0 + 3, yy, x1 - 3, yy + 3, INK)
        rect(d, x0 + 4, yy + 1, x1 - 4, yy + 2, SLOT)
        rect(d, x0 + 6, yy + 1, x0 + 14, yy + 1, bd)   # fente
        c = leds[i]
        if c: rect(d, x1 - 7, yy + 1, x1 - 6, yy + 2, c)
    return x0, y0, x1, y1

def face(d, x0, y0, kind, c, cd):
    # écran : zone x0+4..x1-4 (20 px), y0+4..y0+15
    ex1, ex2, ey = x0 + 8, x0 + 18, y0 + 7
    if kind == 'happy':
        rect(d, ex1, ey, ex1 + 1, ey + 2, c); rect(d, ex2, ey, ex2 + 1, ey + 2, c)
        px(d, [(x0+10, y0+11), (x0+11, y0+12), (x0+12, y0+12), (x0+13, y0+12), (x0+14, y0+12), (x0+15, y0+12), (x0+16, y0+11)], c)
        px(d, [(x0+6, y0+11), (x0+7, y0+11), (x0+20, y0+11), (x0+21, y0+11)], cd)  # joues
    elif kind == 'blink':
        rect(d, ex1, ey + 2, ex1 + 1, ey + 2, c); rect(d, ex2, ey + 2, ex2 + 1, ey + 2, c)
        px(d, [(x0+10, y0+11), (x0+11, y0+12), (x0+12, y0+12), (x0+13, y0+12), (x0+14, y0+12), (x0+15, y0+12), (x0+16, y0+11)], c)
        px(d, [(x0+6, y0+11), (x0+7, y0+11), (x0+20, y0+11), (x0+21, y0+11)], cd)
    elif kind == 'worried':
        rect(d, ex1, ey, ex1 + 1, ey + 2, c); rect(d, ex2, ey, ex2 + 1, ey + 2, c)
        px(d, [(ex1 - 1, ey - 1), (ex1, ey - 2), (ex2 + 1, ey - 2), (ex2 + 2, ey - 1)], c)  # sourcils
        px(d, [(x0+10, y0+13), (x0+11, y0+12), (x0+12, y0+12), (x0+13, y0+13), (x0+14, y0+12), (x0+15, y0+12), (x0+16, y0+13)], c)
    elif kind == 'strain':
        px(d, [(ex1-1, ey), (ex1, ey+1), (ex1+1, ey+2), (ex1, ey+3), (ex1-1, ey+4)][:3] + [(ex1, ey+1), (ex1-1, ey+2)], c)
        px(d, [(ex1-1, ey), (ex1, ey+1), (ex1+1, ey+2), (ex1, ey+3), (ex1-1, ey+4)], c)   # >
        px(d, [(ex2+2, ey), (ex2+1, ey+1), (ex2, ey+2), (ex2+1, ey+3), (ex2+2, ey+4)], c)  # <
        rect(d, x0 + 10, y0 + 11, x0 + 16, y0 + 13, c)
        px(d, [(x0+11, y0+12), (x0+13, y0+12), (x0+15, y0+12)], SCR)                       # dents
    elif kind == 'dead':
        for ex in (ex1, ex2):
            px(d, [(ex-1, ey), (ex, ey+1), (ex+1, ey+2), (ex+2, ey+3), (ex+2, ey), (ex+1, ey+1), (ex, ey+2), (ex-1, ey+3)], c)
        rect(d, x0 + 10, y0 + 12, x0 + 16, y0 + 12, c)
        px(d, [(x0+15, y0+13), (x0+15, y0+14)], cd)  # langue
    elif kind == 'sleep':
        rect(d, ex1 - 1, ey + 2, ex1 + 2, ey + 2, c); rect(d, ex2 - 1, ey + 2, ex2 + 2, ey + 2, c)
        rect(d, x0 + 12, y0 + 11, x0 + 14, y0 + 13, cd); px(d, [(x0+13, y0+12)], SCR)
    elif kind.startswith('bar'):
        p = int(kind[3:])  # 0..16
        rect(d, x0 + 6, y0 + 10, x0 + 21, y0 + 12, cd)
        if p: rect(d, x0 + 6, y0 + 10, x0 + 5 + p, y0 + 12, c)
        return

def bubble(d, x, y, sym, c):
    rect(d, x, y + 1, x + 6, y + 7, INK); rect(d, x + 1, y, x + 5, y + 8, INK)
    rect(d, x + 1, y + 1, x + 5, y + 7, WHITE)
    px(d, [(x + 1, y + 9), (x + 2, y + 8)], INK)
    if sym == '!':
        rect(d, x + 3, y + 2, x + 3, y + 4, c); px(d, [(x + 3, y + 6)], c)
    elif sym == '?':
        px(d, [(x+2,y+2),(x+3,y+2),(x+4,y+2),(x+4,y+3),(x+3,y+4),(x+3,y+6)], c)

def drop(d, x, y, c=(120, 190, 255, 255)):
    px(d, [(x, y), (x, y + 1), (x - 1, y + 2), (x, y + 2), (x + 1, y + 2), (x - 1, y + 3), (x, y + 3), (x + 1, y + 3), (x, y + 4)], c)
    px(d, [(x - 1, y + 2)], WHITE)

def puff(d, x, y, r, c, cl):
    d.ellipse((x - r, y - r, x + r, y + r), fill=c)
    if r > 1: px(d, [(x - r + 1, y - r + 1)], cl)

def zed(d, x, y, c, big=False):
    n = 5 if big else 4
    pts = [(x + k, y) for k in range(n)] + [(x + k, y + n - 1) for k in range(n)]
    pts += [(x + n - 1 - k, y + k) for k in range(1, n - 1)]
    px(d, pts, c)

def spark(d, x, y, c=(255, 230, 120, 255)):
    px(d, [(x, y), (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], c); px(d, [(x, y)], WHITE)

def heart(d, x, y, c):
    px(d, [(x,y),(x+1,y),(x+3,y),(x+4,y),(x-1,y+1),(x+5,y+1)] , INK)
    rect(d, x, y + 1, x + 4, y + 2, c); px(d, [(x+2,y+1)], c); rect(d, x + 1, y + 3, x + 3, y + 3, c); px(d, [(x+2, y+4)], c)

def frame(state, i):
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c, cd = COL[state]; g, gd = COL['ok']
    ox = oy = 0; dim = False
    if state == 'ok':
        oy = [0, 0, -1, -1][i]
        leds = [g if (k + i) % 3 else gd for k in range(3)]
        x0, y0, *_ = server(d, ox, oy, state, leds)
        face(d, x0, y0, 'blink' if i == 3 else 'happy', c, cd)
        rect(d, x0 + 21, y0 - 6, x0 + 23, y0 - 5, g if i % 2 else gd)                       # antenne
        if i in (1, 2): heart(d, 40, 4 - i, (229, 83, 110, 255))
    elif state == 'warn':
        leds = [g, c if i % 2 == 0 else cd, g]
        x0, y0, *_ = server(d, ox, oy, state, leds)
        face(d, x0, y0, 'worried', c, cd)
        rect(d, x0 + 21, y0 - 6, x0 + 23, y0 - 5, c if i % 2 == 0 else cd)
        if i % 2 == 0: bubble(d, 39, 0, '!', c)
        drop(d, x0 - 3, y0 + 4 + i * 3)
    elif state == 'load':
        ox = [-1, 1, 0, 1][i]
        rnd = random.Random(i * 7)
        leds = [rnd.choice([c, (255, 200, 80, 255), cd]) for _ in range(3)]
        x0, y0, *_ = server(d, ox, oy, state, leds)
        face(d, x0, y0, 'strain', c, cd)
        rect(d, x0 + 21, y0 - 6, x0 + 23, y0 - 5, c)
        for k, (bx, sp) in enumerate([(16, 0), (24, 2), (31, 1)]):          # vapeur
            t = (i + sp) % 4
            puff(d, bx + ox + (t % 2), 5 - t, 1 + (t > 0), SMOKE_L, WHITE)
        drop(d, x0 - 3, y0 + 3 + (i % 2) * 3); drop(d, x0 + 30, y0 + 6 + ((i + 1) % 2) * 3)
        for k in range(3):                                                    # lignes de vitesse
            if (i + k) % 2: rect(d, 1, 22 + k * 6, 4, 22 + k * 6, c)
    elif state == 'dead':
        dim = True
        leds = [None, (229, 83, 75, 255) if i % 2 == 0 else None, None]
        x0, y0, *_ = server(d, 0, 0, state, leds, dim=True)
        face(d, x0, y0, 'dead', c, cd)
        for k, sp in enumerate([0, 2]):                                       # fumée noire
            t = (i + sp) % 4
            puff(d, 17 + k * 10 + (t % 2), 5 - t + 0, 2 + (t > 1), SMOKE, (100, 102, 115, 255))
        if i == 1: spark(d, x0 + 31, y0 + 21)
        if i == 3: spark(d, x0 - 2, y0 + 30)
    elif state == 'sleep':
        oy = [0, 0, 1, 1][i]
        leds = [cd if k != i % 3 else c for k in range(3)]
        x0, y0, *_ = server(d, ox, oy, state, leds)
        face(d, x0, y0, 'sleep', c, cd)
        for k in range(3):
            t = (i + k) % 4
            zed(d, 37 + t * 2, 15 - t * 4, c if t < 3 else cd, big=(t >= 2))
    elif state == 'update':
        leds = [c if (k == i % 3) else cd for k in range(3)]
        x0, y0, *_ = server(d, ox, oy, state, leds)
        face(d, x0, y0, 'bar%d' % [2, 6, 10, 14, 16, 16][i], c, cd)
        # petit engrenage / spinner au-dessus de la barre
        sx, sy = x0 + 13, y0 + 6
        spin = [[(0,-1),(1,-1)],[(1,0),(1,1)],[(0,1),(-1,1)],[(-1,0),(-1,-1)]]
        for k, sg in enumerate(spin):
            px(d, [(sx + a, sy + b) for a, b in sg], c if k == i % 4 else cd)
        rect(d, x0 + 21, y0 - 6, x0 + 23, y0 - 5, c if i % 2 else cd)
    return im

N = {'ok': 4, 'warn': 4, 'load': 4, 'dead': 4, 'sleep': 4, 'update': 6}
os.makedirs(OUT, exist_ok=True)
for st, n in N.items():
    for i in range(n):
        frame(st, i).resize((S * Z, S * Z), Image.NEAREST).save(f'{OUT}/{st}_{i}.png')
json.dump({'size': [S * Z, S * Z], 'anims': N}, open(f'{OUT}/anims.json', 'w'), indent=1)

# planche de contrôle (fond sombre + fond clair)
sheet = Image.new('RGBA', (S * Z * 6, S * Z * len(N) // 2 * 2), (0, 0, 0, 0))
rows = list(N)
sheet = Image.new('RGBA', (S * 6 * 3, S * len(rows) * 3), (13, 17, 23, 255))
for r, st in enumerate(rows):
    for i in range(N[st]):
        f = frame(st, i).resize((S * 3, S * 3), Image.NEAREST)
        bgc = (13, 17, 23, 255) if i % 2 == 0 else (200, 205, 215, 255)
        tile = Image.new('RGBA', f.size, bgc); tile.alpha_composite(f)
        sheet.paste(tile, (i * S * 3, r * S * 3))
sheet.save('check_mascotte.png')
print('ok', N)
