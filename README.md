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

## Prérequis pour la production

Pour un lab qui tourne jour et nuit et que la famille utilise, pas seulement pour un essai.

**Réseau et box**
- l'accès administrateur à la box ;
- la box sait réserver une adresse (bail DHCP fixe) et rediriger un port (NAT/PAT) ;
- une vraie IPv4 publique, pas de CGNAT, sinon le VPN est impossible : l'IP WAN de la box doit égaler celle de ifconfig.me ;
- un câble Ethernet par serveur, jamais le Wi-Fi ; plusieurs machines : un switch Gigabit.

**Matériel**
- Pi : Raspberry Pi 4 (8 Go), alimentation officielle USB-C 5,1 V 3 A, boîtier ventilé ;
- Pi : un SSD USB plutôt qu'une carte SD pour le système (elle s'use), un disque USB 3 pour les films ;
- Proxmox : PC Intel avec Quick Sync, virtualisation (VT-x, VT-d) activée dans le BIOS, 16 Go de RAM, deux disques ;
- Proxmox : un nom de domaine, et les ports 80 et 443 en plus du 51820 ;
- conseillé : un onduleur, une coupure de courant peut abîmer les disques.

**Sécurité et entretien**
- un gestionnaire de mots de passe : un mot de passe long et différent par service ;
- une copie des films sur un autre disque : le lab ne les sauvegarde pas ;
- une sauvegarde du dossier du projet après chaque changement ;
- un quart d'heure par mois pour les mises à jour ;
- un PC avec un terminal ; aucune connaissance préalable : chaque notion est expliquée.

**Plusieurs machines** (deux Pi, un PC) : [repartition/README.md](repartition/README.md)
([page web](docs/plusieurs.html)) met chaque service là où il tourne le mieux, Jellyfin sur le PC, le DNS sur un Pi.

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
├── repartition/        plusieurs machines : repartir.py dit quel service lancer sur quelle machine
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
