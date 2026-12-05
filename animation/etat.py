#!/usr/bin/env python3
"""Mascotte homelab : affiche l'état global du Pi avec une animation (foot / Sixel).

  python3 etat.py                 # boucle : détecte l'état toutes les 5 s et anime
  python3 etat.py --demo          # fait défiler tous les états
  python3 etat.py --json          # affiche juste l'état détecté (pour ton tableau)
  python3 etat.py --row 2 --col 150 --scale 0.5

États (du plus grave au plus calme) :
  dead    tous les conteneurs sont arrêtés (ou Docker ne répond plus)
  warn    au moins un conteneur arrêté / malsain, disque presque plein, trop chaud
  update  apt / dpkg en cours
  load    gros calcul : CPU élevé, charge > nb de cœurs, ou chaud
  sleep   la nuit, quand le Pi ne fait presque rien
  ok      tout va bien
"""
import argparse, glob, json, os, shutil, socket, sys, time, http.client, urllib.parse
from datetime import datetime
from sprite import load, cell_size, clear_box

# ---- Seuils : ajuste-les à ton goût -------------------------------------------
SEUILS = {
    'cpu_load': 80,        # % CPU au-dessus duquel on passe en "load"
    'temp_load': 70,       # °C -> "load"
    'temp_warn': 78,       # °C -> "warn"
    'disk_warn': 95,       # % d'occupation d'un disque -> "warn"
    'nuit': (0, 6),        # heures de "sleep" (si CPU < 15 %)
}
DISQUES = os.environ.get('DISQUES', '/').split(',')      # ex: DISQUES=/,/media
FPS = {'ok': 4, 'warn': 5, 'load': 10, 'dead': 4, 'sleep': 3, 'update': 6}
COULEUR = {'ok': '95;211;138', 'warn': '227;179;65', 'load': '255;123;58',
           'dead': '229;83;75', 'sleep': '108;182;255', 'update': '95;211;181'}
LIBELLE = {'ok': 'Tout va bien', 'warn': 'Attention', 'load': 'Gros calcul',
           'dead': 'Services morts', 'sleep': 'Au repos', 'update': 'Mise à jour'}

# ---- Collecte -----------------------------------------------------------------
def docker_containers():
    """Liste des conteneurs via l'API Docker (socket unix ou DOCKER_HOST=tcp://...)."""
    host = os.environ.get('DOCKER_HOST', 'unix:///var/run/docker.sock')
    path = '/containers/json?all=1'
    if host.startswith('tcp://') or host.startswith('http://'):
        u = urllib.parse.urlparse(host.replace('tcp://', 'http://'))
        c = http.client.HTTPConnection(u.hostname, u.port or 2375, timeout=3)
    else:
        class UC(http.client.HTTPConnection):
            def connect(self):
                self.sock = socket.socket(socket.AF_UNIX); self.sock.settimeout(3)
                self.sock.connect(host.replace('unix://', ''))
        c = UC('localhost')
    c.request('GET', path); r = c.getresponse()
    return json.loads(r.read())

_prev = None
def cpu_percent():
    global _prev
    v = list(map(int, open('/proc/stat').readline().split()[1:]))
    idle, tot = v[3] + v[4], sum(v)
    if _prev is None:
        _prev = (idle, tot); time.sleep(0.3); return cpu_percent()
    di, dt = idle - _prev[0], tot - _prev[1]; _prev = (idle, tot)
    return 100 * (1 - di / dt) if dt else 0

def temperature():
    try: return int(open('/sys/class/thermal/thermal_zone0/temp').read()) / 1000
    except Exception: return None

def apt_en_cours():
    for p in glob.glob('/proc/[0-9]*/comm'):
        try:
            if open(p).read().strip() in ('apt', 'apt-get', 'dpkg', 'unattended-upgr'): return True
        except Exception: pass
    return False

def mesurer():
    m = {'cpu': round(cpu_percent()), 'temp': temperature(),
         'charge': round(os.getloadavg()[0] / (os.cpu_count() or 1), 2),
         'disques': {d: round(100 * shutil.disk_usage(d).used / shutil.disk_usage(d).total)
                     for d in DISQUES if os.path.exists(d)},
         'apt': apt_en_cours()}
    try:
        cs = docker_containers()
        m['total'] = len(cs)
        m['up'] = sum(c['State'] == 'running' for c in cs)
        m['malades'] = [c['Names'][0].strip('/') for c in cs
                        if c['State'] != 'running' or '(unhealthy)' in c.get('Status', '')]
    except Exception as e:
        m['total'] = m['up'] = None; m['malades'] = []; m['docker_err'] = str(e)
    return m

