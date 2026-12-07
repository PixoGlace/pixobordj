"""
Tableau de bord du Raspberry Pi — une page + une petite API JSON.

  GET /                 la page (thème de l'écran des prières, pensée pour 2K)
  GET /api/meta         ville, fuseau, nom du Pi, sources actives
  GET /api/system       CPU, RAM, température, fréquence, disques, réseau
  GET /api/containers   conteneurs Docker (via le proxy en lecture seule), + ceux des autres machines
  GET /api/machines     CPU, RAM, température des autres machines (MACHINES)
  GET /api/prayers      horaires du jour (relais de l'app prières, si activée)
  GET /api/calendar     mois en cours : jours fériés (+ hégirien et fêtes islamiques si prières)
  GET /api/weather      météo (Open-Meteo, seul appel vers Internet)
  GET /api/adguard      statistiques AdGuard   (si ADGUARD_USER / ADGUARD_PASSWORD)
  GET /api/jellyfin     lectures en cours       (si JELLYFIN_API_KEY)
  GET /api/vpn          profils WireGuard + connectés (si WG_PASSWORD)

Chaque source qui échoue renvoie {"error": "..."} : la page reste affichée.
"""

from __future__ import annotations

import base64
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import wraps
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

import calendrier

TZ_NAME = os.getenv("TZ", "Europe/Paris")
TZ = ZoneInfo(TZ_NAME)
CITY = os.getenv("PRAYER_CITY", "")
LAT = os.getenv("PRAYER_LAT", "48.8566")
LON = os.getenv("PRAYER_LON", "2.3522")
HIJRI_OFFSET = int(os.getenv("HIJRI_OFFSET") or 0)
# Prières, date hégirienne et fêtes islamiques : seulement avec le profil compose "prieres"
PRIERES = "prieres" in os.getenv("COMPOSE_PROFILES", "").split(",")

HOST_PROC = Path(os.getenv("HOST_PROC", "/host/proc"))       # /proc de l'hôte (réseau du Pi)
HOSTNAME_FILE = Path(os.getenv("HOSTNAME_FILE", "/host/hostname"))
DISKS = {"Système": str(HOSTNAME_FILE), "Médias": "/media"}   # statvfs d'un fichier = son disque

PRIERES_URL = os.getenv("PRIERES_URL", "http://prieres:8000")
DOCKER_URL = os.getenv("DOCKER_URL", "http://socket-proxy:2375")
ADGUARD_URL = os.getenv("ADGUARD_URL", "http://adguardhome:80")
ADGUARD_USER = os.getenv("ADGUARD_USER", "")
ADGUARD_PASSWORD = os.getenv("ADGUARD_PASSWORD", "")
JELLYFIN_URL = os.getenv("JELLYFIN_URL", "http://jellyfin:8096")
JELLYFIN_API_KEY = os.getenv("JELLYFIN_API_KEY", "")
# Jellyfin 12 refuse X-Emby-Token et ?api_key= : seul cet en-tête est accepté
JELLYFIN_AUTH = {"Authorization": f'MediaBrowser Token="{JELLYFIN_API_KEY}"'}
WG_URL = os.getenv("WG_URL", "http://host.docker.internal:51821")   # wg-easy est sur son propre réseau
WG_USER = os.getenv("WG_USER", "")
WG_PASSWORD = os.getenv("WG_PASSWORD", "")
# Plusieurs machines : "nom=http://IP:port,…" = les tableaux des autres machines (lus en HTTP, rien d'autre)
MACHINES = [tuple(x.strip() for x in m.split("=", 1)) for m in os.getenv("MACHINES", "").split(",") if "=" in m]
WG_ONLINE_SECONDS = 180       # WireGuard refait une poignée de main toutes les 2 min tant que ça discute

app = FastAPI(title="Tableau de bord", docs_url=None, redoc_url=None)
PAGE = (Path(__file__).parent / "dashboard.html").read_text(encoding="utf-8")
# Logo, mascotte et personnage : le dossier animation/ du dépôt, monté en lecture seule (compose.yaml).
# Absent (essai hors Docker) : la page s'affiche sans eux.
app.mount("/sprites", StaticFiles(directory=Path(__file__).parent / "animation", check_dir=False), name="sprites")


