"""Vérifications de l'affichage terminal : python3 test_terminal.py (ou pytest)."""

from datetime import datetime, timedelta, timezone

from rich.console import Console

import terminal

TZ = timezone(timedelta(hours=1))
NOW = datetime(2026, 12, 1, 15, 44, 25, tzinfo=TZ)
TIMINGS = {"fajr": "06:44", "sunrise": "08:23", "dhuhr": "12:47", "asr": "14:39", "maghrib": "17:02", "isha": "18:32"}
DAYS = [f"2026-12-0{i}" for i in range(1, 8)]          # mardi → lundi
DATA = {
    "meta": {"hostname": "raspberrypi", "city": "Paris"},
    "prayers": {"date_text": "mardi 1 décembre 2026", "hijri": {"text": "21 Joumada ath-thania 1448"},
                "timings": TIMINGS,
                "timings_iso": {k: f"2026-12-01T{v}:00+01:00" for k, v in TIMINGS.items()},
                "next": {"name": "maghrib", "label": "Maghrib", "time": "17:02", "iso": "2026-12-01T17:02:00+01:00"}},
    "weather": {"current": {"temperature_2m": 6.7, "apparent_temperature": 4.1, "weather_code": 51,
                            "wind_speed_10m": 9.5, "relative_humidity_2m": 89},
                "daily": {"time": DAYS, "weather_code": [61, 0, 3, 3, 71, 95, 2],
                          "temperature_2m_max": [7.0] * 7, "temperature_2m_min": [3.5] * 7,
                          "precipitation_probability_max": [38, 33, 0, 0, 80, 90, 5]}},
    "system": {"cpu": 34.2, "cores": 4, "load": [1.5, 1.2, 1.0], "freq_ghz": 1.8, "temp": 59.9,
               "mem_total": 8 << 30, "mem_used": 2 << 30, "uptime": 105264,
               "disks": [{"label": "Médias", "total": 1000, "used": 900}], "net": {"rx": 264.0, "tx": 1229.0}},
    "containers": {"items": [
        {"name": "jellyfin", "state": "running", "health": "healthy", "since": "29 h", "cpu": 0.0, "mem": 604 << 20},
        {"name": "tableau", "state": "running", "health": "healthy", "since": "29 h", "cpu": 5.8, "mem": 70 << 20},
        {"name": "prieres", "state": "exited", "health": None, "since": None, "cpu": None, "mem": None},
        *({"name": f"c{i}", "state": "running", "health": None, "since": "2 j", "cpu": 0.1, "mem": i << 20}
          for i in range(4)),
    ]},
    "jellyfin": {"playing": [{"user": "yahia", "title": "Série · Épisode 3", "device": "TV", "progress": 40,
                              "paused": False, "transcoding": True}],
                 "movies": 13, "series": 7, "episodes": 1947, "songs": 67},
    "vpn": {"online": 1, "clients": [
        {"name": "iphone", "enabled": True, "online": True, "seen_ago": 30, "tx": 5 << 20},
        {"name": "yahia", "enabled": True, "online": False, "seen_ago": 7200, "tx": 0},
        {"name": "vieux", "enabled": False, "online": False, "seen_ago": None, "tx": 0}]},
    "adguard": {"queries": 12345, "blocked": 1234, "avg_ms": 3.2, "hourly": list(range(24)),
                "hourly_blocked": [2] * 24, "top_blocked": [["pub.example", 120], ["track.example", 80]]},
    "calendar": {"title": "décembre 2026", "hijri_title": "Joumada ath-thania – Rajab 1448",
                 "weeks": [[{"date": f"2026-12-{d:02d}", "day": d, "in_month": True, "today": d == 1,
                             "weekend": (d + 1) % 7 in (0, 6),
                             "events": [{"name": "Noël", "kind": "ferie"}] if d == 25 else []}
                            for d in range(w * 7 - 6, w * 7 + 1) if d <= 31] for w in range(1, 6)],
                 "upcoming": [{"date": "2026-12-25", "in_days": 24, "name": "Noël", "kind": "ferie"},
                              {"date": "2027-02-08", "in_days": 69, "name": "Début du Ramadan", "kind": "islam"}]},
    "etat": {"etat": "warn", "raisons": ["en panne : prieres"],
             "m": {"up": 6, "total": 7, "cpu": 34, "temp": 59.9}},
}


