# PixoBordj Pi — un home lab complet sur Raspberry Pi 4

Films et séries pour toute la maison, pubs bloquées, horaires de prière, tableau de bord
sur un écran, accès depuis l'extérieur par VPN… le tout sur un **Raspberry Pi 4 (8 Go)**,
dans Docker, **sans service extérieur ni abonnement**.

> Version illustrée de ce tutoriel : [docs/raspberry.html](../docs/raspberry.html)
> (page web au thème PixoGlace, publiable sur GitHub Pages).
> Version PC avec Proxmox : [proxmox/README.md](../proxmox/README.md). Comparatif des deux : [README principal](../README.md).

![Tableau de bord PixoBordj](../docs/static/assets/tableau.webp)

## Sommaire

1. [Ce que tu obtiens](#ce-que-tu-obtiens)
2. [Comment c'est organisé](#comment-cest-organisé)
3. [Matériel](#1-matériel)
4. [Installer Raspberry Pi OS](#2-installer-raspberry-pi-os)
5. [Préparer le système](#3-préparer-le-système)
6. [Disque des médias](#4-disque-des-médias)
7. [Installer PixoBordj](#5-installer-pixobordj)
8. [AdGuard Home — bloquer les pubs](#6-adguard-home--bloquer-les-pubs)
9. [Jellyfin — films et séries](#7-jellyfin--films-et-séries)
10. [FileBrowser — déposer des fichiers](#8-filebrowser--déposer-des-fichiers)
11. [Prières — coller à sa mosquée](#9-prières--coller-à-sa-mosquée)
12. [Tableau de bord](#10-tableau-de-bord)
13. [VPN — regarder depuis ailleurs](#11-vpn--regarder-depuis-ailleurs)
14. [Écran branché sur le Pi](#12-écran-branché-sur-le-pi)
15. [Au quotidien](#13-au-quotidien)
16. [Dépannage](#14-dépannage)

## Ce que tu obtiens

| Service | Adresse | Rôle |
|---|---|---|
| Jellyfin | http://192.168.1.87:8096 | films, séries, animés, musique (télé, téléphone, PC) |
| AdGuard Home | http://192.168.1.87:8082 | bloqueur de pubs et de pisteurs pour tout l'appareil |
| Prières | http://192.168.1.87:8090 | horaires calculés sur le Pi, page plein écran, API |
| FileBrowser | http://192.168.1.87:8083 | déposer / ranger des films depuis un navigateur |
| Tableau de bord | http://192.168.1.87:3001 | tout en un coup d'œil, pensé pour un écran 16:9 |
| VPN WireGuard | http://192.168.1.87:51821 | profils VPN (QR codes) pour l'accès depuis l'extérieur |

Ressources : environ **1,2 Go de RAM sur 8** et un CPU presque au repos.

**Les règles du jeu :**
- **Aucun service extérieur** (pas de DuckDNS, pas de compte en ligne). Seule exception : la météo du tableau (Open-Meteo, sans compte ni clé).
- **Un seul port ouvert sur la box** : 51820/UDP pour le VPN. Rien d'autre n'est visible depuis Internet.
- **La box n'est pas modifiée** (DHCP intact) : si le Pi est éteint, Internet marche toujours pour tout le monde.

## Comment c'est organisé

```
              Internet
                 │  seul 51820/UDP est redirigé (VPN)
                 ▼
        ┌─────────────────┐
        │  Bbox           │ 192.168.1.254 — DHCP et DNS inchangés
        └────────┬────────┘
                 │ réseau maison 192.168.1.0/24
                 ▼
 ┌───────────────────────────────────────────────────────────────┐
 │ Raspberry Pi 4 — 192.168.1.87 — Docker (stack « pixobordj-pi »)  │
 │                                                               │
 │  adguardhome :53 :8082   jellyfin :8096    prieres :8090      │
 │  filebrowser :8083       tableau  :3001    wg-easy :51820/udp │
 │                                                    :51821     │
 │  socket-proxy (lecture seule de Docker, pour le tableau)      │
 │                                                               │
 │  SSD/SD : système + /opt/pixobordj    Disque USB : /mnt/data    │
 └───────────────────────────────────────────────────────────────┘
```

```
pixobordj/
├── raspberry/                ← tout ce qui tourne sur le Pi
│   ├── compose.yaml          les 7 services
│   ├── .env.example          réglages (copier en .env)
│   └── tableau/              tableau de bord (FastAPI + une page HTML) et terminal.py (écran en mode terminal)
├── animation/                mascotte et personnage animés de l'écran en mode terminal
├── stacks/prieres/           application des prières (partagée avec la version Proxmox)
├── proxmox/hote/             install-kiosk.sh + ecran.sh (écran plein écran : terminal ou navigateur)
└── docs/                     page web du tutoriel
```

Les adresses de ce guide : box **192.168.1.254**, Pi **192.168.1.87**, utilisateur **pixobordj**.
Remplace-les par les tiennes si elles diffèrent.

---

## 1. Matériel

| Élément | Pourquoi |
|---|---|
| Raspberry Pi 4, **8 Go** (4 Go suffit sans marge) | — |
| Alimentation officielle **5 V / 3 A** | une alimentation faible provoque des plantages aléatoires |
| Boîtier avec **ventilateur ou radiateur** | le Pi 4 ralentit au-delà de 80 °C |
| **SSD USB 3** pour le système (ou une bonne carte SD) | plus rapide et ne s'use pas |
| Disque USB 3 pour les médias (port **bleu**) | ici un disque de 1 To |
| **Câble Ethernet** | indispensable pour Jellyfin et le VPN |
| Hub USB **alimenté** si SSD + disque 2,5" | le Pi ne fournit pas assez de courant pour deux disques |

## 2. Installer Raspberry Pi OS

1. Sur le PC : **Raspberry Pi Imager** → *Raspberry Pi 4* → **Raspberry Pi OS Lite (64-bit)**
   (sans bureau, pas la version 32 bits) → ta carte SD ou ton SSD.
2. À la question *Modifier les réglages* → **Oui** :
   - nom d'hôte `pixobordj-pi`, utilisateur **`pixobordj`** + mot de passe ;
   - fuseau horaire **Europe/Paris**, clavier `fr` ;
   - onglet *Services* → **Activer SSH** (sinon la connexion est refusée).
3. Branche le câble Ethernet, démarre le Pi, attends 2 minutes.
4. Dans la Bbox, repère le Pi (*pixobordj-pi*) et **réserve son IP** : 192.168.1.87
   (baux DHCP statiques). Il gardera toujours la même adresse.
5. Depuis le PC :
   ```bash
   ssh pixobordj@192.168.1.87
   ```

## 3. Préparer le système

```bash
sudo apt update && sudo apt full-upgrade -y
# mises à jour de sécurité automatiques
sudo apt install -y unattended-upgrades gdisk && sudo dpkg-reconfigure -f noninteractive unattended-upgrades
# Docker
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
# heure française (sinon l'horloge et les prières sont décalées)
sudo timedatectl set-timezone Europe/Paris
# mémoire par conteneur (désactivée par défaut sur Raspberry Pi OS, utile au tableau)
grep -q cgroup_memory /boot/firmware/cmdline.txt || \
  sudo sed -i '1 s/$/ cgroup_enable=memory cgroup_memory=1/' /boot/firmware/cmdline.txt
sudo reboot
```

Reconnecte-toi, puis vérifie : `docker run --rm hello-world` (sans `sudo`) et `date` (heure de Paris).

Le port 53 (DNS) est libre par défaut sur Raspberry Pi OS : rien à faire pour AdGuard.

## 4. Disque des médias

```bash
lsblk                                   # repère le disque USB, ex. /dev/sda (taille ~931,5G pour 1 To)
# ⚠ EFFACE le disque : vérifie bien la lettre (pas celui du système !)
sudo sgdisk -Z /dev/sda && sudo sgdisk -n1:0:0 /dev/sda && sudo mkfs.ext4 -L data /dev/sda1
sudo mkdir -p /mnt/data
echo 'LABEL=data /mnt/data ext4 defaults,nofail 0 2' | sudo tee -a /etc/fstab
sudo systemctl daemon-reload && sudo mount -a
sudo mkdir -p /mnt/data/media/{films,series,animes,musique}
sudo chown -R $USER: /mnt/data/media
df -h /mnt/data                         # le disque doit apparaître
```

`nofail` : si le disque est débranché, le Pi démarre quand même.

## 5. Installer PixoBordj

Copie **tout le projet** (le Pi réutilise `stacks/prieres` et `proxmox/hote`) :

```bash
# depuis le PC, dans le dossier qui contient pixobordj/
scp -r pixobordj pixobordj@192.168.1.87:
# sur le Pi
sudo mv ~/pixobordj /opt/pixobordj && cd /opt/pixobordj/raspberry
cp .env.example .env && nano .env
```

Dans `.env`, au minimum :

| Variable | Valeur |
|---|---|
| `PUID` / `PGID` | ton utilisateur (commande `id`, en général 1000) |
| `PI_HOST` | `192.168.1.87` |
| `MEDIA_PATH` | `/mnt/data/media` |
| `PRAYER_CITY`, `PRAYER_LAT`, `PRAYER_LON` | ta ville et ses coordonnées (clic droit dans Google Maps) |

Les autres lignes se remplissent plus tard (étapes 9 à 11).

```bash
# dossiers créés à ton nom (sinon Docker les crée en root et Jellyfin / FileBrowser plantent)
mkdir -p jellyfin/config jellyfin/cache filebrowser/database filebrowser/config wireguard
docker compose up -d --build            # 1er lancement : quelques minutes (2 images construites sur le Pi)
docker compose ps                       # tout doit être "running"
```

## 6. AdGuard Home — bloquer les pubs

### Premier réglage

1. `http://192.168.1.87:3000` → assistant :
   - *Interface web d'administration* : **Toutes les interfaces**, port **80** ;
   - *Serveur DNS* : **Toutes les interfaces**, port **53** ;
   - l'assistant affiche des exemples d'adresses (parfois 192.168.1.1) : ignore-les, l'adresse du Pi est **192.168.1.87** ;
   - crée l'identifiant et le mot de passe admin.
2. Ensuite, l'interface est sur **`http://192.168.1.87:8082`**.
3. *Filtres* → *Listes de blocage DNS* → *Ajouter* → *Choisir dans la liste* :
   **AdGuard DNS filter** (déjà là), **AdAway**, **Liste FR** (*AdGuard French adservers*).

### Faire passer les appareils par AdGuard

La Bbox ne permet pas de remplacer le DNS qu'elle distribue, et on ne touche pas à son DHCP.
On règle donc le DNS **sur chaque appareil** à protéger :

| Appareil | Où |
|---|---|
| iPhone / iPad | *Réglages* → *Wi-Fi* → (i) → *Configurer le DNS* → *Manuel* → `192.168.1.87` |
| Android | *Wi-Fi* → réseau → *Modifier* → *IP statique* → DNS 1 `192.168.1.87` |
| Windows | *Paramètres* → *Réseau* → *Modifier les options DNS* → *Manuel* → IPv4 `192.168.1.87` |
| Linux | `nmcli con mod "NOM" ipv4.dns 192.168.1.87 ipv4.ignore-auto-dns yes && nmcli con up "NOM"` |
| Télé / console | réglages réseau → DNS manuel `192.168.1.87` |

Deux pièges qui font « contourner » AdGuard :
- **IPv6** : la Bbox annonce aussi son propre DNS en IPv6. Désactive l'IPv6 dans la Bbox
  (ou sur l'appareil), sinon une partie des requêtes ne passe jamais par le Pi.
- **DNS sécurisé du navigateur** (DoH) : Chrome/Edge → *Confidentialité* → **Utiliser un DNS sécurisé** : désactivé ;
  Firefox → *Paramètres* → *DNS via HTTPS* : désactivé.

**Vérifier** sur l'appareil réglé :
```bash
nslookup doubleclick.net          # doit répondre 0.0.0.0
```
Puis le *Journal des requêtes* d'AdGuard doit montrer l'IP de l'appareil.

Si le Pi est éteint, seuls ces appareils perdent l'accès aux sites : remets leur DNS en *Automatique*.

### Bloquer les pubs d'un site précis

1. Ouvre le site sur un appareil réglé, puis AdGuard → *Journal des requêtes*, filtre par l'IP de l'appareil.
2. Repère les domaines publicitaires (noms en `ads`, `track`, `pop`, `analytics`…).
3. *Filtres* → *Règles personnalisées* → une règle par domaine : `||rank.similarweb.com^`
4. Recharge le site. **Une règle à la fois** : si la vidéo ne se lance plus, retire la dernière.

Ne bloque pas les domaines qui servent la vidéo elle-même (lecteurs, hébergeurs). Les pubs servies
par le site lui-même (même domaine que la page) sont invisibles pour un DNS : pour celles-là,
ajoute l'extension **uBlock Origin** au navigateur.

## 7. Jellyfin — films et séries

1. `http://192.168.1.87:8096` → assistant : langue, **compte admin**.
2. Médiathèques (une par type) :

   | Type | Dossier |
   |---|---|
   | Films | `/media/films` |
   | Séries | `/media/series` |
   | Séries (pour les animés) | `/media/animes` |
   | Musique | `/media/musique` |
3. *Tableau de bord* → *Utilisateurs* : **un compte par personne** (reprise de lecture séparée).
4. *Lecture* → *Transcodage* : **Aucun** accélérateur matériel (le Pi 4 n'en a pas d'utilisable).
5. Dans les applis (télé, téléphone) : *Nom d'hôte / serveur* = **`http://192.168.1.87:8096`**.

**Pour une lecture fluide (« direct »)** : le Pi ne sait pas convertir une vidéo en temps réel.
Privilégie vidéo **H264** (ou HEVC si la télé le lit), son **AAC** ou **AC3**, sous-titres **SRT**.
Évite les sous-titres image (PGS des Blu-ray) et le 4K HDR. Dans les applis, qualité **Maximum / Auto**.
Le tableau de bord signale en rouge un **transcodage** en cours.

**Ranger les séries** pour que Jellyfin les reconnaisse :
```
series/
└── Dragon Ball (1986)/
    ├── Saison 01/
    │   ├── Dragon Ball S01E01.mkv
    │   └── …
    └── (ou directement les épisodes ici, sans dossier de saison)
```
Chaque épisode dans son propre dossier = Jellyfin croit que chaque dossier est une saison. Pour tout
ramener à la racine de la série :
```bash
cd "/mnt/data/media/animes/Dragon Ball (1986)"
find . -mindepth 2 -type f -exec mv -n -t . {} +    # remonte les fichiers
find . -name '*.nfo' -delete                          # anciennes fiches (mauvaises infos)
find . -mindepth 1 -type d -empty -delete             # dossiers vides
```
Puis dans Jellyfin : la série → *⋮* → *Actualiser les métadonnées* → **Remplacer toutes les métadonnées**.

## 8. FileBrowser — déposer des fichiers

`http://192.168.1.87:8083`, identifiant **admin**. Le mot de passe est généré au premier démarrage :
```bash
docker logs filebrowser 2>&1 | grep -i password
```
Change-le tout de suite (*Paramètres* → *Profil*). FileBrowser voit uniquement le disque des médias.

**Copier depuis le PC, quel outil ?**
- quelques fichiers, depuis un téléphone → FileBrowser ;
- un gros dossier depuis le PC → `rsync` (reprend là où il s'est arrêté si la copie est coupée) :
  ```bash
  rsync -avP "Dragon Ball (1986)" pixobordj@192.168.1.87:/mnt/data/media/animes/
  ```
- les fichiers du projet (`/opt/pixobordj`) → `scp` (FileBrowser n'y a pas accès).

## 9. Prières — coller à sa mosquée

Les horaires sont **calculés sur le Pi** (calcul astronomique, sans Internet).
Pour qu'ils collent à ceux de ta mosquée (Mawaqit, calendrier papier…) :

1. Commence par la méthode suivie par la mosquée : `PRAYER_METHOD=UOIF` (12°, courante en France) ou `MWL`.
2. Compare **Fajr et Isha** : s'ils sont décalés, passe en angles personnalisés :
   `PRAYER_METHOD=CUSTOM`, `PRAYER_FAJR_ANGLE=…`, `PRAYER_ISHA_ANGLE=…`
   (angle plus petit = Fajr plus tard et Isha plus tôt).
3. Corrige les **écarts constants** (Dhuhr, Asr, Maghrib : souvent quelques minutes de précaution)
   avec `PRAYER_TUNE`, en minutes.
4. `docker compose up -d` puis compare sur plusieurs jours.

Exemple réel, aligné sur une mosquée d'Île-de-France affichée sur Mawaqit :
```ini
PRAYER_METHOD=CUSTOM
PRAYER_FAJR_ANGLE=15.5
PRAYER_ISHA_ANGLE=15
PRAYER_TUNE=dhuhr:7,asr:1,maghrib:5
```

La date hégirienne suit le calendrier Umm al-Qura : `HIJRI_OFFSET=-1` ou `1` si la mosquée a un jour d'écart.
Routes utiles : `/api/today`, `/api/month/2026/12` (calendrier à imprimer), `/docs` (documentation interactive).

## 10. Tableau de bord

`http://192.168.1.87:3001`, conçu pour un **écran 16:9** (1080p, 2K ou 4K) : tout tient
sans défilement et le texte de chaque cadre s'adapte à sa taille.

| Zone | Contenu |
|---|---|
| Bandeau | grande horloge, date + date hégirienne, état des services, état du Pi, météo + 3 jours |
| Prières | prochaine prière avec anneau de compte à rebours, liste du jour (passées ✓, prochaine en or) |
| Calendrier | mois en cours avec le jour hégirien, **jours fériés** (or) et **fêtes islamiques** (vert), les 4 prochains événements en J-x |
| Raspberry Pi | jauges CPU / mémoire / température, courbe des 5 dernières minutes, réseau, disques |
| Conteneurs | une tuile par service : état, CPU, RAM, depuis quand il tourne (clic = ouvre le service) |
| VPN | chaque profil WireGuard : en ligne (et volume téléchargé), « vu il y a… » ou « jamais connecté » |
| AdGuard | pubs bloquées sur 24 h + courbe heure par heure |
| Jellyfin | qui regarde quoi (avec alerte **transcodage**), nombre de films / séries / épisodes |

Les trois derniers cadres ont besoin d'identifiants dans `.env` (sinon ils expliquent quoi faire) :

| Variable | Où la trouver |
|---|---|
| `ADGUARD_USER` / `ADGUARD_PASSWORD` | tes identifiants AdGuard |
| `JELLYFIN_API_KEY` | Jellyfin → *Tableau de bord* → *Clés API* → **+** (nom : `tableau`) |
| `WG_USER` / `WG_PASSWORD` | le compte admin de wg-easy (double authentification désactivée) |

```bash
docker compose up -d tableau
```

Sécurité : le tableau lit Docker via `socket-proxy` (lecture seule, aucun port publié), tourne
sans droits (`read_only`, aucune capacité) et ne renvoie jamais les clés du VPN au navigateur.
Fériés : France métropolitaine (Alsace-Moselle : voir le commentaire dans `tableau/app/calendrier.py`).

## 11. VPN — regarder depuis ailleurs

Une fois connecté au VPN (appli **WireGuard**), le téléphone ou le PC est « à la maison » :
Jellyfin, le tableau de bord… aux adresses habituelles, et les pubs bloquées par AdGuard.
Aucun service extérieur : le téléphone se connecte directement à l'**IP publique de la box**.

### a. Vérifier que la box a une vraie IP publique

Bbox → *Internet* : note l'**IP WAN**. Sur le PC, ouvre `https://ifconfig.me`.
**Même adresse** → c'est bon. Adresse différente ou en `100.64.x.x` → CGNAT : le VPN ne
pourra pas fonctionner tel quel (demande une IPv4 publique à l'opérateur).

### b. Ouvrir le port sur la box

Bbox → redirection de ports (*NAT/PAT*) : **UDP 51820 → 192.168.1.87 port 51820**
(même port en interne et en externe). **Rien d'autre** : jamais 51821 ni 8096.

### c. Démarrer et configurer wg-easy

```bash
cd /opt/pixobordj/raspberry && docker compose up -d wg-easy
```

1. `http://192.168.1.87:51821` (depuis la maison) → assistant : compte admin (mot de passe solide),
   *Host* = **l'IP WAN de la Bbox** (ex. `203.0.113.42`), *Port* `51820`.
2. *Admin* → *Config* :
   - **DNS** : `192.168.1.87` → les pubs sont bloquées aussi en déplacement ;
   - **Allowed IPs** : `192.168.1.0/24` → seul le trafic vers la maison passe par le VPN.
3. **Un profil par appareil** : *New client* → QR code → appli **WireGuard** (iPhone / Android)
   → *Ajouter un tunnel* → *Scanner un QR code*. Sur PC : télécharge le fichier `.conf`.
4. Ajoute `WG_USER` / `WG_PASSWORD` dans `.env` → `docker compose up -d tableau` : le cadre VPN
   affiche les profils et ceux qui sont connectés.

**Tester** : coupe le Wi-Fi du téléphone, active le VPN en 4G/5G, ouvre `http://192.168.1.87:8096`
(dans l'appli Jellyfin : même adresse de serveur qu'à la maison).

**Si l'IP de la box change** (rare : panne, changement d'offre) : le VPN ne se connecte plus.
Note la nouvelle IP WAN, puis wg-easy → *Admin* → *Config* → **Host** ; sur chaque appareil,
appli WireGuard → le tunnel → *Modifier* → **Point de terminaison** `nouvelle-ip:51820`
(ou re-scanner le QR code).

⚠ Le dossier `wireguard/` contient les clés du VPN : ne le partage pas, sauvegarde-le.
Appareil perdu ou volé : supprime son profil dans wg-easy.

> **Pourquoi `compose.yaml` remplace l'`entrypoint` de wg-easy ?** Le noyau récent du Pi (6.18)
> n'a plus l'ancien iptables « legacy », que l'image choisit par défaut (erreur
> `Module ip_tables not found`). Le compose bascule l'image sur `iptables-nft` avant son démarrage normal.

## 12. Écran branché sur le Pi

Un écran HDMI peut afficher le tableau de bord en plein écran dès le démarrage, éteint de 23 h à 7 h.
Deux affichages au choix, tous deux sans bureau (Cage) :

| | **Terminal** (conseillé sur le Pi) | **Navigateur** |
|---|---|---|
| Rendu | façon btop : texte, courbes, logo, mascotte et personnage animés | la page web du tableau (logo, mascotte et personnage figés par état) |
| Programme | terminal `foot` + `tableau/terminal.py` | Chromium |
| Mémoire | bien moins qu'un navigateur | plusieurs centaines de Mo |

![Le tableau en mode terminal](../docs/static/assets/terminal.webp)

### Mode terminal

```bash
sudo bash /opt/pixobordj/proxmox/hote/install-kiosk.sh terminal
```

Il lit la même API que la page (`:3001`) et montre tout ce qui tient à l'écran : plus il y a de place,
plus il en montre (tous les conteneurs, la météo de la semaine).

| Zone | Contenu |
|---|---|
| En-tête | grande horloge, date et date hégirienne, météo du moment (ressenti, vent, humidité) ; le personnage s'y promène |
| Prières | anneau qui se remplit jusqu'à la prochaine prière, compte à rebours à la seconde, heure du Chourouq |
| Météo | jusqu'à 7 jours |
| Système | courbes CPU, température et réseau sur 10 min, charge, mémoire, place libre des disques |
| Calendrier | mois en cours, **jours fériés** (orange), **fêtes islamiques** (turquoise), prochains événements en J-x |
| Homelab | la mascotte et l'état global en clair |
| Conteneurs, Jellyfin, VPN, AdGuard | comme sur la page ; un conteneur en panne reste toujours visible, en rouge |

La mascotte et le personnage (dossier `animation/` du projet) suivent l'état du Pi :

| État | Quand | Le personnage |
|---|---|---|
| Tout va bien | le reste du temps | patrouille dans l'en-tête |
| Gros calcul | CPU ≥ 80 %, charge ≥ 1 par cœur ou ≥ 70 °C | court |
| Attention | un conteneur arrêté ou malsain, un disque ≥ 95 %, ≥ 78 °C | a mal |
| Services morts | aucun conteneur ne tourne, ou le tableau ne répond plus | tombe et reste au sol |
| Au repos | entre 0 h et 6 h si le CPU est sous 15 % | reste immobile |
| Mise à jour | `apt` / `dpkg` en cours sur le Pi | patrouille |

Les seuils se règlent en haut de `animation/etat.py`.

- **Taille du texte** : calculée selon la résolution de l'écran pour avoir environ 130 colonnes × 38 lignes
  (24 px en 1080p, 32 px en 1440p). Pour la forcer, en pixels : `install-kiosk.sh terminal "" 28`.
- **Mises à jour** : le kiosque lance `terminal.py` directement depuis `/opt/pixobordj`. Après un `rsync`,
  `sudo systemctl restart kiosk` suffit.
- **Depuis le PC** (pour essayer) : `python3 raspberry/tableau/terminal.py http://192.168.1.87:3001`
  (paquets `python3-rich` et `python3-pil`). La mascotte et le personnage n'apparaissent que dans un terminal
  qui affiche le Sixel, comme `foot`.

### Mode navigateur

```bash
sudo bash /opt/pixobordj/proxmox/hote/install-kiosk.sh "http://localhost:3001/?eco" 1.0   # tableau de bord (mode éco)
sudo bash /opt/pixobordj/proxmox/hote/install-kiosk.sh http://localhost:8090 1.0   # ou prières seules
```

Le 2ᵉ argument est le zoom : `1.0` pour le tableau (il s'adapte déjà à l'écran).
`?eco` allège la page pour le Pi : horloge sans secondes, compte à rebours à la minute, aucune animation,
rafraîchissements espacés (conteneurs toutes les minutes), mascotte et personnage figés sur une image par état.
Dans un navigateur, `http://192.168.1.87:3001` garde la version complète, avec le personnage qui marche dans l'en-tête.

### Commandes

Relancer le script remplace l'affichage immédiatement (pour changer de mode ou d'adresse).

| Action | Commande |
|---|---|
| Éteindre / rallumer l'écran | `ecran off` / `ecran on` |
| Recharger (après une mise à jour) | `sudo systemctl restart kiosk` |
| Voir les erreurs de l'affichage | `sudo journalctl -u kiosk -n 50` |
| Désactiver l'affichage | `sudo systemctl disable --now kiosk` |

## 13. Au quotidien

Dans `/opt/pixobordj/raspberry` :

| Action | Commande |
|---|---|
| État | `docker compose ps` |
| Logs | `docker compose logs -f jellyfin` |
| Après modif de `.env` | `docker compose up -d` |
| Après modif du code (prières, tableau) | `docker compose up -d --build` |
| Mettre à jour les images | `docker compose pull --ignore-buildable && docker compose build --pull && docker compose up -d --remove-orphans && docker image prune -f` |
| Température | `vcgencmd measure_temp` (sous 70 °C au repos) |
| Place restante | `df -h / /mnt/data` |

**Envoyer des modifications du PC vers le Pi** (sans écraser les réglages ni les données du Pi) :
```bash
rsync -av --exclude .env --exclude 'raspberry/adguard/' --exclude 'raspberry/jellyfin/' \
  --exclude 'raspberry/filebrowser/' --exclude 'raspberry/wireguard/' \
  pixobordj/ pixobordj@192.168.1.87:/opt/pixobordj/
```
puis sur le Pi : `docker compose up -d --build` et `sudo systemctl restart kiosk`.

**Sauvegarde** : le dossier `/opt/pixobordj/raspberry` contient tout ce qui compte
(`.env`, réglages AdGuard, Jellyfin, FileBrowser, clés du VPN). Copie-le de temps en temps sur le PC :
```bash
# depuis le PC
ssh pixobordj@192.168.1.87 'cd /opt/pixobordj && sudo tar czf - raspberry' > pixobordj-pi-$(date +%F).tar.gz
```
**Restaurer** sur un Pi neuf : étapes 2 à 4, copie du projet, puis
`sudo tar xzf pixobordj-pi-AAAA-MM-JJ.tar.gz -C /opt/pixobordj` et `docker compose up -d --build`.
Les films ne sont pas sauvegardés (trop gros) : garde-les sur un autre disque si tu y tiens.

## 14. Dépannage

| Symptôme | Cause et solution |
|---|---|
| `ssh` : *Connection refused* | SSH non activé dans Raspberry Pi Imager : refais la carte en cochant *Activer SSH*. *Host key changed* après une réinstallation : `ssh-keygen -R 192.168.1.87`. |
| Jellyfin ou FileBrowser redémarre en boucle | dossiers créés en root par Docker : `sudo chown -R $USER: jellyfin filebrowser` puis `docker compose up -d`. |
| Heure fausse, prières décalées d'une heure | `sudo timedatectl set-timezone Europe/Paris` et `TZ=Europe/Paris` dans `.env`. |
| Prières décalées de quelques minutes | étape 9 (méthode, angles, `PRAYER_TUNE`). |
| AdGuard ne bloque rien | l'appareil n'utilise pas le Pi comme DNS : étape 6 (DNS manuel, IPv6, DNS sécurisé du navigateur). Vérifie avec `nslookup doubleclick.net`. |
| Tableau : *Jellyfin : HTTP Error 401* | clé API fausse ou supprimée : recrée-la dans Jellyfin, mets-la dans `JELLYFIN_API_KEY`, `docker compose up -d tableau`. |
| Tableau : RAM des conteneurs vide | ligne `cgroup_memory` absente de `/boot/firmware/cmdline.txt` (étape 3), puis redémarrage. |
| Tableau coupé ou trop petit sur l'écran | navigateur : relance `install-kiosk.sh … 1.0` (zoom). Terminal : `install-kiosk.sh terminal "" 20` (taille du texte en pixels, plus petit = plus de détails). |
| Mode terminal : ni mascotte ni personnage | `python3-pil` manquant (relance `install-kiosk.sh terminal`) ou dossier `animation/` absent du Pi (`rsync`). |
| `install-kiosk.sh` : *L'utilisateur kiosk ne peut pas lire…* | `sudo chmod o+x /opt/pixobordj /opt/pixobordj/raspberry && sudo chmod -R o+rX /opt/pixobordj/raspberry/tableau /opt/pixobordj/animation` (le `.env` reste privé). |
| L'écran n'affiche pas la nouvelle version | `sudo systemctl restart kiosk`. |
| wg-easy : `Module ip_tables not found` | `compose.yaml` pas à jour (bloc `entrypoint` de wg-easy) : recopie-le puis `docker compose up -d --force-recreate wg-easy`. |
| `http://192.168.1.87:51821` ne répond pas | wg-easy lancé sur le PC au lieu du Pi, ou planté : `docker compose logs wg-easy` **sur le Pi**. |
| VPN connecté mais rien ne s'ouvre | redirection 51820/UDP, *Host* = IP WAN actuelle, *Allowed IPs* `192.168.1.0/24`. Dans l'appli WireGuard, « Données reçues » doit augmenter. |
| Le Pi chauffe (> 80 °C) | ventilateur / radiateur ; `vcgencmd get_throttled` doit répondre `0x0`. |
