"""
API des horaires de prière — auto-hébergée, sans service extérieur.

Routes :
  GET /                         page plein écran (pour l'écran du serveur)
  GET /widget                   liste compacte (widget iframe de Homepage)
  GET /api/today                horaires du jour + prochaine prière
  GET /api/next                 prochaine prière uniquement
  GET /api/day/AAAA-MM-JJ       horaires d'un jour
  GET /api/month/AAAA/MM        horaires d'un mois entier
  GET /api/config               réglages utilisés
  GET /health                   état du service
  GET /docs                     documentation interactive (générée par FastAPI)

Réglages : variables d'environnement (voir global.env.example).
"""

from __future__ import annotations

import calendar
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Path as PathParam
from fastapi.responses import HTMLResponse
from hijridate import Gregorian

from prayertimes import METHODS, PRAYERS, Method, Settings, next_prayer, prayer_times

# ---------------------------------------------------------------------------
#  Réglages depuis l'environnement
# ---------------------------------------------------------------------------


def _env_float(name: str, default: float | None = None) -> float | None:
    value = os.getenv(name, "").strip()
    return float(value) if value else default


def _parse_tune(raw: str) -> dict[str, float]:
    """"fajr:0,dhuhr:5,isha:-2" → {"fajr": 0, "dhuhr": 5, "isha": -2}"""
    tune: dict[str, float] = {}
    for part in filter(None, (p.strip() for p in raw.split(","))):
        name, _, minutes = part.partition(":")
        name = name.strip().lower()
        if name not in PRAYERS:
            raise ValueError(f"PRAYER_TUNE : prière inconnue '{name}' (attendu : {', '.join(PRAYERS)})")
        tune[name] = float(minutes)
    return tune


def load_settings() -> tuple[Settings, str]:
    method_key = os.getenv("PRAYER_METHOD", "UOIF").strip().upper()
    if method_key == "CUSTOM":
        method = Method(
            "Personnalisée",
            fajr_angle=_env_float("PRAYER_FAJR_ANGLE", 12),
            isha_angle=_env_float("PRAYER_ISHA_ANGLE"),
            isha_minutes=_env_float("PRAYER_ISHA_MINUTES"),
        )
        if method.isha_angle is None and method.isha_minutes is None:
            raise ValueError("Méthode CUSTOM : définis PRAYER_ISHA_ANGLE ou PRAYER_ISHA_MINUTES")
    elif method_key in METHODS:
        method = METHODS[method_key]
    else:
        raise ValueError(f"PRAYER_METHOD inconnue : {method_key} (choix : {', '.join(METHODS)}, CUSTOM)")

    asr = os.getenv("PRAYER_ASR", "STANDARD").strip().upper()
    if asr not in ("STANDARD", "HANAFI"):
        raise ValueError("PRAYER_ASR doit valoir STANDARD ou HANAFI")

    high_lat = os.getenv("PRAYER_HIGH_LAT", "ANGLE_BASED").strip().upper()
    if high_lat not in ("ANGLE_BASED", "NIGHT_MIDDLE", "ONE_SEVENTH", "NONE"):
        raise ValueError("PRAYER_HIGH_LAT doit valoir ANGLE_BASED, NIGHT_MIDDLE, ONE_SEVENTH ou NONE")

    lat, lon = _env_float("PRAYER_LAT"), _env_float("PRAYER_LON")
    if lat is None or lon is None:
        raise ValueError("PRAYER_LAT et PRAYER_LON sont obligatoires")

    settings = Settings(
        latitude=lat,
        longitude=lon,
        timezone=os.getenv("TZ", "Europe/Paris"),
        elevation=_env_float("PRAYER_ELEVATION", 0) or 0,
        method=method,
        asr_factor=2 if asr == "HANAFI" else 1,
        high_lat_rule=high_lat,
        tune=_parse_tune(os.getenv("PRAYER_TUNE", "")),
    )
    return settings, os.getenv("PRAYER_CITY", "").strip()


SETTINGS, CITY = load_settings()
TZ = ZoneInfo(SETTINGS.timezone)
HIJRI_OFFSET = int(os.getenv("HIJRI_OFFSET", "0") or 0)

# ---------------------------------------------------------------------------
#  Textes en français
# ---------------------------------------------------------------------------

LABELS = {
    "fajr": ("Fajr", "الفجر"),
    "sunrise": ("Chourouq", "الشروق"),
    "dhuhr": ("Dhuhr", "الظهر"),
    "asr": ("Asr", "العصر"),
    "maghrib": ("Maghrib", "المغرب"),
    "isha": ("Isha", "العشاء"),
}
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_HIJRI = ["Mouharram", "Safar", "Rabi al-awal", "Rabi ath-thani", "Joumada al-oula",
              "Joumada ath-thania", "Rajab", "Chaabane", "Ramadan", "Chawwal",
              "Dhou al-qi'da", "Dhou al-hijja"]

