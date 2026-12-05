"""Vérifications du calendrier : python3 test_calendrier.py (ou pytest)."""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "app"))
from calendrier import fetes_islamiques, jours_feries, mois, paques  # noqa: E402


def test_paques():
    assert paques(2024) == date(2024, 3, 31)
    assert paques(2025) == date(2025, 4, 20)
    assert paques(2026) == date(2026, 4, 5)
    assert paques(2038) == date(2038, 4, 25)   # date la plus tardive possible


def test_feries_2026():
    f = jours_feries(2026)
    assert len(f) == 11
    assert f[date(2026, 4, 6)] == "Lundi de Pâques"
    assert f[date(2026, 5, 14)] == "Ascension"
    assert f[date(2026, 5, 25)] == "Lundi de Pentecôte"


def test_fetes_islamiques_2026():
    f = fetes_islamiques(2026)
    # Umm al-Qura : 1er Ramadan 1447 = 18 février 2026, Aïd al-Adha 1447 = 27 mai 2026
    assert f[date(2026, 2, 18)] == "Début du Ramadan"
    assert f[date(2026, 5, 27)] == "Aïd al-Adha"
    assert fetes_islamiques(2026, decalage=1)[date(2026, 2, 17)] == "Début du Ramadan"


def test_grille_mois():
    m = mois(2026, 11, date(2026, 11, 19))
    jours = [j for s in m["weeks"] for j in s]
    assert all(len(s) == 7 for s in m["weeks"])
    assert jours[0]["date"] == "2026-10-26"          # lundi avant le 1er novembre (dimanche)
    assert sum(j["in_month"] for j in jours) == 30
    assert [j["day"] for j in jours if j["today"]] == [19]
    assert (m["upcoming"][0]["name"], m["upcoming"][0]["in_days"]) == ("Noël", 36)


def test_sans_islam():
    m = mois(2026, 5, date(2026, 5, 1), islam=False)
    jours = [j for s in m["weeks"] for j in s]
    assert m["hijri_title"] is None and all(j["hijri_day"] is None for j in jours)
    assert {e["kind"] for j in jours for e in j["events"]} == {"ferie"}       # pas d'Aïd al-Adha le 27
    assert all(u["kind"] == "ferie" for u in m["upcoming"])


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
