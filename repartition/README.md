# PixoBordj sur plusieurs machines

Jellyfin veut du calcul et le décodage vidéo du PC ; AdGuard veut une machine légère qui ne flanche
jamais ; le tableau veut l'écran. `repartir.py` lit tes machines et dit quoi lancer où.

> Même guide en page web : [docs/plusieurs.html](../docs/plusieurs.html). Garder ce fichier et la page synchronisés.
> Prérequis : le [guide Pi](../raspberry/README.md) (étapes 2 à 5) sur chaque Pi, le
> [guide Proxmox](../proxmox/README.md) sur le serveur.

![Répartition : 2 Pi et un serveur Proxmox](../docs/static/assets/schemas/repartition.svg)

## Sommaire

0. [Qui va où](#0-qui-va-où)
1. [Décrire les machines](#1-décrire-les-machines)
2. [Installer chaque machine](#2-installer-chaque-machine)
3. [Deux AdGuard synchronisés](#3-deux-adguard-synchronisés)
4. [Le serveur Proxmox](#4-le-serveur-proxmox)
5. [Le tableau de toutes les machines](#5-le-tableau-de-toutes-les-machines)
- [Dépannage](#dépannage)

## 0. Qui va où

| Service | Ce qu'il demande | Va sur |
|---|---|---|
| Jellyfin | décoder et convertir la vidéo ; lire le disque des médias | la machine des médias avec décodage matériel (Quick Sync), sinon le plus de cœurs et de RAM |
| FileBrowser | écrire sur le disque des médias | à côté du disque, avec Jellyfin |
| Tableau | l'écran HDMI | la machine de l'écran, sinon la moins chargée |
| AdGuard | répondre vite à chaque requête DNS de la maison | les deux machines les plus légères : DNS principal et secondaire |
| VPN | faire passer le trafic du téléphone | une machine légère, celle du DNS principal |

Chaque machine fait aussi tourner un petit tableau (profil `tableau`) ; celui de l'écran les interroge
tous. Les services se choisissent machine par machine avec `COMPOSE_PROFILES` dans `.env`.

**Où vit chaque réglage :**

```
Box 192.168.1.254 → switch          une adresse fixe par machine ; UDP 51820 → pi-reseau, rien d'autre
├── pi-reseau 192.168.1.87          légère, toujours allumée
│   └── .env  COMPOSE_PROFILES=tableau,adguard,vpn
│       ├── adguardhome             DNS principal : le seul qu'on règle
│       ├── wg-easy                 VPN, reçoit le port 51820
│       └── tableau :3001           donne la charge de ce Pi au tableau de l'écran
├── pi-salon 192.168.1.88           écran HDMI
│   └── .env  COMPOSE_PROFILES=tableau,adguard,adguard-sync  + MACHINES, *_URL
│       ├── tableau :3001           interroge les petits tableaux des autres machines
│       ├── adguardhome             DNS secondaire, prend le relais
│       └── adguard-sync            recopie le principal toutes les 10 minutes
└── serveur Proxmox 192.168.1.10    Intel Quick Sync, disque des médias
    ├── LXC 101 192.168.1.21        Jellyfin
    ├── VM 102 192.168.1.30         FileBrowser, Homepage
    │   └── raspberry/.env  COMPOSE_PROFILES=tableau  TABLEAU_PORT=3003
    └── VM 100 192.168.1.20         passerelle : Caddy reste, wg-easy retiré
```

Sur le [site](../docs/plusieurs.html), un formulaire remplace ces adresses par les tiennes dans toute la page.

## 1. Décrire les machines

Une section par machine dans `machines.ini`, puis le script calcule la répartition. Il ne touche à rien.

> **Comprendre.** Chaque service a un **poids** : Jellyfin pèse lourd (il convertit la vidéo), AdGuard très peu mais doit répondre vite. Le script place d'abord les services exigeants sur la machine qui convient, puis les légers sur les machines les moins chargées.

1. **Fixer une IP par machine** : bail DHCP réservé dans la box, comme à l'étape 2 du guide Pi.
2. **Remplir l'inventaire**, sur le PC, dans `pixobordj/repartition` :
   ```bash
   cp machines.example.ini machines.ini && nano machines.ini
   ```

   | Clé | Valeur |
   |---|---|
   | `ip` | son adresse fixe. Proxmox : la VM docker (102), plus `ip_jellyfin` (LXC 101) et `ip_vpn` (passerelle 100) |
   | `type` | `pi`, `pc` (Linux + Docker) ou `proxmox` |
   | `coeurs`, `ram_go` | nombres entiers |
   | `video` | `oui` si Jellyfin peut décoder en matériel (Intel Quick Sync, NVIDIA…) |
   | `medias` | `oui` là où le disque des films est branché |
   | `ecran` | `oui` là où l'écran HDMI est branché |
3. **Lancer le calcul** :
   ```bash
   python3 repartir.py machines.ini
   ```

**Résultat attendu**, avec l'exemple (deux Pi, un serveur Proxmox) :

```
  jellyfin     → serveur                  décodage vidéo matériel
  filebrowser  → serveur                  à côté du disque des médias
  tableau      → pi-salon                 l'écran HDMI y est branché
  adguard      → pi-reseau, pi-salon      léger et toujours prêt, loin des gros calculs
  vpn          → pi-reseau                léger ; avec le DNS principal, que le VPN donne aux téléphones
```

Suivent les lignes `.env` de chaque machine et les réglages communs : on s'en sert aux étapes suivantes.

## 2. Installer chaque machine

Même projet partout ; seul `.env` change, avec les lignes données par le script.

> **Comprendre.** Un même `compose.yaml` sur toutes les machines : chaque service y porte un **profil**. `COMPOSE_PROFILES` dans `.env` dit lesquels allumer ici ; les autres restent éteints.

1. **Chaque Pi** : étapes 2, 3 et 5 du [guide Pi](../raspberry/README.md). L'étape 4 (disque des
   médias) seulement sur la machine `medias`.
2. **Coller les lignes du script** dans le `.env` de la machine (elles remplacent celles de l'exemple).
   Pour pi-reseau :
   ```
   COMPOSE_PROFILES=tableau,adguard,vpn
   PI_HOST=192.168.1.87
   ```
3. **Lancer** : seuls les services de `COMPOSE_PROFILES` démarrent.
   ```bash
   docker compose up -d --build
   docker compose ps
   ```

**Résultat attendu**, sur pi-reseau : `adguardhome`, `wg-easy`, `socket-proxy` et `tableau` en `running`, et rien d'autre.

<details><summary>Ça ne marche pas ?</summary>

- **« no service selected »** ou rien ne démarre : `COMPOSE_PROFILES` manque dans `.env`.
- **Un service en trop** : `docker compose up -d --remove-orphans` ne l'arrête pas, car il est seulement
  hors profil ; `docker stop nom && docker rm nom`.
</details>

## 3. Deux AdGuard synchronisés

Deux DNS : si un Pi s'éteint, la maison garde Internet. On ne règle que le principal, la Synchro DNS recopie.

> **Comprendre.** Un appareil connaît deux DNS : s'il n'obtient pas de réponse du **principal**, il demande au **secondaire**. Pour que les deux bloquent la même chose, `adguard-sync` lit les réglages du principal par son API et les écrit dans le secondaire.

1. **Le principal** (pi-reseau) : étape 6 du guide Pi, listes de blocage comprises.
2. **Le secondaire** (pi-salon) : seulement l'assistant de `http://192.168.1.88:3000`, avec le **même**
   identifiant et mot de passe, puis les mêmes `ADGUARD_USER` / `ADGUARD_PASSWORD` dans son `.env`.
   Son profil `adguard-sync` recopie le principal toutes les 10 minutes (listes, règles, clients).
   ```bash
   docker compose up -d
   docker compose logs adguard-sync | tail
   ```
3. **Les appareils** : DNS `192.168.1.87` puis `192.168.1.88` en secondaire. Dans wg-easy (étape 10 du
   guide Pi), le DNS reste `192.168.1.87`.

**Résultat attendu :** `nslookup doubleclick.net 192.168.1.88` répond `0.0.0.0`, comme le principal.

<details><summary>Ça ne marche pas ?</summary>

- **Synchro : 401 ou « unauthorized »** : identifiants différents entre les deux AdGuard ou absents du `.env` de pi-salon.
- **Synchro : « connection refused »** : `ADGUARD_ORIGIN_URL` faux, ou le principal est éteint.
</details>

## 4. Le serveur Proxmox

Le serveur garde Jellyfin (Quick Sync) et FileBrowser comme dans son guide ; il cède le DNS et le VPN aux Pi.

> **Comprendre.** Le **pare-feu** Proxmox décide qui parle à qui. Le LXC Jellyfin est enfermé : il ne peut joindre que les adresses autorisées. Si le DNS part sur les Pi, il faut l'autoriser à les interroger, sinon Jellyfin ne trouve plus rien sur Internet (affiches, métadonnées).

1. **Retirer ce qui part sur les Pi**, comme le script l'indique :
   - AdGuard : supprime le service `adguardhome` de `stacks/infra/compose.yaml` (Homepage reste), puis
     `docker compose up -d --remove-orphans` dans `stacks/infra` ;
   - VPN : supprime le service `wg-easy` du compose de `/opt/gateway` sur la passerelle (VM 100), puis
     `docker compose up -d --remove-orphans` ; la box redirige UDP 51820 vers `192.168.1.87`.
2. **Le pare-feu du LXC Jellyfin** n'autorise le DNS que vers la VM docker : dans
   `proxmox/firewall/101.fw`, remplace `192.168.1.30` par les deux Pi dans les règles du port 53, puis
   recopie-le dans `/etc/pve/firewall/`.
3. **Le petit tableau** sur la VM docker (102), avec le compose du Pi, dans `pixobordj/raspberry`. Le
   port 3003 évite Homepage (3001) et 3002.
   ```bash
   cp .env.example .env && nano .env      # COMPOSE_PROFILES=tableau, PI_HOST=192.168.1.30, TABLEAU_PORT=3003
   docker compose up -d --build
   ```

**Résultat attendu :** `curl -s http://192.168.1.30:3003/api/system` renvoie le processeur et la mémoire de la VM.

Jellyfin tourne dans un LXC sans Docker : il n'apparaît pas dans les conteneurs du tableau, mais son
cadre (films, lectures) marche.

## 5. Le tableau de toutes les machines

Le tableau de l'écran montre les conteneurs et la charge de chaque machine, et les cadres des services
installés ailleurs.

> **Comprendre.** Chaque petit tableau publie la santé de sa machine sur `/api/system` et ses conteneurs sur `/api/containers`. Le tableau de l'écran les interroge toutes les quelques secondes et assemble le tout ; une machine qui ne répond pas s'affiche « injoignable ».

1. **Le .env de la machine de l'écran** : les lignes du script, plus les identifiants des services lointains.
   Pour pi-salon :
   ```
   MACHINES=pi-reseau=http://192.168.1.87:3001,serveur=http://192.168.1.30:3003
   ADGUARD_URL=http://192.168.1.87:8082
   JELLYFIN_URL=http://192.168.1.21:8096
   WG_URL=http://192.168.1.87:51821
   JELLYFIN_API_KEY=...      # clé du Jellyfin du serveur
   WG_USER=...               # compte wg-easy de pi-reseau
   WG_PASSWORD=...
   ```
   Puis `docker compose up -d`.
2. **L'écran** : étape 11 du guide Pi, sur pi-salon.

**Résultat attendu :** sur `http://192.168.1.88:3001`, une ligne par machine sous les disques
(processeur, mémoire, température) et les conteneurs de toutes les machines, chacun avec le nom de sa machine.

## Dépannage

| Problème | Solution |
|---|---|
| Une machine affiche « injoignable » | Son petit tableau ne répond pas : `curl http://IP:PORT/api/system` depuis la machine de l'écran, puis `docker compose ps` sur la machine (profil `tableau` présent ?). |
| Après une mise à jour, plus aucun service ne démarre | Les services se choisissent maintenant par profil. Ajoute dans `.env` `COMPOSE_PROFILES=adguard,jellyfin,filebrowser,tableau,vpn` (une seule machine : tous), puis `docker compose up -d`. |
| Le cadre Jellyfin, AdGuard ou VPN reste vide | L'URL ou les identifiants du service lointain manquent dans le `.env` de l'écran (`JELLYFIN_URL` + `JELLYFIN_API_KEY`, `ADGUARD_URL` + `ADGUARD_*`, `WG_URL` + `WG_*`). |
| Le serveur Proxmox est éteint | Plus de films, mais Internet, le blocage des pubs et le VPN continuent : ils sont sur les Pi. |

Les règles exactes de placement sont en tête de [repartir.py](repartir.py) ; les tests :
`python3 test_repartir.py`.