# ---------------------------------------------------------------------------
#  Outils
# ---------------------------------------------------------------------------

def get_json(url: str, headers: dict | None = None, timeout: float = 4):
    with urlopen(Request(url, headers=headers or {}), timeout=timeout) as r:
        return json.load(r)


def cached(ttl: float):
    """Garde le résultat `ttl` secondes (plusieurs écrans = une seule requête)."""
    def deco(fn):
        state = {"t": -1e9, "v": None}
        lock = threading.Lock()

        @wraps(fn)
        def wrapper():
            with lock:
                now = time.monotonic()
                if now - state["t"] > ttl:
                    state["v"] = fn()
                    failed = isinstance(state["v"], dict) and "error" in state["v"]
                    state["t"] = now - ttl + 15 if failed else now   # erreur : on réessaie dans 15 s
                return state["v"]
        return wrapper
    return deco


def safe(fn):
    """Une source en panne renvoie {"error": ...} au lieu de casser la page."""
    @wraps(fn)
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except Exception as exc:  # noqa: BLE001 — on affiche l'erreur, quelle qu'elle soit
            return {"error": f"{type(exc).__name__}: {exc}"}
    return wrapper


def read(path: Path | str) -> str:
    return Path(path).read_text().strip()


# ---------------------------------------------------------------------------
#  Matériel du Pi
# ---------------------------------------------------------------------------

def _cpu_times() -> tuple[int, int]:
    v = list(map(int, read("/proc/stat").split("\n", 1)[0].split()[1:]))
    return v[3] + v[4], sum(v)          # (inactif + attente disque, total)


def _net_bytes() -> tuple[int, int] | None:
    try:
        lines = (HOST_PROC / "1/net/dev").read_text().splitlines()[2:]
    except OSError:
        return None
    rx = tx = 0
    for line in lines:
        name, data = line.split(":", 1)
        if name.strip() == "lo" or name.strip().startswith(("docker", "veth", "br-")):
            continue
        f = data.split()
        rx, tx = rx + int(f[0]), tx + int(f[8])
    return rx, tx


def _optional_float(path: str, scale: float) -> float | None:
    try:
        return round(int(read(path)) / scale, 2)
    except (OSError, ValueError):
        return None


@app.get("/api/system")
@safe
def system() -> dict:
    window = 0.5
    i1, t1 = _cpu_times()
    n1 = _net_bytes()
    time.sleep(window)
    i2, t2 = _cpu_times()
    n2 = _net_bytes()

    mem = {k: int(v.split()[0]) * 1024 for k, v in
           (line.split(":", 1) for line in read("/proc/meminfo").splitlines())}
    disks, seen = [], set()
    for label, path in DISKS.items():
        try:
            st, dev = os.statvfs(path), os.stat(path).st_dev
        except OSError:
            continue
        if dev in seen:               # machine sans disque des médias : /media est sur le disque système
            continue
        seen.add(dev)
        total = st.f_blocks * st.f_frsize
        disks.append({"label": label, "total": total, "used": total - st.f_bavail * st.f_frsize})

    return {
        "cpu": round(100 * (1 - (i2 - i1) / max(t2 - t1, 1)), 1),
        "cores": os.cpu_count(),
        "load": [float(x) for x in read("/proc/loadavg").split()[:3]],
        "freq_ghz": _optional_float("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq", 1e6),
        "temp": _optional_float("/sys/class/thermal/thermal_zone0/temp", 1000),
        "mem_total": mem["MemTotal"],
        "mem_used": mem["MemTotal"] - mem["MemAvailable"],
        "uptime": float(read("/proc/uptime").split()[0]),
        "disks": disks,
        "net": None if not (n1 and n2) else {
            "rx": (n2[0] - n1[0]) / window,
            "tx": (n2[1] - n1[1]) / window,
        },
    }


# ---------------------------------------------------------------------------
#  Conteneurs Docker (proxy en lecture seule : pas d'accès direct au socket)
# ---------------------------------------------------------------------------

_prev_cpu: dict[str, tuple[int, int]] = {}
_UNITS = {"second": "s", "minute": "min", "hour": "h", "day": "j", "week": "sem", "month": "mois", "year": "an"}