def screen(data: dict, width: int = 133, height: int = 38) -> str:
    console = Console(width=width, height=height, record=True, file=open("/dev/null", "w"))
    console.print(terminal.render(data, NOW, width, height))
    return console.export_text()


def test_render():
    for v in range(30):
        terminal.record(dict(DATA["system"], cpu=v * 3))
    out = screen(DATA)
    for expected in ("raspberrypi", "Mardi 1 décembre 2026", "Bruine · ressenti 4°", "vent 10 km/h · humidité 89 %",
                     "▶ Maghrib", "à 17:02", "Chourouq 08:23",
                     "CPU 34 %", "60 °C · 1,8 GHz", "↓ 264 o/s", "↑ 1,2 Ko/s", "2,0 / 8,0 Go", "90 % ▲",
                     "1 j 5 h", "4 cœurs",
                     "Conteneurs 6/7", "exited", "5,8 %", "604 Mo",
                     "Jellyfin · 1 en lecture", "yahia", "transcodage", "40 %", "1 947 ép.",
                     "VPN · 1/3 connectés", "en ligne", "il y a 2 h", "désactivé",
                     "12 345", "1 234 · 10 %", "pub.example",
                     "Décembre 2026", "Rajab 1448", "lu ma me je ve sa di", "Noël  25 déc.", "J-24",
                     "Début du Ramadan", "Homelab", "Attention", "6/7 services", "CPU 34 % · 60 °C",
                     "en panne : prieres"):
        assert expected in out, expected
    assert "autre" not in out                                   # assez de place : tous les conteneurs
    for i in range(4):
        assert f"c{i}" in out
    for day in ("auj.", "mer.", "jeu.", "ven.", "sam.", "dim.", "lun."):   # et toute la semaine
        assert day in out, day
    assert any(0x2800 < ord(ch) <= 0x28FF for ch in out)       # courbes et anneau en braille
    assert "█" in out                                           # grands chiffres


def test_ecran_plus_petit_on_resserre():
    out = screen(DATA, width=110, height=30)
    assert "prieres" in out and "c3" in out                     # les conteneurs passent avant AdGuard
    assert "lun." not in out                                    # moins de jours de météo
    out = screen(DATA, width=110, height=26)
    assert "prieres" in out                                     # une panne reste toujours visible
    assert "autres" in out                                      # le reste des conteneurs est résumé


def test_sources_en_panne():
    broken = {k: {"error": "URLError: refused"} for k in DATA if k != "etat"}
    broken["etat"] = terminal.homelab_state(broken)           # calculé comme dans collect()
    assert broken["etat"]["etat"] == "dead"
    out = screen(broken)
    assert out.count("indisponible") >= 6
    assert "Services morts" in out


