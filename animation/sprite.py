#!/usr/bin/env python3
"""Lecteur d'animations de sprites pour foot (Sixel), sans dépendance hors Pillow.

  python3 sprite.py idle                 # boucle sur IDLE
  python3 sprite.py walk --flip          # marche vers la gauche
  python3 sprite.py run --across         # traverse l'écran en courant
  python3 sprite.py attack --once        # joue une fois puis s'arrête
  python3 sprite.py idle --row 30 --col 120 --scale 0.5
"""
import argparse, json, os, sys, time, shutil
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
FPS = {'idle': 5, 'walk': 9, 'run': 12, 'jump': 8, 'attack': 12,
       'hurt': 8, 'slide': 10, 'die': 5}

def to_sixel(img, colors=63):
    """RGBA -> séquence Sixel. Les pixels transparents gardent le fond du terminal."""
    img = img.convert('RGBA')
    w, h = img.size
    alpha = img.getchannel('A').point(lambda a: 255 if a > 127 else 0)
    q = img.convert('RGB').quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = q.getpalette()[:colors * 3]
    colors = len(pal) // 3            # moins de couleurs si l'image en a peu
    idx, a = q.load(), alpha.load()
    # P2=1 : les pixels non dessinés restent TRANSPARENTS (le fond du terminal se voit)
    out = ['\x1bP0;1;0q"1;1;%d;%d' % (w, h)]
    for i in range(colors):
        r, g, b = pal[i*3:i*3+3]
        out.append('#%d;2;%d;%d;%d' % (i + 1, r * 100 // 255, g * 100 // 255, b * 100 // 255))
    for y0 in range(0, h, 6):
        rows = range(y0, min(y0 + 6, h))
        bands = {}
        for x in range(w):
            for bit, y in enumerate(rows):
                if a[x, y]:
                    c = idx[x, y] + 1
                    bands.setdefault(c, [0] * w)[x] |= 1 << bit
        first = True
        for c, col in bands.items():
            if not first: out.append('$')
            first = False
            out.append('#%d' % c)
            x = 0
            while x < w:
                v = col[x]; n = 1
                while x + n < w and col[x + n] == v: n += 1
                ch = chr(63 + v)
                out.append('!%d%s' % (n, ch) if n > 3 else ch * n)
                x += n
        out.append('-')
    out.append('\x1b\\')
    return ''.join(out)

def cell_size():
    """Taille d'une cellule en pixels (demande à foot via CSI 16 t), sinon 10x20."""
    import termios, tty, select
    try:
        fd = sys.stdin.fileno(); old = termios.tcgetattr(fd)
        tty.setcbreak(fd)
        sys.stdout.write('\x1b[16t'); sys.stdout.flush()
        buf = ''
        while select.select([fd], [], [], 0.2)[0]:
            buf += os.read(fd, 64).decode()
            if buf.endswith('t'): break
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        _, ch, cw = buf.strip('\x1b[t').split(';')
        return int(cw), int(ch)
    except Exception:
        return 10, 20

def clear_box(row, col, w_px, h_px, cell):
    """Efface la zone occupée par le sprite (avec le fond actuel du terminal),
    nécessaire car une image transparente ne recouvre pas l'image précédente."""
    cw, ch = cell
    ncol, nrow = -(-w_px // cw), -(-h_px // ch)
    return ''.join('\x1b[%d;%dH\x1b[%dX' % (row + r, col, ncol) for r in range(nrow))

def load(anim, scale=1.0, flip=False, folder='frames'):
    meta = json.load(open(os.path.join(HERE, folder, 'anims.json')))
    frames = []
    for i in range(meta['anims'][anim]):
        im = Image.open(os.path.join(HERE, folder, f'{anim}_{i}.png'))
        if scale != 1:
            im = im.resize((int(im.width * scale), int(im.height * scale)), Image.NEAREST)
        if flip:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        frames.append(to_sixel(im))   # encodage une seule fois, puis rejoué
    return frames, im.size

def main():
    p = argparse.ArgumentParser()
    p.add_argument('anim', choices=list(FPS))
    p.add_argument('--row', type=int, default=None, help='ligne terminal (1 = haut)')
    p.add_argument('--col', type=int, default=1)
    p.add_argument('--scale', type=float, default=0.6)
    p.add_argument('--flip', action='store_true')
    p.add_argument('--once', action='store_true')
    p.add_argument('--across', action='store_true', help='déplace le perso de gauche à droite')
    p.add_argument('--fps', type=int)
    o = p.parse_args()
    frames, (fw, fh) = load(o.anim, o.scale, o.flip)
    cell = cell_size()
    delay = 1 / (o.fps or FPS[o.anim])
    cols, lines = shutil.get_terminal_size()
    row = o.row or max(1, lines - 12)
    col, step = o.col, 0
    w = sys.stdout.write
    w('\x1b[?25l')                    # cache le curseur
    try:
        while True:
            for f in frames:
                w(clear_box(row, col, fw, fh, cell))       # efface l'image précédente
                if o.across:
                    col = 1 + (step * 2) % max(1, cols - fw // cell[0] - 1); step += 1
                w('\x1b[%d;%dH' % (row, col) + f)
                sys.stdout.flush()
                time.sleep(delay)
            if o.once: break
    except KeyboardInterrupt:
        pass
    finally:
        w('\x1b[?25h\n'); sys.stdout.flush()

if __name__ == '__main__':
    main()