def _since(status: str) -> str:
    """'Up 3 hours (healthy)' → '3 h' ; 'Up About an hour' → '1 h'."""
    s = re.sub(r"\s*\(.*\)", "", status).removeprefix("Up ").strip()
    s = re.sub(r"^(About an?|Less than a)\s+", "1 ", s)
    m = re.match(r"(\d+)\s+(\w+?)s?$", s)
    return f"{m[1]} {_UNITS.get(m[2], m[2])}" if m else s


def _container(c: dict) -> dict:
    out = {
        "name": c["Names"][0].lstrip("/"),
        "state": c["State"],
        "health": next((h for h in ("unhealthy", "healthy", "starting") if f"({h}" in c["Status"]), None),
        "since": _since(c["Status"]) if c["State"] == "running" else None,
        "cpu": None,
        "mem": None,
    }
    if c["State"] != "running":
        return out
    s = get_json(f"{DOCKER_URL}/containers/{c['Id']}/stats?stream=false&one-shot=true")
    cpu = s.get("cpu_stats", {})
    total, system_ = cpu.get("cpu_usage", {}).get("total_usage", 0), cpu.get("system_cpu_usage", 0)
    prev = _prev_cpu.get(c["Id"])
    _prev_cpu[c["Id"]] = (total, system_)
    if prev and system_ > prev[1]:
        out["cpu"] = round(100 * (total - prev[0]) / (system_ - prev[1]) * (cpu.get("online_cpus") or 1), 1)
    m = s.get("memory_stats", {})
    if m.get("usage"):            # vide si le cgroup mémoire est désactivé (voir README)
        out["mem"] = m["usage"] - m.get("stats", {}).get("inactive_file", 0)
    return out


@cached(4)
@safe
def local_containers() -> dict:
    lst = get_json(f"{DOCKER_URL}/containers/json?all=1")
    with ThreadPoolExecutor(8) as ex:
        items = list(ex.map(_container, lst))
    return {"items": sorted(items, key=lambda c: c["name"])}


def _remote_containers(machine: tuple[str, str]) -> list[dict]:
    name, url = machine
    where = {"host": name, "host_ip": urlparse(url).hostname}      # host_ip : pour ouvrir le service depuis la page
    try:
        items = get_json(f"{url}/api/containers?local=1")["items"]
    except Exception:  # noqa: BLE001 — machine éteinte ou injoignable : on le montre comme une panne
        return [{"name": name, "state": "injoignable", "health": None, "since": None, "cpu": None, "mem": None, **where}]
    return [dict(c, **where) for c in items]


@app.get("/api/containers")
def containers(local: bool = False) -> dict:
    mine = local_containers()
    if local or not MACHINES or "error" in mine:
        return mine
    with ThreadPoolExecutor(len(MACHINES)) as ex:
        others = [c for lst in ex.map(_remote_containers, MACHINES) for c in lst]
    return {"items": mine["items"] + others}


@app.get("/api/machines")
@cached(3)
def machines() -> dict:
    def one(m):
        name, url = m
        try:
            return {"name": name, **get_json(f"{url}/api/system")}
        except Exception as exc:  # noqa: BLE001
            return {"name": name, "error": f"{type(exc).__name__}: {exc}"}
    if not MACHINES:
        return {"items": []}
    with ThreadPoolExecutor(len(MACHINES)) as ex:
        return {"items": list(ex.map(one, MACHINES))}


# ---------------------------------------------------------------------------
#  Prières, calendrier, météo
# ---------------------------------------------------------------------------

@app.get("/api/meta")
def meta() -> dict:
    try:
        host = read(HOSTNAME_FILE)
    except OSError:
        host = "raspberry"
    return {"tz": TZ_NAME, "city": CITY, "hostname": host, "jellyfin": bool(JELLYFIN_API_KEY),
            "adguard": bool(ADGUARD_USER), "vpn": bool(WG_PASSWORD), "prieres": PRIERES}


@app.get("/api/prayers")
@safe
def prayers() -> dict:
    if not PRIERES:
        return {"disabled": True}
    return get_json(f"{PRIERES_URL}/api/today")


@app.get("/api/calendar")
@safe
def calendar(year: int | None = Query(None, ge=1950, le=2070), month: int | None = Query(None, ge=1, le=12)) -> dict:
    today = datetime.now(TZ).date()
    return calendrier.mois(year or today.year, month or today.month, today, HIJRI_OFFSET, islam=PRIERES)


