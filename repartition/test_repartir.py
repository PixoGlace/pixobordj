"""Vérifications de la répartition : python3 test_repartir.py (ou pytest)."""

from pathlib import Path

from repartir import charger, plan, repartir

ICI = Path(__file__).parent


def m(ip, type="pi", coeurs=4, ram_go=4, video=False, medias=False, ecran=False, **extra):
    return dict(ip=ip, type=type, coeurs=coeurs, ram_go=ram_go, video=video, medias=medias, ecran=ecran, **extra)


def test_exemple_deux_pi_et_proxmox():
    p = repartir(charger(ICI / "machines.example.ini"))["place"]
    assert p["jellyfin"] == p["filebrowser"] == ["serveur"]           # vidéo matérielle + disque
    assert p["tableau"] == ["pi-salon"]                                # l'écran
    assert p["adguard"] == ["pi-reseau", "pi-salon"]                   # DNS principal et secondaire, sur les Pi
    assert p["vpn"] == ["pi-reseau"]                                   # avec le DNS principal
    texte = plan(charger(ICI / "machines.example.ini"))
    assert "JELLYFIN_URL=http://192.168.1.21:8096" in texte            # le LXC Jellyfin, pas la VM docker
    assert "ADGUARD_ORIGIN_URL=http://192.168.1.87:8082" in texte      # le secondaire recopie le principal
    assert "Box : UDP 51820 → 192.168.1.87" in texte


def test_une_seule_machine_garde_tout():
    p = repartir({"pi": m("192.168.1.87", medias=True)}, prieres=True)["place"]
    assert all(v == ["pi"] for v in p.values()) and len(p) == 6
    assert "COMPOSE_PROFILES=tableau,jellyfin,filebrowser,adguard,vpn,prieres" in plan({"pi": m("192.168.1.87", medias=True)}, True)


def test_sans_ecran_ni_video():
    p = repartir({"pc": m("10.0.0.2", "pc", 8, 16, medias=True), "pi": m("10.0.0.3")})["place"]
    assert p["jellyfin"] == ["pc"]                                     # le plus de cœurs et de RAM, près des médias
    assert p["tableau"] == ["pi"] and p["adguard"][0] == "pi"          # le léger sur le Pi


def test_erreurs_claires():
    for machines in ({"pi": m("10.0.0.3")},):
        try:
            repartir(machines)
        except SystemExit as e:
            assert "médias" in str(e)
        else:
            raise AssertionError("pas de disque des médias : doit refuser")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
