"""
Calcul astronomique des horaires de prière.

Algorithme classique (le même que PrayTimes.org, utilisé par la plupart
des applis) : position du soleil → heure à laquelle il atteint un angle
donné sous l'horizon (Fajr, Isha), se lève/couche, est au zénith (Dhuhr),
ou projette une ombre donnée (Asr).

Tous les calculs se font en UTC, puis chaque horaire est converti dans le
fuseau local avec zoneinfo → les changements d'heure été/hiver sont gérés.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------
#  Méthodes de calcul : angle du soleil sous l'horizon pour Fajr et Isha.
#  isha_minutes : Isha = Maghrib + N minutes (au lieu d'un angle).
#  maghrib_angle : certaines méthodes placent Maghrib après le coucher.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Method:
    name: str
    fajr_angle: float
    isha_angle: float | None = None
    isha_minutes: float | None = None
    maghrib_angle: float | None = None


METHODS: dict[str, Method] = {
    "UOIF": Method("Musulmans de France (UOIF) 12°", 12, 12),
    "MWL": Method("Ligue islamique mondiale", 18, 17),
    "ISNA": Method("Islamic Society of North America", 15, 15),
    "EGYPT": Method("Autorité égyptienne", 19.5, 17.5),
    "MAKKAH": Method("Umm al-Qura, La Mecque", 18.5, isha_minutes=90),
    "KARACHI": Method("Université de Karachi", 18, 18),
    "TURKEY": Method("Diyanet (Turquie)", 18, 17),
    "TEHRAN": Method("Institut de géophysique, Téhéran", 17.7, 14, maghrib_angle=4.5),
}

PRAYERS = ("fajr", "sunrise", "dhuhr", "asr", "maghrib", "isha")

# ---------------------------------------------------------------------------
#  Outils trigonométriques en degrés
# ---------------------------------------------------------------------------


def _dsin(d: float) -> float:
    return math.sin(math.radians(d))


def _dcos(d: float) -> float:
    return math.cos(math.radians(d))


def _dtan(d: float) -> float:
    return math.tan(math.radians(d))


def _darcsin(x: float) -> float:
    return math.degrees(math.asin(x))


def _darccos(x: float) -> float:
    return math.degrees(math.acos(x))


def _darctan2(y: float, x: float) -> float:
    return math.degrees(math.atan2(y, x))


def _darccot(x: float) -> float:
    return math.degrees(math.atan(1 / x))


def _fix(a: float, b: float) -> float:
    a = a - b * math.floor(a / b)
    return a + b if a < 0 else a


def _fixangle(a: float) -> float:
    return _fix(a, 360)


def _fixhour(h: float) -> float:
    return _fix(h, 24)


def _julian(d: date) -> float:
    y, m = d.year, d.month
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d.day + b - 1524.5


# ---------------------------------------------------------------------------
#  Configuration du calcul
# ---------------------------------------------------------------------------


@dataclass
class Settings:
    latitude: float
    longitude: float
    timezone: str = "Europe/Paris"
    elevation: float = 0.0
    method: Method = field(default_factory=lambda: METHODS["UOIF"])
    asr_factor: int = 1  # 1 = standard (Chafiite, Malikite, Hanbalite), 2 = Hanafite
    high_lat_rule: str = "ANGLE_BASED"  # ANGLE_BASED | NIGHT_MIDDLE | ONE_SEVENTH | NONE
    tune: dict[str, float] = field(default_factory=dict)  # minutes ajoutées par prière


# ---------------------------------------------------------------------------
#  Calcul
# ---------------------------------------------------------------------------


class _DayCalc:
    """Calcul pour un jour donné, en heures décimales UTC."""

    def __init__(self, s: Settings, d: date):
        self.s = s
        # Jour julien corrigé de la longitude (comme PrayTimes)
        self.jd = _julian(d) - s.longitude / (15 * 24)

    def _sun(self, jd: float) -> tuple[float, float]:
        """Retourne (déclinaison, équation du temps)."""
        D = jd - 2451545.0
        g = _fixangle(357.529 + 0.98560028 * D)
        q = _fixangle(280.459 + 0.98564736 * D)
        L = _fixangle(q + 1.915 * _dsin(g) + 0.020 * _dsin(2 * g))
        e = 23.439 - 0.00000036 * D
        ra = _darctan2(_dcos(e) * _dsin(L), _dcos(L)) / 15
        eqt = q / 15 - _fixhour(ra)
        decl = _darcsin(_dsin(e) * _dsin(L))
        return decl, eqt

    def _mid_day(self, t: float) -> float:
        _, eqt = self._sun(self.jd + t)
        return _fixhour(12 - eqt)

    def _sun_angle_time(self, angle: float, t: float, ccw: bool = False) -> float:
        """Heure (solaire locale) où le soleil est à `angle`° sous l'horizon."""
        decl, _ = self._sun(self.jd + t)
        noon = self._mid_day(t)
        lat = self.s.latitude
        cos_h = (-_dsin(angle) - _dsin(decl) * _dsin(lat)) / (_dcos(decl) * _dcos(lat))
        if cos_h < -1 or cos_h > 1:
            return math.nan  # le soleil n'atteint jamais cet angle ce jour-là
        h = _darccos(cos_h) / 15
        return noon - h if ccw else noon + h

    def _asr_time(self, factor: int, t: float) -> float:
        decl, _ = self._sun(self.jd + t)
        angle = -_darccot(factor + _dtan(abs(self.s.latitude - decl)))
        return self._sun_angle_time(angle, t)

    def compute(self) -> dict[str, float]:
        s, m = self.s, self.s.method
        rise_set = 0.833 + 0.0347 * math.sqrt(max(s.elevation, 0))

        # Valeurs de départ (heures), converties en fraction de jour
        t = {"fajr": 5, "sunrise": 6, "dhuhr": 12, "asr": 13, "sunset": 18, "maghrib": 18, "isha": 18}
        t = {k: v / 24 for k, v in t.items()}

        r = {
            "fajr": self._sun_angle_time(m.fajr_angle, t["fajr"], ccw=True),
            "sunrise": self._sun_angle_time(rise_set, t["sunrise"], ccw=True),
            "dhuhr": self._mid_day(t["dhuhr"]),
            "asr": self._asr_time(s.asr_factor, t["asr"]),
            "sunset": self._sun_angle_time(rise_set, t["sunset"]),
            "maghrib": self._sun_angle_time(m.maghrib_angle or rise_set, t["maghrib"]),
            "isha": self._sun_angle_time(m.isha_angle, t["isha"]) if m.isha_angle else math.nan,
        }

        # Heure solaire locale → UTC
        for k in r:
            r[k] -= s.longitude / 15

        if s.high_lat_rule != "NONE":
            self._adjust_high_lats(r)

        if m.isha_minutes is not None:
            r["isha"] = r["maghrib"] + m.isha_minutes / 60

        return r

    def _night_portion(self, angle: float, night: float) -> float:
        rule = self.s.high_lat_rule
        if rule == "NIGHT_MIDDLE":
            portion = 1 / 2
        elif rule == "ONE_SEVENTH":
            portion = 1 / 7
        else:  # ANGLE_BASED
            portion = angle / 60
        return portion * night

    def _bound(self, r: dict[str, float], name: str, base: str, angle: float, night: float, before: bool) -> None:
        """Si l'horaire n'existe pas ou est trop loin de `base`, le borne
        à une fraction de la nuit (règle des hautes latitudes)."""
        portion = self._night_portion(angle, night)
        value = r[name]
        if math.isnan(value):
            gap = math.inf
        else:
            gap = _fixhour(r[base] - value) if before else _fixhour(value - r[base])
        if gap > portion:
            r[name] = r[base] - portion if before else r[base] + portion

    def _adjust_high_lats(self, r: dict[str, float]) -> None:
        m = self.s.method
        night = _fixhour(r["sunrise"] - r["sunset"])
        self._bound(r, "fajr", "sunrise", m.fajr_angle, night, before=True)
        if m.isha_angle is not None:
            self._bound(r, "isha", "sunset", m.isha_angle, night, before=False)
        if m.maghrib_angle is not None:
            self._bound(r, "maghrib", "sunset", m.maghrib_angle, night, before=False)


def prayer_times(s: Settings, d: date) -> dict[str, datetime]:
    """Horaires du jour `d`, en datetime avec fuseau local, arrondis à la minute."""
    hours = _DayCalc(s, d).compute()
    tz = ZoneInfo(s.timezone)
    midnight_utc = datetime(d.year, d.month, d.day, tzinfo=timezone.utc)

    out: dict[str, datetime] = {}
    for name in PRAYERS:
        h = hours[name] + s.tune.get(name, 0) / 60
        utc = midnight_utc + timedelta(hours=h)
        utc = (utc + timedelta(seconds=30)).replace(second=0, microsecond=0)  # minute la plus proche
        out[name] = utc.astimezone(tz)
    return out


def next_prayer(s: Settings, now: datetime) -> tuple[str, datetime]:
    """Prochaine prière (hors lever du soleil) après `now`."""
    now = now.astimezone(ZoneInfo(s.timezone))
    for offset in (0, 1):
        times = prayer_times(s, now.date() + timedelta(days=offset))
        for name in ("fajr", "dhuhr", "asr", "maghrib", "isha"):
            if times[name] > now:
                return name, times[name]
    raise RuntimeError("Aucune prière trouvée")  # impossible en pratique