@app.get("/api/weather")
@cached(900)
@safe
def weather() -> dict:
    return get_json(
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={LAT}&longitude={LON}&timezone={TZ_NAME}&forecast_days=7"
        "&current=temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m,is_day"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
        timeout=6,
    )


# ---------------------------------------------------------------------------
#  AdGuard et Jellyfin (facultatifs)
# ---------------------------------------------------------------------------

@app.get("/api/adguard")
@cached(30)
@safe
def adguard() -> dict:
    if not ADGUARD_USER:
        return {"disabled": True}
    token = base64.b64encode(f"{ADGUARD_USER}:{ADGUARD_PASSWORD}".encode()).decode()
    s = get_json(f"{ADGUARD_URL}/control/stats", {"Authorization": f"Basic {token}"})
    return {
        "queries": s.get("num_dns_queries", 0),
        "blocked": s.get("num_blocked_filtering", 0),
        "avg_ms": round(s.get("avg_processing_time", 0) * 1000, 1),
        "hourly": s.get("dns_queries", [])[-24:],
        "hourly_blocked": s.get("blocked_filtering", [])[-24:],
        "top_blocked": [next(iter(d.items())) for d in s.get("top_blocked_domains", [])[:4]],
    }


@cached(300)
def _jellyfin_counts() -> dict:
    return get_json(f"{JELLYFIN_URL}/Items/Counts", JELLYFIN_AUTH)


@app.get("/api/jellyfin")
@cached(10)
@safe
def jellyfin() -> dict:
    if not JELLYFIN_API_KEY:
        return {"disabled": True}
    sessions = get_json(f"{JELLYFIN_URL}/Sessions?activeWithinSeconds=900", JELLYFIN_AUTH)
    playing = []
    for s in sessions:
        item = s.get("NowPlayingItem")
        if not item:
            continue
        play = s.get("PlayState", {})
        runtime = item.get("RunTimeTicks") or 0
        playing.append({
            "user": s.get("UserName", "?"),
            "title": " · ".join(x for x in (item.get("SeriesName"), item.get("Name")) if x),
            "device": s.get("DeviceName", ""),
            "progress": round(100 * play.get("PositionTicks", 0) / runtime) if runtime else None,
            "paused": play.get("IsPaused", False),
            "transcoding": play.get("PlayMethod") == "Transcode",
        })
    c = _jellyfin_counts()
    return {"playing": playing, "movies": c.get("MovieCount", 0), "series": c.get("SeriesCount", 0),
            "episodes": c.get("EpisodeCount", 0), "songs": c.get("SongCount", 0)}


# ---------------------------------------------------------------------------

@app.get("/api/vpn")
@cached(5)
@safe
def vpn() -> dict:
    if not WG_PASSWORD:
        return {"disabled": True}
    token = base64.b64encode(f"{WG_USER}:{WG_PASSWORD}".encode()).decode()
    clients = get_json(f"{WG_URL}/api/client", {"Authorization": f"Basic {token}"})
    now = datetime.now(TZ)
    out = []
    for c in clients:                     # on ne renvoie jamais les clés
        hs = c.get("latestHandshakeAt")
        ago = (now - datetime.fromisoformat(hs.replace("Z", "+00:00"))).total_seconds() if hs else None
        out.append({
            "name": c.get("name", "?"),
            "enabled": c.get("enabled", True),
            "ip": c.get("ipv4Address"),
            "seen_ago": ago,
            "online": c.get("enabled", True) and ago is not None and ago < WG_ONLINE_SECONDS,
            "rx": c.get("transferRx", 0),        # reçu par le Pi = envoyé par l'appareil
            "tx": c.get("transferTx", 0),        # envoyé par le Pi = téléchargé par l'appareil
        })
    out.sort(key=lambda c: (not c["online"], c["seen_ago"] is None, c["seen_ago"] or 0, c["name"]))
    return {"clients": out, "online": sum(c["online"] for c in out)}


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def page() -> str:
    return PAGE


@app.get("/health", include_in_schema=False)
def health() -> dict:
    return {"status": "ok"}
