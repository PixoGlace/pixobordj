#!/usr/bin/env python3
"""
Tableau de bord du Pi en mode terminal, façon btop — remplace Chromium sur l'écran HDMI.

Lit la même API que la page web (/api/*) et l'affiche avec rich : quelques Mo de RAM
au lieu de plusieurs centaines. Seule dépendance : python3-rich (apt).
Grands chiffres en demi-blocs, anneau et courbes en points braille (2×4 points par caractère).
Tout se cale sur la taille du terminal : plus il y a de place, plus on en montre.

  python3 terminal.py [URL]          URL du tableau, par défaut http://localhost:3001
  Ctrl+C pour quitter.
"""

from __future__ import annotations

import json
import math
import os
import sys
import threading
import time
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

from rich import box
from rich.align import Align
from rich.console import Group
from rich.layout import Layout
from rich.live import Live
from rich.panel import Panel
from rich.progress_bar import ProgressBar
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3001").rstrip("/")
# apt / dpkg ne se voit que dans les processus de cette machine : seulement si le tableau est ici
LOCAL = urlparse(BASE).hostname in ("localhost", "127.0.0.1", "::1")

# Secondes entre deux lectures de chaque source
TTL = {"meta": 3600, "system": 2, "containers": 15, "machines": 5, "prayers": 60, "weather": 900,
       "adguard": 60, "jellyfin": 10, "vpn": 30, "calendar": 600}
HISTORY = 300                 # 300 lectures × 2 s = les 10 dernières minutes sur les courbes

# Couleurs du thème de la page (dashboard.html), tirées du logo : pierre ocre, nuit du désert, arches
GOLD, TEAL, GREEN, AMBER, RED = "#f4b765", "#74b3a8", "#6cc787", "#f8a124", "#e0604c"
TEXT, MUTED, FAINT, LINE = "#f6ebdc", "#a8907a", "#6a5444", "#3a2a20"
TRACK = "#2c2019"             # fond de l'anneau des prières et des barres

PRAYERS = [("fajr", "Fajr"), ("dhuhr", "Dhuhr"), ("asr", "Asr"), ("maghrib", "Maghrib"), ("isha", "Isha")]
WMO = [(0, "Ciel dégagé"), (1, "Peu nuageux"), (2, "Partiellement nuageux"), (3, "Couvert"),
       (48, "Brouillard"), (57, "Bruine"), (67, "Pluie"), (77, "Neige"), (82, "Averses"),
       (86, "Averses de neige"), (99, "Orage")]
JOURS = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
MOIS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]

history = {k: deque(maxlen=HISTORY) for k in ("cpu", "temp", "rx", "tx")}

# Sprites du dossier animation/ (racine du dépôt) : mascotte homelab et personnage.
# Sans Pillow ou sans ce dossier, l'écran marche pareil, juste sans images ni état.
ANIM_DIR = Path(__file__).resolve().parents[2] / "animation"
sys.path.insert(0, str(ANIM_DIR))
try:
    import etat
    import sprite
    from PIL import Image
except ImportError:
    etat = sprite = None


# ---------------------------------------------------------------------------
#  Lecture de l'API
# ---------------------------------------------------------------------------

_cache: dict[str, tuple[float, dict]] = {}


def api(name: str) -> dict:
    t, v = _cache.get(name, (-1e9, {}))
    now = time.monotonic()
    if now - t > TTL[name]:
        try:
            with urlopen(f"{BASE}/api/{name}", timeout=5) as r:
                v = json.load(r)
            t = now
        except Exception as exc:  # noqa: BLE001 — une source en panne ne doit pas couper l'écran
            v, t = {"error": f"{type(exc).__name__}: {exc}"}, now - TTL[name] + 15   # on réessaie dans 15 s
        _cache[name] = (t, v)
    return v


# ---------------------------------------------------------------------------
#  Grands chiffres : police 3×5 points, deux points par caractère (▀ ▄ █)
# ---------------------------------------------------------------------------

FONT = {
    "0": ("111", "101", "101", "101", "111"), "1": ("110", "010", "010", "010", "111"),
    "2": ("111", "001", "111", "100", "111"), "3": ("111", "001", "111", "001", "111"),
    "4": ("101", "101", "111", "001", "001"), "5": ("111", "100", "111", "001", "111"),
    "6": ("111", "100", "111", "101", "111"), "7": ("111", "001", "001", "001", "001"),
    "8": ("111", "101", "111", "101", "111"), "9": ("111", "101", "111", "001", "111"),
    ":": ("0", "1", "0", "1", "0"), "-": ("000", "000", "111", "000", "000"),
    "°": ("111", "101", "111", "000", "000"),
}
HALF = {("0", "0"): " ", ("1", "0"): "▀", ("0", "1"): "▄", ("1", "1"): "█"}


