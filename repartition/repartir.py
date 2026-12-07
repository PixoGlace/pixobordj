#!/usr/bin/env python3
"""Répartit les services de PixoBordj sur plusieurs machines, selon ce que chaque service demande.

    python3 repartir.py machines.ini [--prieres]

machines.ini décrit chaque machine (voir machines.example.ini). Le script dit, pour chacune,
quels services y lancer et quoi mettre dans son .env, puis les réglages communs (DNS des appareils,
redirection de la box). Il ne touche à rien : il calcule et affiche.

Les règles, service par service (le premier de la liste est placé en premier) :
  jellyfin     décode et convertit la vidéo → décodage matériel, puis le plus de cœurs et de RAM ;
               il lit le disque des médias, donc seulement là où il est branché
  filebrowser  écrit sur le disque des médias → à côté de lui, avec Jellyfin si possible
  tableau      s'affiche sur l'écran HDMI → la machine qui a l'écran (sinon la moins chargée)
  adguard      chaque requête DNS de la maison l'attend → machine légère, loin des gros calculs ;
               deux machines si possible (DNS principal + secondaire : la maison résiste à une panne)
  vpn          fait passer le trafic du téléphone → machine légère, de préférence celle du DNS principal
  prieres      (option) très léger → avec le tableau
Chaque machine fait aussi tourner un petit tableau (profil « tableau ») que celui de l'écran interroge.
"""

from __future__ import annotations

import configparser
import sys
from pathlib import Path

# Poids de chaque service : ce qu'il ajoute à la charge de sa machine (Jellyfin pèse le plus)
POIDS = {"jellyfin": 10, "filebrowser": 1, "tableau": 2, "adguard": 1, "vpn": 1, "prieres": 1}
PORT_TABLEAU = {"pi": 3001, "pc": 3001, "proxmox": 3003}      # Proxmox : Homepage occupe déjà 3001


def charger(path: str | Path) -> dict[str, dict]:
    ini = configparser.ConfigParser(inline_comment_prefixes=("#",))
    ini.BOOLEAN_STATES = {**ini.BOOLEAN_STATES, "oui": True, "non": False}
    if not ini.read(path, encoding="utf-8"):
        raise SystemExit(f"{path} introuvable")
    machines = {}
    for nom in ini.sections():
        s = ini[nom]
        if "ip" not in s:
            raise SystemExit(f"{nom} : il manque ip")
        m = {k: s[k] for k in s}
        m["type"] = s.get("type", "pi")
        if m["type"] not in PORT_TABLEAU:
            raise SystemExit(f"{nom} : type « {m['type']} » inconnu (pi, pc ou proxmox)")
        try:
            m["coeurs"], m["ram_go"] = s.getint("coeurs", 4), s.getint("ram_go", 4)
            for k in ("video", "medias", "ecran"):
                m[k] = s.getboolean(k, False)
        except ValueError as exc:
            raise SystemExit(f"{nom} : {exc} (nombres entiers ; oui ou non)") from None
        machines[nom] = m
    return machines


def repartir(machines: dict[str, dict], prieres: bool = False) -> dict:
    """Renvoie {"place": {service: [machines]}, "pourquoi": {service: texte}}."""
    charge = {n: 0 for n in machines}
    place: dict[str, list[str]] = {}
    pourquoi: dict[str, str] = {}

    def poser(service, nom, raison):
        place.setdefault(service, []).append(nom)
        charge[nom] += POIDS[service]
        pourquoi[service] = raison

    def leger(n):                    # la moins chargée, puis la plus petite (on garde les grosses pour les gros services)
        return -charge[n] * 10 - machines[n]["ram_go"] / 8

    noms = list(machines)
    medias = [n for n in noms if machines[n]["medias"]]
    if not medias:
        raise SystemExit("aucune machine n'a le disque des médias (medias = true)")

    best = max(medias, key=lambda n: (machines[n]["video"], machines[n]["coeurs"] * 2 + machines[n]["ram_go"]))
    poser("jellyfin", best, "décodage vidéo matériel" if machines[best]["video"] else "le plus de cœurs et de RAM près des médias")

    best = max(medias, key=lambda n: (n in place["jellyfin"], leger(n)))
    poser("filebrowser", best, "à côté du disque des médias")

    ecrans = [n for n in noms if machines[n]["ecran"]]
    best = max(ecrans or noms, key=leger)
    poser("tableau", best, "l'écran HDMI y est branché" if ecrans else "aucun écran : la machine la moins chargée")

    for _ in range(min(2, len(noms))):
        libres = [n for n in noms if n not in place.get("adguard", [])]
        poser("adguard", max(libres, key=leger), "léger et toujours prêt, loin des gros calculs")

    best = max(noms, key=lambda n: leger(n) + (5 if n == place["adguard"][0] else 0))
    poser("vpn", best, "léger ; avec le DNS principal, que le VPN donne aux téléphones")

    if prieres:
        poser("prieres", place["tableau"][0], "très léger, à côté du tableau")
    return {"place": place, "pourquoi": pourquoi}


