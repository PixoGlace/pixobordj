"""
Calendrier du tableau de bord : jours fériés français (+ fêtes islamiques et hégirien, en option).
Tout est calculé localement (aucun service extérieur).
"""

from __future__ import annotations

from datetime import date, timedelta

from hijridate import Gregorian, Hijri

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]
MOIS_HIJRI = ["Mouharram", "Safar", "Rabi al-awwal", "Rabi ath-thani", "Joumada al-oula",
              "Joumada ath-thania", "Rajab", "Chaabane", "Ramadan", "Chawwal",
              "Dhou al-qi'da", "Dhou al-hijja"]

# (mois hégirien, jour, nom)
FETES_ISLAMIQUES = [
    (1, 1, "Nouvel an hégirien"),
    (1, 10, "Achoura"),
    (3, 12, "Mawlid"),
    (9, 1, "Début du Ramadan"),
    (9, 27, "Laylat al-Qadr"),
    (10, 1, "Aïd al-Fitr"),
    (12, 9, "Jour d'Arafat"),
    (12, 10, "Aïd al-Adha"),
]


def paques(annee: int) -> date:
    """Dimanche de Pâques (algorithme de Meeus / Jones / Butcher, calendrier grégorien)."""
    a, b, c = annee % 19, annee // 100, annee % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mois = (h + l - 7 * m + 114) // 31
    jour = (h + l - 7 * m + 114) % 31 + 1
    return date(annee, mois, jour)


def jours_feries(annee: int) -> dict[date, str]:
    # shortcut: métropole seulement ; Alsace-Moselle ajouterait Vendredi saint et 26 décembre
    p = paques(annee)
    return {
        date(annee, 1, 1): "Jour de l'An",
        p + timedelta(days=1): "Lundi de Pâques",
        date(annee, 5, 1): "Fête du Travail",
        date(annee, 5, 8): "Victoire 1945",
        p + timedelta(days=39): "Ascension",
        p + timedelta(days=50): "Lundi de Pentecôte",
        date(annee, 7, 14): "Fête nationale",
        date(annee, 8, 15): "Assomption",
        date(annee, 11, 1): "Toussaint",
        date(annee, 11, 11): "Armistice 1918",
        date(annee, 12, 25): "Noël",
    }


def hijri(d: date, decalage: int = 0) -> Hijri:
    g = d + timedelta(days=decalage)
    return Gregorian(g.year, g.month, g.day).to_hijri()


def fetes_islamiques(annee: int, decalage: int = 0) -> dict[date, str]:
    """Dates grégoriennes des fêtes islamiques de l'année (calendrier Umm al-Qura ± décalage)."""
    out: dict[date, str] = {}
    debut, fin = hijri(date(annee, 1, 1), decalage).year, hijri(date(annee, 12, 31), decalage).year
    for hy in range(debut, fin + 1):
        for hm, hd, nom in FETES_ISLAMIQUES:
            g = Hijri(hy, hm, hd).to_gregorian()
            d = date(g.year, g.month, g.day) - timedelta(days=decalage)
            if d.year == annee:
                out[d] = nom
    return out


def evenements(annee: int, decalage: int = 0, islam: bool = True) -> dict[date, list[dict]]:
    ev: dict[date, list[dict]] = {}
    for d, nom in jours_feries(annee).items():
        ev.setdefault(d, []).append({"name": nom, "kind": "ferie"})
    for d, nom in (fetes_islamiques(annee, decalage) if islam else {}).items():
        ev.setdefault(d, []).append({"name": nom, "kind": "islam"})
    return ev


def mois(annee: int, num: int, aujourdhui: date, decalage: int = 0, islam: bool = True) -> dict:
    """Grille du mois (semaines du lundi au dimanche) + événements à venir.
    islam=False : ni fêtes islamiques ni date hégirienne (hijri_day et hijri_title à None)."""
    ev = {a: e for y in (annee - 1, annee, annee + 1) for a, e in evenements(y, decalage, islam).items()}
    premier = date(annee, num, 1)
    debut = premier - timedelta(days=premier.weekday())
    semaines = []
    d = debut
    while d.month == num or d < premier or d.weekday() != 0:
        if d.weekday() == 0:
            semaines.append([])
        semaines[-1].append({
            "date": d.isoformat(),
            "day": d.day,
            "in_month": d.month == num,
            "today": d == aujourdhui,
            "weekend": d.weekday() >= 5,
            "hijri_day": hijri(d, decalage).day if islam else None,
            "events": ev.get(d, []),
        })
        d += timedelta(days=1)

    hijri_titre = None
    if islam:
        h1, h2 = hijri(premier, decalage), hijri(d - timedelta(days=1), decalage)
        hijri_titre = (f"{MOIS_HIJRI[h1.month - 1]} {h1.year}" if h1.month == h2.month
                       else f"{MOIS_HIJRI[h1.month - 1]} – {MOIS_HIJRI[h2.month - 1]} {h2.year}")

    a_venir = sorted((j, e) for j, es in ev.items() for e in es if j >= aujourdhui)[:8]
    return {
        "year": annee,
        "month": num,
        "title": f"{MOIS[num - 1]} {annee}",
        "hijri_title": hijri_titre,
        "weeks": semaines,
        "upcoming": [{"date": j.isoformat(), "in_days": (j - aujourdhui).days, **e} for j, e in a_venir],
    }
