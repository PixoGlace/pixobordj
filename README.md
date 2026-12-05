<img src="docs/static/assets/pixobordj.svg" alt="Logo PixoBordj : le bordj en pixel art, avec ses arches de couleur" width="320">

# PixoBordj — le home lab auto-hébergé

Films et séries pour toute la maison, pubs bloquées, horaires de prière (en option), tableau de bord sur un écran
et accès depuis l'extérieur par VPN. Tout tourne **chez toi**, sans abonnement.

PixoBordj existe en deux versions. Choisis selon ta machine :

| | **Raspberry Pi 4** | **PC avec Proxmox** |
|---|---|---|
| Tutoriel | [raspberry/README.md](raspberry/README.md) | [proxmox/README.md](proxmox/README.md) |
| Version illustrée | [docs/raspberry.html](docs/raspberry.html) | [docs/proxmox.html](docs/proxmox.html) |
| Machine | Raspberry Pi 4 (8 Go) + disque USB | PC de bureau (ex. i5-7500, 16 Go, 2 disques) |
| Organisation | une stack Docker | Proxmox : passerelle (VM), Jellyfin (LXC isolé), Docker (VM) |
| Jellyfin | lecture directe (pas de transcodage matériel) | transcodage Intel Quick Sync |
| Accès extérieur | VPN WireGuard seul, **aucun service extérieur** | VPN + Jellyfin public en HTTPS pour la famille (domaine + DuckDNS) |
| Ports ouverts sur la box | 51820/UDP | 80, 443/TCP et 51820/UDP |
| Services | Jellyfin, AdGuard, Prières (option), FileBrowser, tableau de bord, VPN | les mêmes + Vaultwarden, AFFiNE, Invidious, AirPlay, Kopia, Dockge |
| Sauvegardes | archive du dossier du projet | Proxmox (VM entières) + Kopia (chiffrées) |
| Durée d'installation | une après-midi | un week-end |

**Pour débuter**, commence par le Raspberry Pi : moins cher, silencieux, et tout ce qu'on y apprend
(Docker, AdGuard, Jellyfin, WireGuard) sert ensuite sur Proxmox.

## Contenu du projet

```
pixobordj/
├── raspberry/          version Raspberry Pi : compose.yaml, .env.example, tableau de bord (page web + mode terminal)
├── animation/          mascotte et personnage animés de l'écran du Pi en mode terminal
├── proxmox/
│   ├── README.md       tutoriel Proxmox
│   ├── firewall/       règles de pare-feu des VM / LXC
│   └── hote/           écran du serveur (kiosque, Glances) — aussi utilisé par le Pi
├── gateway/            VM 100 : Caddy, CrowdSec, wg-easy, DDNS
├── jellyfin-lxc/       installation de Jellyfin dans le LXC 101
├── stacks/             VM 102 : toutes les stacks Docker (+ prieres, partagée avec le Pi)
└── docs/               site du tutoriel (GitHub Pages)
```

## Le site du tutoriel

`docs/` est un petit site statique au thème PixoGlace : une page d'accueil pour choisir sa version,
puis un guide par version (étapes à cocher, commandes à copier, dépannage).
Publication : dépôt GitHub → *Settings* → *Pages* → branche `main`, dossier `/docs`.

## Licence

Le code et les guides sont sous licence [GPL-3.0](LICENSE). Le nom PixoBordj et son logo n'en font pas
partie : voir [COPYRIGHT](COPYRIGHT) et [TRADEMARKS.md](TRADEMARKS.md). Les logiciels installés par les
guides (Jellyfin, AdGuard Home, WireGuard…) gardent chacun leur propre licence.