# ---------------------------------------------------------------------------
#  Construction des réponses
# ---------------------------------------------------------------------------


def _hijri(d: date) -> dict:
    g = d + timedelta(days=HIJRI_OFFSET)  # décalage ±1 jour selon l'observation locale
    h = Gregorian(g.year, g.month, g.day).to_hijri()
    return {
        "date": f"{h.year:04d}-{h.month:02d}-{h.day:02d}",
        "day": h.day,
        "month": h.month,
        "month_name": MOIS_HIJRI[h.month - 1],
        "year": h.year,
        "text": f"{h.day} {MOIS_HIJRI[h.month - 1]} {h.year}",
    }


def _day_payload(d: date) -> dict:
    times = prayer_times(SETTINGS, d)
    return {
        "date": d.isoformat(),
        "date_text": f"{JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year}",
        "hijri": _hijri(d),
        "timings": {k: v.strftime("%H:%M") for k, v in times.items()},
        "timings_iso": {k: v.isoformat() for k, v in times.items()},
    }


def _next_payload(now: datetime) -> dict:
    name, at = next_prayer(SETTINGS, now)
    minutes = int((at - now).total_seconds() // 60) + 1
    return {
        "name": name,
        "label": LABELS[name][0],
        "label_ar": LABELS[name][1],
        "time": at.strftime("%H:%M"),
        "iso": at.isoformat(),
        "in_minutes": minutes,
        "in_text": f"{minutes // 60} h {minutes % 60:02d}" if minutes >= 60 else f"{minutes} min",
    }


# ---------------------------------------------------------------------------
#  Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="Horaires de prière",
    description="API auto-hébergée des horaires de prière, calculés localement.",
    version="1.0.0",
)

KIOSK_HTML = (Path(__file__).parent / "kiosk.html").read_text(encoding="utf-8")
WIDGET_HTML = (Path(__file__).parent / "widget.html").read_text(encoding="utf-8")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def kiosk() -> str:
    return KIOSK_HTML


@app.get("/widget", response_class=HTMLResponse, include_in_schema=False)
def widget() -> str:
    return WIDGET_HTML


@app.get("/health", include_in_schema=False)
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/config", summary="Réglages utilisés")
def config() -> dict:
    m = SETTINGS.method
    return {
        "city": CITY,
        "latitude": SETTINGS.latitude,
        "longitude": SETTINGS.longitude,
        "timezone": SETTINGS.timezone,
        "method": m.name,
        "fajr_angle": m.fajr_angle,
        "isha_angle": m.isha_angle,
        "isha_minutes": m.isha_minutes,
        "asr": "HANAFI" if SETTINGS.asr_factor == 2 else "STANDARD",
        "high_latitude_rule": SETTINGS.high_lat_rule,
        "tune": SETTINGS.tune,
        "hijri_offset": HIJRI_OFFSET,
    }


@app.get("/api/today", summary="Horaires du jour et prochaine prière")
def today() -> dict:
    now = datetime.now(TZ)
    payload = _day_payload(now.date())
    payload["city"] = CITY
    payload["method"] = SETTINGS.method.name
    payload["now"] = now.isoformat(timespec="seconds")
    payload["next"] = _next_payload(now)
    payload["labels"] = {k: {"fr": v[0], "ar": v[1]} for k, v in LABELS.items()}
    return payload


@app.get("/api/next", summary="Prochaine prière")
def next_() -> dict:
    return _next_payload(datetime.now(TZ))


@app.get("/api/day/{day}", summary="Horaires d'un jour (AAAA-MM-JJ)")
def day(day: date) -> dict:
    try:
        return _day_payload(day)
    except (ValueError, OverflowError) as exc:
        raise HTTPException(400, f"Date hors limites : {exc}") from exc


@app.get("/api/month/{year}/{month}", summary="Horaires d'un mois")
def month(
    year: int = PathParam(..., ge=1925, le=2076),
    month: int = PathParam(..., ge=1, le=12),
) -> dict:
    days = calendar.monthrange(year, month)[1]
    return {
        "year": year,
        "month": month,
        "month_text": f"{MOIS[month - 1]} {year}",
        "city": CITY,
        "method": SETTINGS.method.name,
        "days": [_day_payload(date(year, month, d)) for d in range(1, days + 1)],
    }