def big(s: str) -> list[str]:
    """'15:44' → 3 lignes de texte en demi-blocs."""
    rows = [" ".join(FONT[ch][r] for ch in s).replace(" ", "0") for r in range(5)]
    rows.append("0" * len(rows[0]))
    return ["".join(HALF[a, b] for a, b in zip(rows[i], rows[i + 1])) for i in (0, 2, 4)]


# ---------------------------------------------------------------------------
#  Toile braille : chaque caractère = 2 points de large × 4 de haut
# ---------------------------------------------------------------------------

BITS = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))


class Braille:
    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.dots = [[0] * w for _ in range(h)]
        self.color = [[None] * w for _ in range(h)]

    def dot(self, x: float, y: float, color: str) -> None:
        x, y = round(x), round(y)
        if 0 <= x < 2 * self.w and 0 <= y < 4 * self.h:
            self.dots[y // 4][x // 2] |= BITS[y % 4][x % 2]
            self.color[y // 4][x // 2] = color

    def line(self, x0: float, y0: float, x1: float, y1: float, color: str, dashed: bool = False) -> None:
        n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            if not (dashed and round(x) // 3 % 2):
                self.dot(x, y0 + (y1 - y0) * i / n, color)

    def lines(self) -> list[Text]:
        out = []
        for dots, colors in zip(self.dots, self.color):
            t = Text(no_wrap=True)
            for d, c in zip(dots, colors):
                t.append(chr(0x2800 + d) if d else " ", c)
            out.append(t)
        return out


def resample(values, n: int, span: int = HISTORY) -> list[float | None]:
    """Ramène les `span` dernières lectures à n points (moyenne par tranche) ; None = pas encore de mesure."""
    values = list(values)[-span:]
    pad = span - len(values)
    out = []
    for i in range(n):
        a, b = i * span // n, max((i + 1) * span // n, i * span // n + 1)
        chunk = values[max(a - pad, 0):max(b - pad, 0)]
        out.append(sum(chunk) / len(chunk) if chunk else None)
    return out


class Chart:
    """Courbes sur toute la largeur disponible. series : [(valeurs, couleur, pointillés)]."""

    def __init__(self, series, height: int, top: float | None = None, span: int = HISTORY, step: int = 3):
        self.series, self.height, self.top, self.span, self.step = series, height, top, span, step

    def __rich_console__(self, console, options):
        w = options.max_width
        c = Braille(w, self.height)
        H = 4 * self.height - 1
        n = max(2, min(self.span, w // self.step))   # un point moyen tous les `step` caractères : lignes lisses
        series = [(resample(v, n, self.span), color, dashed) for v, color, dashed in self.series]
        top = self.top or max((x for pts, _, _ in series for x in pts if x is not None), default=0) or 1
        for points, color, dashed in series:
            prev = None
            for i, v in enumerate(points):
                if v is None:
                    prev = None
                    continue
                p = (i * (2 * w - 1) / (n - 1), H - min(v, top) / top * H)
                c.line(*(prev or p), *p, color, dashed)
                prev = p
        yield from c.lines()


def ring(frac: float, inner: list[Text], radius: int) -> list[Text]:
    """Anneau de progression (départ en haut, sens horaire) avec du texte centré à l'intérieur."""
    w, h = radius + 2, (radius + 2) // 2
    c = Braille(w, h)
    cx, cy = w - 0.5, 2 * h - 0.5
    for color, end in ((TRACK, 1.0), (GOLD, max(0.0, min(1.0, frac)))):
        for k in range(int(500 * end) + 1):
            a = 2 * math.pi * k / 500
            for r in (radius, radius - 1, radius - 2, radius - 3):
                c.dot(cx + r * math.sin(a), cy - r * math.cos(a), color)
    lines = c.lines()
    first = (h - len(inner)) // 2
    for i, t in enumerate(inner):
        start = (w - t.cell_len) // 2
        left, _, right = lines[first + i].divide([start, start + t.cell_len])
        lines[first + i] = Text.assemble(left, t, right, no_wrap=True)
    return lines


# ---------------------------------------------------------------------------
#  Petits outils
# ---------------------------------------------------------------------------

def size(n: float | None, suffix: str = "") -> str:
    if n is None:
        return "—"
    for unit in ("o", "Ko", "Mo", "Go", "To"):
        if abs(n) < 1024 or unit == "To":
            return f"{n:.0f} {unit}{suffix}" if unit == "o" else f"{n:.1f} {unit}{suffix}".replace(".", ",")
        n /= 1024
    return ""


def num(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


def thousands(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def wmo(code: int) -> str:
    return next((t for c, t in WMO if code <= c), "")


def countdown(seconds: float) -> str:
    s = max(0, int(seconds))
    h, m, s = s // 3600, s // 60 % 60, s % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def ago(seconds: float | None) -> str:
    if seconds is None:
        return "jamais"
    s = int(seconds)
    return f"il y a {s // 86400} j" if s >= 86400 else f"il y a {s // 3600} h" if s >= 3600 else f"il y a {s // 60} min"


def level(pct: float, warn: float, crit: float) -> str:
    return RED if pct >= crit else AMBER if pct >= warn else TEXT


def grid(*widths) -> Table:
    """Tableau sans bordure ; une largeur None = la colonne qui s'étire (texte coupé avec …)."""
    t = Table.grid(expand=True, padding=(0, 1))
    for w in widths:
        if w is None:
            t.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
        else:
            t.add_column(justify="right", no_wrap=True, min_width=w)
    return t


def two(left, right) -> Table:
    """Une ligne : texte à gauche, texte calé à droite."""
    t = grid(None, 0)
    t.add_row(left, right)
    return t


def card(title: str, *body, subtitle: str | None = None, color: str = TEAL) -> Panel:
    """Panneau façon btop : le titre est posé sur la bordure, pas de ligne perdue."""
    return Panel(Group(*body), title=f"[{color}] {title} [/]", title_align="left",
                 subtitle=f"[{MUTED}] {subtitle} [/]" if subtitle else None, subtitle_align="right",
                 box=box.ROUNDED, border_style=LINE, padding=(0, 1))


def problem(d: dict) -> Text | None:
    if "error" in d:
        return Text(f"indisponible — {d['error']}", style=RED)
    if d.get("disabled"):
        return Text("non configuré (.env)", style=MUTED)
    return None


# ---------------------------------------------------------------------------
#  Les blocs
# ---------------------------------------------------------------------------

def header(meta: dict, p: dict, w: dict, now: datetime, logo: int = 0) -> list[Layout]:
    date = p.get("date_text") or f"{JOURS[now.weekday()]} {now.day} {MOIS[now.month - 1]} {now.year}"
    left = Group(Text(meta.get("hostname", "raspberry"), style=GOLD),
                 Text(date[:1].upper() + date[1:], style=f"bold {TEXT}"),
                 Text(p.get("hijri", {}).get("text", ""), style=MUTED))

    weather = Text()
    c = w.get("current")
    if c:
        info = ["", f"{wmo(c['weather_code'])} · ressenti {c['apparent_temperature']:.0f}°",
                f"{meta.get('city', '')} · vent {c['wind_speed_10m']:.0f} km/h · humidité {c['relative_humidity_2m']} %"
                .lstrip(" ·")]
        weather = Text("\n").join(Text.assemble((d, TEXT), "  ", (i, MUTED))
                                  for d, i in zip(big(f"{c['temperature_2m']:.0f}°"), info))

    clock = big(now.strftime("%H:%M"))
    clock = Text("\n").join([Text(clock[0], TEXT), Text(clock[1], TEXT),
                             Text.assemble((clock[2], TEXT), (now.strftime(":%S"), FAINT))])
    # Le bloc est calé à droite, mais ses lignes restent alignées entre elles (sinon les chiffres se décalent)
    weather.justify = clock.justify = "left"

    # Zones : logo (vide, Sixel posé par Sprites) | texte | scène vide (le personnage y marche) | météo | horloge
    return [*([Layout(Text(" "), name="logo", size=logo + 1)] if logo else []), Layout(left, size=max(t.cell_len for t in left.renderables) + 2), Layout(Text(" "), name="scene"),   # Text() vide = « rien » pour rich
            Layout(weather, size=max((t.cell_len for t in weather.split()), default=0) + 4),
            Layout(clock, size=max(t.cell_len for t in clock.split()))]


def prayers_block(p: dict, now: datetime, radius: int) -> Panel:
    if err := problem(p):
        return card("Prières", err, color=GOLD)
    nxt = p["next"]
    at = datetime.fromisoformat(nxt["iso"])
    times = {k: datetime.fromisoformat(p["timings_iso"][k]) for k, _ in PRAYERS}
    # Début de l'intervalle : la dernière prière passée (avant le Fajr : l'Isha de la veille)
    prev = max((t for t in times.values() if t <= now), default=times["isha"] - timedelta(days=1))
    frac = (now - prev) / (at - prev) if at > prev else 1

    cd = countdown((at - now).total_seconds())
    digits = big(cd)
    inner = [Text(nxt["label"], style=GOLD), Text()]
    inner += [Text(r, style=f"bold {TEXT}") for r in digits] if len(digits[0]) <= radius - 6 \
        else [Text(cd, style=f"bold {TEXT}")]
    inner += [Text(), Text(f"à {nxt['time']}", style=MUTED)]

    t = grid(None, 0)
    for key, label in PRAYERS:
        if key == nxt["name"]:
            style, label = GOLD, "▶ " + label
        else:
            style = MUTED if times[key] <= now else TEXT       # déjà passée aujourd'hui
        t.add_row(Text(label, style=style), Text(p["timings"][key], style=style))
    return card("Prières", Align.center(Group(*ring(frac, inner, radius))), Text(), t, subtitle=f"Chourouq {p['timings']['sunrise']}", color=GOLD)


def weather_block(w: dict, rows: int) -> Panel:
    if "daily" not in w:
        return card("Météo", problem(w) or Text())
    d = w["daily"]
    t = grid(4, None, 9, 5)
    t.columns[0].justify = "left"
    for i in range(min(rows, len(d["time"]))):
        day = "auj." if i == 0 else JOURS[datetime.fromisoformat(d["time"][i]).weekday()]
        rain = d["precipitation_probability_max"][i]
        t.add_row(Text(day, style=MUTED), Text(wmo(d["weather_code"][i]), style=TEXT),
                  f"{d['temperature_2m_max'][i]:.0f}° / {d['temperature_2m_min'][i]:.0f}°",
                  Text(f"{rain} %", style=TEAL if rain >= 30 else FAINT))
    return card("Météo", t, subtitle="pluie")


def system_block(s: dict, rows: int, machines: list[dict] = ()) -> Panel:
    """rows : lignes disponibles dans le panneau ; les courbes prennent tout ce qui reste.
    machines : les autres machines (plusieurs machines), une ligne chacune."""
    if err := problem(s):
        return card("Système", err)
    disks = s.get("disks", [])
    fixed = 8 + len(disks) + len(machines) - (0 if s.get("net") else 2)       # tout sauf les courbes
    charts = max(4, rows - fixed)
    cpu_h, net_h = (charts - charts // 2, charts // 2) if s.get("net") else (charts, 0)

    temp = s.get("temp")
    body = [
        two(Text.assemble(("CPU ", MUTED), (f"{s['cpu']:.0f} %", f"bold {TEXT}")),
            Text.assemble((f"{temp:.0f} °C" if temp else "", level(temp or 0, 65, 75)),
                          (f" · {num(s['freq_ghz'])} GHz" if s.get("freq_ghz") else "", MUTED))),
        Chart([(history["cpu"], TEAL, False), (history["temp"], GOLD, True)], cpu_h, top=100),
        Text.assemble(("— ", TEAL), ("CPU · ", MUTED), ("- - ", GOLD), ("temp. · 10 min", MUTED)),
        Text(),
    ]
    if s.get("net"):
        body += [
            two(Text("Réseau", style=MUTED),
                Text.assemble((f"↓ {size(s['net']['rx'], '/s')}", TEAL), "  ", (f"↑ {size(s['net']['tx'], '/s')}", GOLD))),
            Chart([(history["rx"], TEAL, False), (history["tx"], GOLD, False)], net_h),
            Text(),
        ]
    t = grid(None, 0)
    t.add_row(Text("Charge", style=MUTED), Text.assemble(" ".join(num(x, 2) for x in s["load"]),
                                                          (f"  ({s['cores']} cœurs)", MUTED)))
    t.add_row(Text("Mémoire", style=MUTED), f"{num(s['mem_used'] / 2**30)} / {num(s['mem_total'] / 2**30)} Go")
    for disk in disks:
        pct = 100 * disk["used"] / disk["total"]
        t.add_row(Text(disk["label"], style=MUTED),
                  Text.assemble((f"{size(disk['total'] - disk['used'])} libres  ", MUTED),
                                (f"{pct:.0f} %" + (" ▲" if pct >= 85 else ""), AMBER if pct >= 85 else TEXT)))
    days, rest = divmod(int(s["uptime"]), 86400)
    t.add_row(Text("Allumé", style=MUTED), f"{days} j {rest // 3600} h")
    for m in machines:
        if "cpu" not in m:
            t.add_row(Text(m["name"], style=MUTED), Text("injoignable", style=RED))
            continue
        temp = f" · {m['temp']:.0f} °C" if m.get("temp") is not None else ""
        t.add_row(Text(m["name"], style=MUTED),
                  Text.assemble((f"{m['cpu']:.0f} %", level(m["cpu"], 50, 80)),
                                (f" · {num(m['mem_used'] / 2**30)}/{num(m['mem_total'] / 2**30)} Go{temp}", MUTED)))
    return card("Système", *body, t)


def containers_block(c: dict, rows: int, wide: bool = True) -> Panel:
    if err := problem(c):
        return card("Conteneurs", err)
    items = c.get("items", [])
    bad = [i for i in items if i["state"] != "running" or i["health"] == "unhealthy"]
    good = sorted((i for i in items if i not in bad), key=lambda i: i["name"])
    shown = bad + good
    if len(shown) > rows:                       # pas la place : les pannes, puis les plus gourmands
        keep = {id(i) for i in (bad + sorted(good, key=lambda i: -(i.get("mem") or 0)))[:max(0, rows - 1)]}
        shown = [i for i in shown if id(i) in keep]         # la dernière ligne : « + N autres »
    t = grid(None, 5, 6, 7) if wide else grid(None, 6, 7)    # étroit : on sacrifie « depuis » aux noms
    for i in shown:
        host = (f" {i['host']}", FAINT) if i.get("host") else ""          # plusieurs machines : où il tourne
        if i in bad:
            t.add_row(Text.assemble(("● ", RED), (i["name"], RED), host), *[""] * (2 if wide else 1),
                      Text(i["health"] or i["state"], style=RED))
            continue
        cpu = i.get("cpu")
        since = [Text(i.get("since") or "", style=FAINT)] if wide else []
        t.add_row(Text.assemble(("● ", AMBER if i["health"] == "starting" else GREEN), (i["name"], TEXT), host), *since,
                  Text("—" if cpu is None else f"{num(cpu)} %", style=level(cpu or 0, 5, 50) if cpu else FAINT),
                  Text(f"{(i.get('mem') or 0) / 2**20:.0f} Mo" if i.get("mem") else "—", style=MUTED))
    rest = len(items) - len(shown)
    body = [t, Text(f"+ {rest} autre{'s' if rest > 1 else ''}", style=MUTED)] if rest > 0 else [t]
    return card(f"Conteneurs {len(items) - len(bad)}/{len(items)}", *body,
                subtitle="depuis · CPU · RAM" if wide else "CPU · RAM")


def jellyfin_block(j: dict) -> Panel:
    if err := problem(j):
        return card("Jellyfin", err)
    body = []
    for p in j["playing"]:
        state = ("‖ ", MUTED) if p["paused"] else ("▶ ", GOLD)
        body.append(two(Text.assemble(state, (p["user"], TEXT), "  ", (p["title"], MUTED)),
                        Text("transcodage", style=AMBER) if p.get("transcoding") else Text(p.get("device", ""), style=FAINT)))
        if p.get("progress") is not None:
            bar = ProgressBar(total=100, completed=p["progress"], complete_style=FAINT if p["paused"] else TEAL, style=TRACK)
            body.append(two(bar, Text(f"{p['progress']} %", MUTED)))
    if not body:
        body.append(Text("Rien en lecture", style=FAINT))
    counts = f"{j['movies']} films · {j['series']} séries · {thousands(j['episodes'])} ép."
    return card(f"Jellyfin · {len(j['playing'])} en lecture" if j["playing"] else "Jellyfin", *body, subtitle=counts)


def jellyfin_rows(j: dict) -> int:
    return 2 + max(1, sum(2 if p.get("progress") is not None else 1 for p in j.get("playing", [])))


def vpn_block(v: dict) -> Panel:
    if err := problem(v):
        return card("VPN", err)
    t = grid(None, 10)
    for c in v["clients"]:
        if c["online"]:
            status = Text.assemble(("en ligne", GREEN), (f"  ↓ {size(c['tx'])}", MUTED))
        else:
            status = Text(ago(c["seen_ago"]) if c["enabled"] else "désactivé", style=FAINT)
        t.add_row(Text.assemble(("● ", GREEN if c["online"] else FAINT), (c["name"], TEXT if c["enabled"] else FAINT)), status)
    if not v["clients"]:
        t.add_row(Text("Aucun profil", style=FAINT), "")
    return card(f"VPN · {v['online']}/{len(v['clients'])} connectés", t, subtitle="WireGuard")


def adguard_block(a: dict, rows: int = 9) -> Panel:
    if err := problem(a):
        return card("AdGuard", err)
    pct = 100 * a["blocked"] / a["queries"] if a["queries"] else 0
    top = a.get("top_blocked", [])[:2]
    chart_h = max(3, rows - 2 - 2 - len(top))           # la courbe prend la place libre
    body = [
        two(Text.assemble(("Requêtes ", MUTED), (thousands(a["queries"]), f"bold {TEXT}")),
            Text.assemble(("bloquées ", MUTED), (f"{thousands(a['blocked'])} · {pct:.0f} %", AMBER))),
        Chart([(a.get("hourly", []), TEAL, False), (a.get("hourly_blocked", []), GOLD, False)], chart_h, span=24, step=1),
        Text.assemble(("— ", TEAL), ("requêtes · ", MUTED), ("— ", GOLD), ("bloquées · 24 h", MUTED)),
    ]
    for dom, n in top:
        body.append(two(Text(dom, style=MUTED), Text(thousands(n), style=FAINT)))
    return card("AdGuard", *body, subtitle=f"{num(a['avg_ms'])} ms")


def calendar_block(c: dict) -> Panel:
    if err := problem(c):
        return card("Calendrier", err)
    # Lignes du mois écrites à la main : 7 cases de 2 caractères, alignement exact
    month = [Text(" ").join(Text(j, style=FAINT) for j in ("lu", "ma", "me", "je", "ve", "sa", "di"))]
    for week in c["weeks"]:
        cells = []
        for day in week:
            kinds = {e["kind"] for e in day["events"]}
            if day["today"]:
                style = f"bold #0c1116 on {GOLD}"
            elif not day["in_month"]:
                style = LINE
            elif "islam" in kinds:
                style = f"bold {TEAL}"
            elif "ferie" in kinds:
                style = f"bold {AMBER}"
            else:
                style = MUTED if day["weekend"] else TEXT
            cells.append(Text(f"{day['day']:>2}", style=style))
        month.append(Text(" ").join(cells))

    # À côté de la grille : les prochains événements, autant que de lignes
    events = grid(None, 6)
    for e in c.get("upcoming", [])[:len(c["weeks"]) + 1]:
        d = datetime.fromisoformat(e["date"])
        n = e["in_days"]
        when = "auj." if n == 0 else "demain" if n == 1 else f"J-{n}"
        events.add_row(Text.assemble((e["name"], TEAL if e["kind"] == "islam" else AMBER),   # la date cède en premier
                                     (f"  {d.day} {MOIS[d.month - 1]}", FAINT)),
                       Text(when, style=GOLD if n <= 7 else MUTED))
    body = Table.grid(expand=True, padding=(0, 3))
    body.add_column(no_wrap=True)
    body.add_column(ratio=1)
    body.add_row(Group(*month), events)
    return card(c["title"][:1].upper() + c["title"][1:], body, subtitle=c.get("hijri_title"))


def homelab_state(d: dict) -> dict:
    """État global (ok, warn, load, dead, sleep, update) avec les règles d'animation/etat.py,
    calculé à partir de l'API au lieu de /proc et du socket Docker."""
    s, c = d["system"], d["containers"]
    m = {"cpu": round(s.get("cpu", 0)), "temp": s.get("temp"),
         "charge": round(s["load"][0] / (s.get("cores") or 1), 2) if "load" in s else 0,
         "disques": {k["label"]: round(100 * k["used"] / k["total"]) for k in s.get("disks", []) if k["total"]},
         "apt": LOCAL and etat.apt_en_cours(), "total": None, "up": None, "malades": []}
    if "items" in c:
        items = c["items"]
        m.update(total=len(items), up=sum(i["state"] == "running" for i in items),
                 malades=[i["name"] for i in items if i["state"] != "running" or i["health"] == "unhealthy"])
    e, raisons = etat.decider(m)
    return {"etat": e, "raisons": raisons, "m": m}


def state_block(st: dict, art: tuple[int, int] | None) -> Panel:
    """Panneau « Homelab » : la mascotte (Sixel, posée par Sprites dans la zone vide) et l'état en clair."""
    e, m = st["etat"], st["m"]
    color = f"rgb({etat.COULEUR[e].replace(';', ',')})"
    services = f"{m['up']}/{m['total']} services" if m.get("total") is not None else "Docker ?"
    temp = f" · {m['temp']:.0f} °C" if m.get("temp") else ""
    lines = [Text(etat.LIBELLE[e], style=f"bold {color}"), Text(services, style=MUTED),
             Text(f"CPU {m['cpu']} %{temp}", style=MUTED)]
    reasons = [r for r in st["raisons"] if not r.startswith("CPU")]     # le CPU est déjà sur la ligne au-dessus
    if reasons:
        lines.append(Text(" · ".join(reasons), style=color))
    for line in lines:
        line.no_wrap, line.overflow = True, "ellipsis"
    if not art:
        return card("Homelab", *lines)
    cols, rows = art
    t = Table.grid(expand=True, padding=(0, 2))
    t.add_column(width=cols)                       # zone laissée vide : la mascotte s'y dessine
    t.add_column(ratio=1, no_wrap=True, overflow="ellipsis")
    t.add_row(Text("\n" * (rows - 1)), Group(*[Text()] * ((rows - len(lines)) // 2), *lines))
    return card("Homelab", t)


# ---------------------------------------------------------------------------

def render(d: dict, now: datetime, width: int = 133, height: int = 38, art: tuple[int, int] | None = None,
           logo: int = 0) -> Layout:
    """d : une réponse par source de TTL (+ "etat") — séparé de la boucle pour pouvoir le tester.
    art : taille de la mascotte en cases si elle est affichée (Sixel), sinon None ; logo : sa largeur en cases."""
    body_h = height - 4                                   # en-tête (3) + filet (1)
    root = Layout()
    root.split_column(Layout(name="head", size=3), Layout(Rule(style=LINE), size=1), Layout(name="body"))
    # De vrais enfants (pas des Layout imbriqués en contenu) : Sprites retrouve ainsi leur position
    root["head"].split_row(*header(d["meta"], d["prayers"], d["weather"], now, logo))

    # Gauche : l'anneau des prières aussi grand que possible, la météo prend le reste
    inner_w = width * 4 // 13 - 4
    left = Layout(name="left", ratio=4)
    if d["prayers"].get("disabled"):                      # prières désactivées : la météo seule
        left.update(weather_block(d["weather"], body_h - 2))
    else:
        radius = max(16, min(36, inner_w - 4))
        while radius > 16 and body_h - ((radius + 2) // 2 + 8) < 5:
            radius -= 2
        prayers_h = (radius + 2) // 2 + 8                 # anneau + vide + 5 prières + bordures
        left.split_column(Layout(prayers_block(d["prayers"], now, radius), size=prayers_h),
                          Layout(weather_block(d["weather"], body_h - prayers_h - 2)))

    # Milieu : le calendrier à sa taille, le système (et ses courbes) prend le reste
    cal = d.get("calendar", {})
    cal_h = 3 + len(cal["weeks"]) if "weeks" in cal else 3
    mid = Layout(name="mid", ratio=5)
    mid.split_column(Layout(system_block(d["system"], body_h - cal_h - 2, d.get("machines", {}).get("items", []))), Layout(calendar_block(cal), size=cal_h))

    # Droite : état du homelab, conteneurs, Jellyfin et VPN à leur taille, AdGuard prend le reste
    st = d.get("etat")
    state_h = max(art[1] if art else 0, 3 + bool(st["raisons"])) + 2 if st else 0   # mascotte ou texte, le plus haut
    vpn_h = 2 + max(1, len(d["vpn"].get("clients", [])))
    jelly_h = jellyfin_rows(d["jellyfin"])
    others = state_h + vpn_h + jelly_h
    # Conteneurs avant AdGuard : tous si possible, en laissant au moins 3 lignes à AdGuard
    need = len(d["containers"]["items"]) + 2 if "items" in d["containers"] else 3
    cont_h = max(3, min(need, body_h - others - 3))
    ad_rows = body_h - others - cont_h                   # AdGuard prend tout le reste
    right = Layout(name="right", ratio=4)
    right.split_column(*([Layout(state_block(st, art), name="etat", size=state_h)] if st else []),
                       Layout(containers_block(d["containers"], cont_h - 2, inner_w >= 36), size=cont_h),
                       Layout(jellyfin_block(d["jellyfin"]), size=jelly_h),
                       Layout(vpn_block(d["vpn"]), size=vpn_h),
                       Layout(adguard_block(d["adguard"], ad_rows)))

    root["body"].split_row(left, mid, right)
    return root


# ---------------------------------------------------------------------------
#  Sprites en Sixel, dessinés par-dessus l'écran de rich (seulement si le terminal sait, ex. foot)
# ---------------------------------------------------------------------------

# Le personnage suit l'état du homelab : il patrouille, court, dort, a mal ou tombe
HERO = {"ok": "walk", "update": "walk", "load": "run", "sleep": "idle", "warn": "hurt", "dead": "die"}
STEP = {"walk": 1, "run": 2}                       # cases parcourues par image ; les autres restent sur place


def probe_terminal() -> tuple[bool, tuple[int, int]]:
    """Demande au terminal s'il affiche le Sixel (réponse DA1 contenant 4) et la taille d'une case en pixels."""
    if sprite is None or not sys.stdin.isatty():
        return False, (10, 20)
    import select
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    buf = ""
    try:
        tty.setcbreak(fd)
        sys.stdout.write("\x1b[c")
        sys.stdout.flush()
        while not buf.endswith("c") and select.select([fd], [], [], 0.3)[0]:
            buf += os.read(fd, 64).decode(errors="ignore")
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
    params = buf.lstrip("\x1b[?").rstrip("c").split(";")
    return "4" in params[1:], sprite.cell_size()


class Sprites:
    def __init__(self, cell: tuple[int, int]):
        self.cell = cw, ch = cell
        k = max(1, 6 * ch // 48)                   # mascotte dessinée sur 48 px : multiple entier → pixels nets
        self.m_px = (48 * k, 48 * k)
        self.art = (-(-self.m_px[0] // cw), -(-self.m_px[1] // ch))
        h = 3 * ch                                  # personnage : la hauteur de l'en-tête (3 lignes)
        self.h_scale = h / 201
        self.h_px = (round(267 * self.h_scale), h)
        self.h_cols = -(-self.h_px[0] // cw)
        logo = Image.open(ANIM_DIR / "logo.png").convert("RGBA")       # logo : lui aussi sur les 3 lignes de l'en-tête
        logo = logo.resize((round(logo.width * h / logo.height), h), Image.LANCZOS)
        self.logo_cols = -(-logo.width // cw)
        self.logo_img, self.logo_at = sprite.to_sixel(logo), None
        self.meta = {f: json.loads((ANIM_DIR / f / "anims.json").read_text()) for f in ("homelab", "frames")}
        self.cache: dict = {}
        self.mascot = self.lane = None             # positions à l'écran, relues après chaque rendu
        self.shown: dict = {}
        self.x, self.dir, self.anim, self.t0, self.i = 0, 1, None, 0.0, -1

    def frames(self, folder: str, anim: str, flip: bool = False) -> list[str]:
        """Images encodées en Sixel une seule fois, à la première utilisation."""
        key = (folder, anim, flip)
        if key not in self.cache:
            out = []
            for n in range(self.meta[folder]["anims"][anim]):
                im = Image.open(ANIM_DIR / folder / f"{anim}_{n}.png").convert("RGBA")
                if folder == "homelab":
                    im = im.resize(self.m_px, Image.NEAREST)
                else:                               # personnage détaillé : réduction lissée
                    im = im.resize(self.h_px, Image.LANCZOS)
                if flip:
                    im = im.transpose(Image.FLIP_LEFT_RIGHT)
                out.append(sprite.to_sixel(im))
            self.cache[key] = out
        return self.cache[key]

    def locate(self, root: Layout) -> None:
        """Retrouve où rich a placé la zone de la mascotte et la scène de l'en-tête (positions 1-based)."""
        regions = {name: root.map[root[name]].region for name in ("etat", "scene", "logo") if self._has(root, name)}
        r = regions.get("logo")
        self.logo_at = (r.y + 1, r.x + 1) if r else None
        r = regions.get("etat")
        self.mascot = (r.y + 2, r.x + 3) if r else None             # bordure + marge du panneau
        s = regions.get("scene")
        width = s.width - self.h_cols - 2 if s else -1
        self.lane = (s.y + 1, s.x + 2, width) if width > 0 else None
        if self.lane:
            self.x = min(self.x, width)

    @staticmethod
    def _has(root: Layout, name: str) -> bool:
        try:
            return root[name] in root.map
        except KeyError:
            return False

    def draw(self, t: float, state: str, force: bool = False) -> str:
        """Séquences à écrire pour ce tick ; force = tout redessiner (rich vient de repeindre l'écran)."""
        out = []
        if force and self.logo_at:                  # image fixe : seulement quand rich a repeint l'écran
            out.append(f"\x1b[{self.logo_at[0]};{self.logo_at[1]}H" + self.logo_img)
        if self.mascot:
            frames = self.frames("homelab", state)
            n = int(t * etat.FPS[state]) % len(frames)
            if force or self.shown.get("m") != (state, n):
                row, col = self.mascot
                out.append(sprite.clear_box(row, col, *self.m_px, self.cell) + f"\x1b[{row};{col}H" + frames[n])
                self.shown["m"] = (state, n)
        if self.lane:
            anim = HERO[state]
            if anim != self.anim:
                self.anim, self.t0, self.i = anim, t, -1
            count = self.meta["frames"]["anims"][anim]
            i = int((t - self.t0) * sprite.FPS[anim])
            if anim == "die":
                i = min(i, count - 1)               # tombe une fois et reste au sol
            row, col0, width = self.lane
            old = self.shown.get("h")
            if i != self.i:
                if self.i >= 0:                     # une image de plus : on avance, demi-tour au bord
                    self.x += self.dir * STEP.get(anim, 0)
                    if not 0 <= self.x <= width:
                        self.dir = -self.dir
                        self.x = max(0, min(width, self.x))
                self.i = i
            key = (anim, i % count, self.x, self.dir)
            if force or old != key:
                if old:
                    out.append(sprite.clear_box(row, col0 + old[2], *self.h_px, self.cell))
                frame = self.frames("frames", anim, flip=self.dir < 0)[i % count]
                out.append(f"\x1b[{row};{col0 + self.x}H" + frame)
                self.shown["h"] = key
        return "".join(out)


# ---------------------------------------------------------------------------

data: dict = {name: {} for name in TTL}


def record(s: dict) -> None:
    history["cpu"].append(s["cpu"])
    if s.get("temp") is not None:
        history["temp"].append(s["temp"])
    if s.get("net"):
        history["rx"].append(s["net"]["rx"])
        history["tx"].append(s["net"]["tx"])


def collect() -> None:
    """Thread de collecte : les appels réseau (jusqu'à 5 s) ne figent jamais l'animation."""
    last = None
    while True:
        new = {name: api(name) for name in TTL}
        if "cpu" in new["system"] and _cache["system"][0] != last:    # une valeur par lecture, pas par seconde
            last = _cache["system"][0]
            record(new["system"])
        if etat:
            new["etat"] = homelab_state(new)
        data.update(new)
        time.sleep(1)


def main() -> None:
    sixel, cell = probe_terminal()
    sprites = Sprites(cell) if sixel and etat else None
    threading.Thread(target=collect, daemon=True).start()
    while not all(data[name] for name in TTL):             # première collecte complète avant d'afficher
        time.sleep(0.1)
    out = sys.stdout
    next_frame = 0.0
    with Live(screen=True, auto_refresh=False) as live:
        while True:
            t = time.monotonic()
            st = data.get("etat", {}).get("etat", "ok")
            # Mise à jour synchronisée (mode 2026) : foot affiche écran + sprites d'un seul coup, sans clignoter
            out.write("\x1b[?2026h")
            redraw = t >= next_frame
            if redraw:
                tz = datetime.fromisoformat(data["prayers"]["now"]).tzinfo if "now" in data["prayers"] else None
                root = render(data, datetime.now(tz), live.console.width, live.console.height,
                              sprites.art if sprites else None, sprites.logo_cols if sprites else 0)
                live.update(root, refresh=True)
                next_frame = t + 1
                if sprites:
                    sprites.locate(root)
            if sprites:
                out.write(sprites.draw(t, st, force=redraw))
            out.write("\x1b[?2026l")
            out.flush()
            time.sleep(1 / 15 if sprites else max(0.05, next_frame - time.monotonic()))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