def test_sprites_dans_les_zones_reservees():
    """La mascotte et le personnage se posent dans des zones laissées vides par rich."""
    sp = terminal.Sprites((12, 24))
    width, height = 133, 38
    console = Console(width=width, height=height, record=True, file=open("/dev/null", "w"))
    root = terminal.render(DATA, NOW, width, height, sp.art, sp.logo_cols)
    console.print(root)
    screen = console.export_text().splitlines()
    sp.locate(root)
    assert sp.mascot and sp.lane
    row, col = sp.mascot
    for r in range(row - 1, row - 1 + sp.art[1]):                  # zone de la mascotte : vide
        assert screen[r][col - 1:col - 1 + sp.art[0]].strip() == "", screen[r]
    lrow, lcol, lane = sp.lane
    for r in range(lrow - 1, lrow + 2):                              # scène de l'en-tête : vide
        assert screen[r][lcol - 1:lcol - 1 + lane + sp.h_cols].strip() == "", screen[r]

    lrow, lcol = sp.logo_at                                          # logo : coin haut gauche, zone vide
    for r in range(lrow - 1, lrow + 2):
        assert screen[r][lcol - 1:lcol - 1 + sp.logo_cols].strip() == "", screen[r]

    out = sp.draw(0.0, "ok", force=True)
    assert out.count("\x1bP") == 3                                   # logo, mascotte et personnage en Sixel
    x0 = sp.x
    for k in range(1, 40):                                           # le personnage marche…
        sp.draw(k / 9, "ok")
    assert sp.x != x0 and 0 <= sp.x <= lane                         # …sans sortir de la scène
    sp.draw(40 / 9, "ok")
    assert sp.draw(40 / 9, "ok") == ""                               # rien à redessiner sans changement
    sp.draw(10.0, "dead")
    sp.draw(50.0, "dead")
    fallen = sp.shown["h"]
    sp.draw(99.0, "dead")
    assert sp.shown["h"] == fallen and fallen[1] == 2                # il tombe une fois et reste au sol (die_2)


def test_etat_depuis_l_api():
    st = terminal.homelab_state(DATA)
    assert st["etat"] == "warn" and "prieres" in st["raisons"][0]
    ok = dict(DATA, containers={"items": [dict(i, state="running", health=None)
                                          for i in DATA["containers"]["items"]]})
    assert terminal.homelab_state(ok)["etat"] in ("ok", "sleep", "load", "update")


def test_sans_prieres():
    data = dict(DATA, prayers={"disabled": True}, calendar=dict(DATA["calendar"], hijri_title=None))
    out = screen(data)
    assert "Prières" not in out and "Joumada" not in out and "Chourouq" not in out
    assert "Mar. 1 déc. 2026" in out and "Bruine" in out        # date sans l'app prières, météo à gauche


def test_plusieurs_machines():
    items = DATA["containers"]["items"][:2] + [
        {"name": "jellyfin", "host": "serveur", "state": "running", "health": None, "since": "2 j", "cpu": 30.0, "mem": 900 << 20},
        {"name": "pi-reseau", "host": "pi-reseau", "state": "injoignable", "health": None, "since": None, "cpu": None, "mem": None}]
    data = dict(DATA, containers={"items": items}, machines={"items": [
        {"name": "serveur", "cpu": 42.0, "mem_used": 6 << 30, "mem_total": 32 << 30, "temp": 51.0},
        {"name": "pi-reseau", "error": "URLError"}]})
    out = screen(data, 170, 50)
    assert "jellyfin serveur" in out and "injoignable" in out        # conteneur distant, machine éteinte
    assert "42 % · 6,0/32,0 Go · 51 °C" in out


def test_big():
    assert terminal.big("1") == ["▀█ ", " █ ", "▀▀▀"]
    assert len(terminal.big("15:44")[0]) == 4 * 3 + 1 + 4      # 4 chiffres, 1 deux-points, 4 espaces


def test_countdown_et_resample():
    assert terminal.countdown(4655) == "1:17:35"
    assert terminal.countdown(95) == "1:35"
    assert terminal.countdown(-3) == "0:00"
    assert terminal.resample([], 3, span=6) == [None, None, None]
    assert terminal.resample([1, 3, 5, 7], 3, span=6) == [None, 2, 6]   # le plus récent à droite


def test_size():
    assert terminal.size(None) == "—"
    assert terminal.size(512) == "512 o"
    assert terminal.size(1536, "/s") == "1,5 Ko/s"


if __name__ == "__main__":
    test_render()
    test_ecran_plus_petit_on_resserre()
    test_sources_en_panne()
    test_sprites_dans_les_zones_reservees()
    test_etat_depuis_l_api()
    test_sans_prieres()
    test_plusieurs_machines()
    test_big()
    test_countdown_et_resample()
    test_size()
    print("OK")
