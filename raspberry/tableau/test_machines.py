"""Plusieurs machines : python3 test_machines.py (ou pytest). Le réseau est simulé."""

import os
import sys
from pathlib import Path

os.environ["MACHINES"] = "serveur=http://192.168.1.30:3003, pi-eteint=http://192.168.1.99:3001"
sys.path.insert(0, str(Path(__file__).parent / "app"))
import main  # noqa: E402

LOCAL = {"items": [{"name": "tableau", "state": "running", "health": None, "since": "1 h", "cpu": 1.0, "mem": 1}]}


def fake_get_json(url, headers=None, timeout=4):
    if "192.168.1.99" in url:
        raise OSError("hors ligne")
    if url.endswith("/api/containers?local=1"):
        return {"items": [{"name": "jellyfin", "state": "running", "health": None, "since": "2 j", "cpu": 30.0, "mem": 2}]}
    if url.endswith("/api/system"):
        return {"cpu": 42.0, "mem_used": 1, "mem_total": 2, "temp": None}
    raise AssertionError(url)


main.get_json = fake_get_json
main.local_containers = lambda: LOCAL


def test_conteneurs_de_toutes_les_machines():
    items = main.containers()["items"]
    assert [(c["name"], c.get("host"), c["state"]) for c in items] == [
        ("tableau", None, "running"), ("jellyfin", "serveur", "running"), ("pi-eteint", "pi-eteint", "injoignable")]
    assert items[1]["host_ip"] == "192.168.1.30"
    assert main.containers(local=True) == LOCAL                # ce qu'une autre machine lit : rien de plus


def test_systeme_des_autres_machines():
    m = main.machines()["items"]
    assert m[0] == {"name": "serveur", "cpu": 42.0, "mem_used": 1, "mem_total": 2, "temp": None}
    assert m[1]["name"] == "pi-eteint" and "error" in m[1]


if __name__ == "__main__":
    test_conteneurs_de_toutes_les_machines()
    test_systeme_des_autres_machines()
    print("OK")