def url(machines, place, service, port):
    """Adresse d'un service vu depuis une autre machine (Proxmox : chaque service a sa VM ou son LXC)."""
    nom = place[service][0]
    m = machines[nom]
    ip = {"jellyfin": m.get("ip_jellyfin"), "vpn": m.get("ip_vpn")}.get(service) or m["ip"]
    return f"http://{ip}:{port}"


def plan(machines: dict[str, dict], prieres: bool = False) -> str:
    r = repartir(machines, prieres)
    place, pourquoi = r["place"], r["pourquoi"]
    ecran = place["tableau"][0]
    dns1, dns2 = (place["adguard"] + place["adguard"])[:2]
    out = ["# Répartition", ""]
    for service, noms in place.items():
        out.append(f"  {service:<12} → {', '.join(noms):<24} {pourquoi[service]}")

    for nom, m in machines.items():
        ici = [s for s, ns in place.items() if nom in ns and s != "tableau"]
        out += ["", f"# {nom} ({m['type']}, {m['ip']})", ""]
        profils = ["tableau"] + ici                               # chaque machine a son petit tableau
        if "adguard" in ici and nom == dns2 and dns2 != dns1:
            profils.append("adguard-sync")
        env = {}
        if m["type"] == "proxmox":
            ailleurs = {"jellyfin": "LXC Jellyfin (Quick Sync)", "vpn": "wg-easy de la passerelle",
                        "adguard": "AdGuard de stacks/infra", "filebrowser": "stacks/filebrowser",
                        "prieres": "stacks/prieres"}
            for s in ici:
                out.append(f"  {s} : {ailleurs[s]}, comme dans le guide Proxmox")
            arreter = {"adguard": "retire le service adguardhome de stacks/infra/compose.yaml (Homepage reste)",
                       "vpn": "retire wg-easy du compose de /opt/gateway sur la passerelle (ddns reste)",
                       "filebrowser": "ne lance pas stacks/filebrowser",
                       "jellyfin": "pas besoin du LXC Jellyfin"}
            for s in sorted(set(arreter) - set(ici)):
                out.append(f"  {s} tourne sur {place[s][0]} : {arreter[s]}")
            if "adguard" not in ici and "jellyfin" in ici:      # le pare-feu du LXC n'autorise le DNS que vers la VM docker
                ips = " et ".join(machines[n]["ip"] for n in place["adguard"])
                out.append(f"  proxmox/firewall/101.fw : remplace 192.168.1.30 par {ips} dans les règles DNS (port 53)")
            profils = [p for p in profils if p in ("tableau", "adguard-sync")]
            out.append("  Sur la VM docker, dans raspberry/ (compose du Pi) :")
        env["COMPOSE_PROFILES"] = ",".join(profils)
        env["PI_HOST"] = m["ip"]
        if PORT_TABLEAU[m["type"]] != 3001:
            env["TABLEAU_PORT"] = PORT_TABLEAU[m["type"]]
        if "adguard-sync" in profils:
            env["ADGUARD_ORIGIN_URL"] = f"http://{machines[dns1]['ip']}:8082"
        if nom == ecran:
            autres = [n for n in machines if n != nom]
            if autres:
                env["MACHINES"] = ",".join(f"{n}=http://{machines[n]['ip']}:{PORT_TABLEAU[machines[n]['type']]}" for n in autres)
            for service, var, port in (("adguard", "ADGUARD_URL", 8082), ("jellyfin", "JELLYFIN_URL", 8096),
                                       ("vpn", "WG_URL", 51821), ("prieres", "PRIERES_URL", 8090)):
                if service in place and nom not in place[service][:1]:
                    env[var] = url(machines, place, service, port)
        out += [f"  {k}={v}" for k, v in env.items()]
        if nom == ecran:
            out.append("  + l'écran : install-kiosk.sh (étape Écran du guide)")

    out += ["", "# Réglages communs", "",
            f"  DNS des appareils : {machines[dns1]['ip']}" + (f" puis {machines[dns2]['ip']} (secondaire)" if dns2 != dns1 else ""),
            f"  Box : UDP 51820 → {url(machines, place, 'vpn', 51820).split('//')[1].split(':')[0]} (rien d'autre)",
            f"  wg-easy : DNS {machines[dns1]['ip']}",
            f"  Tableau : http://{machines[ecran]['ip']}:{PORT_TABLEAU[machines[ecran]['type']]}"]
    return "\n".join(out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__.split("\n\n")[1])
    print(plan(charger(args[0]), prieres="--prieres" in sys.argv))