def decider(m):
    raisons = []
    if m['total'] is not None and m['total'] > 0 and m['up'] == 0:
        return 'dead', ['aucun conteneur ne tourne']
    if m['total'] is None:
        return 'dead', ['Docker ne répond pas']
    if m['malades']: raisons.append('en panne : ' + ', '.join(m['malades']))
    t = m['temp']
    if t and t >= SEUILS['temp_warn']: raisons.append(f'{t:.0f} °C')
    for d, p in m['disques'].items():
        if p >= SEUILS['disk_warn']: raisons.append(f'disque {d} à {p} %')
    if raisons: return 'warn', raisons
    if m['apt']: return 'update', ['apt / dpkg en cours']
    if m['cpu'] >= SEUILS['cpu_load'] or m['charge'] >= 1.0 or (t and t >= SEUILS['temp_load']):
        r = [f"CPU {m['cpu']} %", f"charge {m['charge']}/cœur"]
        if t and t >= SEUILS['temp_load']: r.append(f'{t:.0f} °C')
        return 'load', r
    h0, h1 = SEUILS['nuit']
    if h0 <= datetime.now().hour < h1 and m['cpu'] < 15:
        return 'sleep', ['nuit calme']
    return 'ok', []

# ---- Affichage ----------------------------------------------------------------
def legende(etat, m, raisons):
    svc = f"{m['up']}/{m['total']} services" if m.get('total') is not None else 'Docker ?'
    t = f" · {m['temp']:.0f} °C" if m.get('temp') else ''
    ligne1 = f"\x1b[1;38;2;{COULEUR[etat]}m{LIBELLE[etat]}\x1b[0m"
    ligne2 = f"\x1b[38;2;125;133;144m{svc} · CPU {m.get('cpu', '?')} %{t}\x1b[0m"
    ligne3 = f"\x1b[38;2;125;133;144m{' · '.join(raisons)[:40]}\x1b[0m" if raisons else ''
    return [ligne1, ligne2, ligne3]

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--row', type=int, default=2); p.add_argument('--col', type=int, default=2)
    p.add_argument('--scale', type=float, default=0.5)
    p.add_argument('--demo', action='store_true'); p.add_argument('--json', action='store_true')
    p.add_argument('--every', type=float, default=5, help='secondes entre deux mesures')
    o = p.parse_args()

    if o.json:
        m = mesurer(); e, r = decider(m)
        print(json.dumps({'etat': e, 'raisons': r, **m}, ensure_ascii=False, indent=1)); return

    cache = {e: load(e, o.scale, folder='homelab') for e in FPS}   # tout encodé une fois
    cell = cell_size()
    (fw, fh) = cache['ok'][1]
    txt_row = o.row + -(-fh // cell[1])
    w = sys.stdout.write
    w('\x1b[?25l')
    demo = list(FPS); di = 0
    etat, m, raisons, t_mesure, i = 'ok', {}, [], 0, 0
    try:
        while True:
            now = time.time()
            if now - t_mesure >= o.every:
                if o.demo:
                    etat = demo[di % len(demo)]; di += 1
                    m = {'up': 7, 'total': 7, 'cpu': 34, 'temp': 60}; raisons = ['démo']
                else:
                    m = mesurer(); etat, raisons = decider(m)
                t_mesure = now
                for k, l in enumerate(legende(etat, m, raisons)):
                    w('\x1b[%d;%dH\x1b[%dX%s' % (txt_row + k, o.col, 42, l))
            frames, _ = cache[etat]
            w(clear_box(o.row, o.col, fw, fh, cell))
            w('\x1b[%d;%dH' % (o.row, o.col) + frames[i % len(frames)])
            sys.stdout.flush(); i += 1
            time.sleep(1 / FPS[etat])
    except KeyboardInterrupt:
        pass
    finally:
        w('\x1b[?25h\n'); sys.stdout.flush()

if __name__ == '__main__':
    main()
