# PixoBordj Proxmox — le home lab complet sur un vrai PC

Un PC de bureau transformé en serveur : **Proxmox** découpe la machine en plusieurs serveurs isolés
(une passerelle exposée à Internet, Jellyfin avec accélération graphique, une VM pour tous les services Docker),
avec sauvegardes automatiques et pare-feu.

> Version illustrée : [docs/proxmox.html](../docs/proxmox.html).
> Version légère sur Raspberry Pi : [raspberry/README.md](../raspberry/README.md).

## Sommaire

0. [Ce que tu obtiens](#ce-que-tu-obtiens)
1. [Matériel et vérification de la connexion](#1-matériel-et-vérification-de-la-connexion)
2. [Nom de domaine](#2-nom-de-domaine)
3. [Redirections de ports sur la box](#3-redirections-de-ports-sur-la-box)
4. [Installer Proxmox](#4-installer-proxmox)
5. [Disques et sauvegardes](#5-disques-et-sauvegardes)
6. [VM 100 — passerelle](#6-vm-100--passerelle)
7. [LXC 101 — Jellyfin](#7-lxc-101--jellyfin)
8. [VM 102 — docker](#8-vm-102--docker)
9. [Les services Docker](#9-les-services-docker)
10. [Pare-feu Proxmox](#10-pare-feu-proxmox)
11. [Écran du serveur](#11-écran-du-serveur)
12. [Partage de fichiers public (optionnel)](#12-partage-de-fichiers-public-optionnel)
13. [Au quotidien](#13-au-quotidien)
14. [Dépannage](#14-dépannage)

## Ce que tu obtiens

```
                 Internet
                    │  ports 80, 443 (TCP) et 51820 (UDP) seulement
                    ▼
              ┌──────────┐
              │   Box    │ 192.168.1.1
              └────┬─────┘
                   │ réseau maison 192.168.1.0/24 (pont vmbr0)
 ┌─────────────────┼───────────────────────────────────────────┐
 │ Proxmox         │ 192.168.1.10 (interface web :8006)         │
 │                 ▼                                            │
 │  VM 100 "gateway"  192.168.1.20   1 Go                       │
 │    Caddy (HTTPS) · CrowdSec · WireGuard (wg-easy) · DDNS     │
 │        │ famille → films.mondomaine.fr                       │
 │        ▼                                                     │
 │  LXC 101 "jellyfin" 192.168.1.21  3 Go   iGPU Intel          │
 │        ✖ ne peut pas joindre le reste de la maison           │
 │                                                              │
 │  VM 102 "docker"    192.168.1.30  9 Go   DAC USB             │
 │    AdGuard, Homepage, Vaultwarden, AFFiNE, Invidious,        │
 │    AirPlay, FileBrowser, Kopia, Prières, Dockge…             │
 │        ↑ maison + VPN uniquement                             │
 └──────────────────────────────────────────────────────────────┘
   Disques : HDD 500 Go = Proxmox + VM + /mnt/backup (sauvegardes Kopia)
             HDD 1 To   = /mnt/data : médias + drive + sauvegardes Proxmox
   Chaque disque garde la sauvegarde de l'autre : une panne ne fait pas tout perdre.
```

| Qui | Comment | Accès |
|---|---|---|
| Famille | appli Jellyfin → `https://films.mondomaine.fr` | Jellyfin uniquement |
| Toi en voyage | appli WireGuard (QR code) | tout, comme à la maison |
| Toi à la maison | réseau local | tout |

| Service | Où | Rôle |
|---|---|---|
| Jellyfin | LXC 101 · `:8096` · `films.mondomaine.fr` | films et séries, transcodage Intel Quick Sync |
| Caddy + CrowdSec | VM 100 | HTTPS automatique, blocage des attaquants |
| WireGuard (wg-easy) | VM 100 · `:51821` | VPN, profils par QR code |
| AdGuard Home | VM 102 · `:8082` | bloqueur de pubs |
| Homepage | VM 102 · `:3001` | tableau de bord (écran du serveur) |
| Vaultwarden | `vault.mondomaine.fr` | gestionnaire de mots de passe (maison + VPN) |
| AFFiNE | VM 102 · `:3010` | notes et documents |
| Invidious + Pinchflat | VM 102 · `:3002` · `:8945` | YouTube sans pub, playlists en local |
| AirPlay | « Salon » | musique de l'iPhone sur les enceintes |
| FileBrowser | VM 102 · `:8083` | fichiers, liens de partage |
| Kopia | VM 102 · `:51515` | sauvegardes chiffrées |
| Prières | VM 102 · `:8090` | horaires de prière |
| Dockge | VM 102 · `:5001` | gérer les stacks depuis le navigateur |

**Adresses à adapter** (remplace-les partout si besoin) :

| Élément | Valeur utilisée ici |
|---|---|
| Box | 192.168.1.1 (Bbox : **192.168.1.254**, à changer aussi dans `proxmox/firewall/101.fw`) |
| Proxmox | 192.168.1.10 |
| Passerelle (VM 100) | 192.168.1.20 |
| Jellyfin (LXC 101) | 192.168.1.21 |
| Docker (VM 102) | 192.168.1.30 |
| Domaine | mondomaine.fr |
| DuckDNS | pixobordj.duckdns.org |

Réserve ces IP dans la box (ou mets-les hors de la plage DHCP).

---

## 1. Matériel et vérification de la connexion

Configuration de référence : **Intel i5-7500, 16 Go de RAM, un disque de 500 Go et un de 1 To**.
Un processeur Intel avec graphique intégré (Quick Sync) permet à Jellyfin de convertir les vidéos sans effort.

| Élément | Rôle |
|---|---|
| Processeur Intel 6ᵉ génération ou plus, avec iGPU | virtualisation + transcodage Quick Sync |
| 16 Go de RAM | 1 Go passerelle + 3 Go Jellyfin + 9 Go docker + Proxmox |
| Disque 1 (500 Go) | Proxmox, disques des VM, sauvegardes Kopia |
| Disque 2 (1 To) | médias, drive, sauvegardes Proxmox |
| Câble Ethernet | indispensable |
| Clé USB 8 Go | installation de Proxmox |

**Vérifier le CGNAT** (sans IP publique à toi, rien ne sera accessible depuis Internet) :
1. Dans l'interface de la box, note l'**IP WAN**.
2. Sur un appareil de la maison, ouvre `https://ifconfig.me`.
3. **Même IP** → c'est bon. **IP différente** ou IP WAN en `100.64.x.x` → CGNAT :
   demande une IPv4 publique (« full stack ») à ton opérateur.

## 2. Nom de domaine

La famille accède à Jellyfin par une adresse HTTPS (`films.mondomaine.fr`). Il faut donc un nom qui suive ton IP publique.

1. Crée un compte sur **duckdns.org** → sous-domaine `pixobordj` → note le **token**.
2. Achète un domaine (≈ 10 €/an, chez OVH, Gandi, Cloudflare…).
3. Dans sa zone DNS, crée ces enregistrements **CNAME** :
   - `films` → `pixobordj.duckdns.org.`
   - `vault` → `pixobordj.duckdns.org.`
   - `vpn` → `pixobordj.duckdns.org.`
   - (`partage` → idem, si tu actives le partage public)

DuckDNS suit ton IP (mise à jour par la passerelle) ; ton domaine pointe vers DuckDNS.
Sans domaine, `pixobordj.duckdns.org` seul suffit pour Jellyfin.

> **Sans aucun service extérieur ?** C'est possible, comme sur la version Raspberry Pi : ne lance pas
> `ddns-updater`, mets l'IP WAN de la box comme *Host* dans wg-easy, et accède à tout par le VPN.
> En contrepartie, la famille n'a plus d'adresse publique pour Jellyfin (il lui faut aussi le VPN).

## 3. Redirections de ports sur la box

Toutes vers **192.168.1.20** (la passerelle) :

| Port | Protocole | Rôle |
|---|---|---|
| 80 | TCP | certificats HTTPS + redirection |
| 443 | TCP (+ UDP si possible) | HTTPS (Jellyfin…) |
| 51820 | UDP | WireGuard |

Rien d'autre. Désactive l'UPnP de la box si possible.

## 4. Installer Proxmox

1. Télécharge l'ISO **Proxmox VE** (proxmox.com) → clé USB avec **Balena Etcher** ou **Rufus**.
2. BIOS : active **VT-x / VT-d** (virtualisation), démarre sur la clé.
3. Installe sur le **disque de 500 Go** (partitions par défaut). IP fixe `192.168.1.10/24`,
   passerelle et DNS = l'IP de la box.
4. Depuis un PC : `https://192.168.1.10:8006` (utilisateur `root`). L'alerte de certificat est normale.
5. **Dépôts gratuits** : Nœud → *Updates* → *Repositories* : désactive **enterprise** et
   **ceph enterprise**, ajoute **No-Subscription**. Puis *Updates* → *Refresh* → *Upgrade*.
   (Le message « No valid subscription » à la connexion est normal.)

## 5. Disques et sauvegardes

Dans le shell Proxmox (Nœud → *Shell*).

**Disque de 1 To (données)** :

```bash
lsblk                                   # repère le disque de 1 To, ex. /dev/sdb
# ⚠ EFFACE le disque : vérifie bien la lettre (pas celui où est Proxmox !)
sgdisk -Z /dev/sdb && sgdisk -n1:0:0 /dev/sdb && mkfs.ext4 -L data /dev/sdb1
mkdir -p /mnt/data
echo 'LABEL=data /mnt/data ext4 defaults,nofail 0 2' >> /etc/fstab
mount -a
```

**Espace des sauvegardes Kopia, sur le disque de 500 Go** : un volume « fin » dans `local-lvm`,
qui n'occupe que la place réellement utilisée (150 Go maximum).

```bash
lvcreate -V 150G -T pve/data -n kopia
mkfs.ext4 -L backup /dev/pve/kopia
mkdir -p /mnt/backup
echo 'LABEL=backup /mnt/backup ext4 defaults,nofail 0 2' >> /etc/fstab
mount -a
lvs pve     # colonne Data% de "data" : doit rester sous 90 %
```

**Dossiers** :

```bash
mkdir -p /mnt/data/media/{films,series,musique} /mnt/data/drive /mnt/data/backup-pve /mnt/backup/kopia
chown -R 1000:1000 /mnt/data/media /mnt/data/drive /mnt/backup/kopia   # utilisateur de la VM docker
chmod -R a+rX /mnt/data/media                      # lisible par le LXC Jellyfin
chmod 700 /mnt/data/backup-pve                     # sauvegardes Proxmox : hôte seulement
```

**Partage vers la VM docker (virtiofs)** : *Datacenter* → *Directory Mappings* → *Add* :
- ID `media`, chemin `/mnt/data/media`
- ID `drive`, chemin `/mnt/data/drive`
- ID `backup`, chemin `/mnt/backup`

(On ne partage pas `/mnt/data` en entier : la VM docker ne doit pas voir les sauvegardes Proxmox.)

**Sauvegardes Proxmox** : *Datacenter* → *Storage* → *Add* → *Directory* :
ID `backup-pve`, dossier `/mnt/data/backup-pve`, contenu **VZDump backup file**.
Puis *Datacenter* → *Backup* → *Add* : toutes les VM/LXC, **chaque dimanche à 2 h**,
mode **Snapshot**, compression **ZSTD**, *Keep Last* **2**.
Les films et le drive ne sont pas inclus (hors des disques des VM) : 20 à 40 Go environ.

## 6. VM 100 — passerelle

La seule machine exposée à Internet : Caddy (HTTPS), CrowdSec (bannit les attaquants), WireGuard et DDNS.

1. *local* → *ISO Images* → *Download from URL* : ISO **Debian 13 (netinst)**.
2. *Create VM* : ID **100**, nom `gateway`, disque **16 Go**, **1 cœur**, **1024 Mo**,
   réseau `vmbr0` avec **Firewall coché**. Options → *Start at boot* : oui, ordre **1**.
3. Installe Debian : IP fixe `192.168.1.20`, pas de bureau, coche seulement
   **serveur SSH** et **utilitaires usuels**. Crée ton utilisateur.
4. Depuis la racine du projet sur ton PC : `scp -r gateway toi@192.168.1.20:`, puis :

```bash
ssh toi@192.168.1.20
su -                       # Debian : passe root (ou installe sudo)
cd /home/toi/gateway
nano Caddyfile             # remplace mondomaine.fr et l'e-mail
chmod +x install-gateway.sh && ./install-gateway.sh
nano /opt/gateway/ddns/config.json          # domaine + token DuckDNS
cd /opt/gateway && docker compose restart ddns-updater
```

5. **WireGuard** : `http://192.168.1.20:51821` → assistant (*Host* `vpn.mondomaine.fr`, *Port* `51820`).
   *Admin* → *Config* : **DNS** `192.168.1.30` (AdGuard), **Allowed IPs** `192.168.1.0/24`.
   *New client* → QR code → appli **WireGuard** → scanner.
   Test : coupe le Wi-Fi, active le VPN en 4G, ouvre `http://192.168.1.30:3001`.

**Vérifier CrowdSec** : `cscli metrics` (lignes caddy lues) et `cscli decisions list` (IP bannies).

## 7. LXC 101 — Jellyfin

Un conteneur léger et **isolé** : même piraté, il ne peut rien joindre dans la maison.

1. *local* → *CT Templates* → *Templates* → **debian-13-standard**.
2. *Create CT* : ID **101**, nom `jellyfin`, **Unprivileged** coché, disque **16 Go**, **2 cœurs**,
   **3072 Mo**, réseau `vmbr0`, IP `192.168.1.21/24`, passerelle = la box, **Firewall coché**.
   Options → *Start at boot* : ordre **2**.
3. **Médias** (shell Proxmox) :
   ```bash
   pct set 101 -mp0 /mnt/data/media,mp=/media,ro=1
   ```
4. **GPU** : LXC 101 → *Resources* → *Add* → *Device Passthrough* : chemin `/dev/dri/renderD128`,
   **GID in CT** = GID du groupe `render` dans le LXC (démarre-le, `pct enter 101`,
   `getent group render` → ex. `993`). Redémarre le LXC.
5. Installe Jellyfin (depuis la racine du projet copiée sur l'hôte) :
   ```bash
   pct push 101 jellyfin-lxc/install-jellyfin.sh /root/install-jellyfin.sh
   pct enter 101
   bash /root/install-jellyfin.sh
   ```
6. `http://192.168.1.21:8096` → assistant → **un compte par personne** (mot de passe solide).
   Médiathèques : `/media/films`, `/media/series`, `/media/musique`.
7. Réglages importants :
   - *Réseau* → **Proxys connus** : `192.168.1.20` (vraies IP derrière Caddy) ;
   - *Réseau* → **URL publique** : `https://films.mondomaine.fr` ;
   - *Lecture* → *Transcodage* : **Intel QuickSync (QSV)**, cocher H264, HEVC, HEVC 10bit, VP9
     (pas AV1). Décocher « Intel Low-Power encoder » en cas d'erreurs ;
   - par utilisateur → *Verrouillage après X tentatives* : 5.
8. **Famille** : appli Jellyfin (iPhone, Android, Samsung, LG, Apple TV…) → serveur
   `https://films.mondomaine.fr` → leur identifiant.

Ranger les séries : voir l'astuce « Ranger une série » du [guide Raspberry Pi](../raspberry/README.md#7-jellyfin--films-et-séries).

## 8. VM 102 — docker

1. ISO **Ubuntu Server 24.04 LTS**.
2. *Create VM* : ID **102**, nom `docker`, disque **64 Go** (sur `local-lvm`),
   **4 cœurs** (type `host`), **9216 Mo** (Ballooning min. 4096), réseau `vmbr0`, **Firewall coché**.
   Ordre de démarrage **3**.
3. Installe Ubuntu : IP fixe `192.168.1.30`, coche **OpenSSH**.
4. **Disques partagés** : VM 102 → *Hardware* → *Add* → *Virtiofs* → mapping `media`,
   puis `drive`, puis `backup`. Redémarre la VM, puis dans la VM :
   ```bash
   sudo mkdir -p /srv/media /srv/drive /mnt/backup
   echo 'media  /srv/media  virtiofs defaults,nofail 0 0' | sudo tee -a /etc/fstab
   echo 'drive  /srv/drive  virtiofs defaults,nofail 0 0' | sudo tee -a /etc/fstab
   echo 'backup /mnt/backup virtiofs defaults,nofail 0 0' | sudo tee -a /etc/fstab
   sudo mount -a && ls /srv/media /mnt/backup   # → films musique series · kopia
   ```
5. **DAC USB des enceintes** : branche-le, VM 102 → *Hardware* → *Add* → *USB Device*
   → **Use USB Vendor/Device ID** → choisis le DAC.

## 9. Les services Docker

Tout est détaillé dans [stacks/README.md](../stacks/README.md). En résumé, dans la VM 102 :

```bash
curl -fsSL https://get.docker.com | sudo sh && sudo usermod -aG docker $USER   # puis reconnecte-toi
# libérer le port 53 pour AdGuard
sudo sed -i 's/#\?DNSStubListener=.*/DNSStubListener=no/' /etc/systemd/resolved.conf
sudo ln -sf /run/systemd/resolve/resolv.conf /etc/resolv.conf
sudo systemctl restart systemd-resolved
# installer les stacks (copie le contenu de stacks/ dans /opt/stacks)
sudo mkdir -p /opt/stacks && sudo chown $USER: /opt/stacks
cd /opt/stacks && chmod +x pixobordj.sh
cp global.env.example global.env && nano global.env   # remplis tout
./pixobordj.sh setup && ./pixobordj.sh up && ./pixobordj.sh ps
```

`global.env` contient **toutes** les variables (mots de passe, chemins, prières…) ;
`pixobordj.sh` gère toutes les stacks d'un coup. Puis, une fois :

- **AdGuard** (`http://192.168.1.30:3000` → assistant, puis `:8082`) : *Filtres* → *Réécritures DNS*
  `*.mondomaine.fr` → `192.168.1.20`. Règle le DNS `192.168.1.30` dans le DHCP de la box si elle le
  permet, sinon appareil par appareil (la Bbox ne le permet pas : voir le
  [chapitre AdGuard du guide Pi](../raspberry/README.md#6-adguard-home--bloquer-les-pubs), mêmes pièges IPv6 et DNS sécurisé).
- **Vaultwarden** : crée les comptes, puis `VAULTWARDEN_SIGNUPS=false` et `./pixobordj.sh up vaultwarden`.
- **Musique** : `aplay -l` → `AUDIO_DEVICE=hw:1` → `./pixobordj.sh up audio` → « Salon » dans AirPlay.
  YouTube sans pub : appli **Yattee** → instance `http://192.168.1.30:3002`.
- **Prières** : section *Prières* de `global.env`. Pour coller aux horaires de ta mosquée :
  [chapitre Prières du guide Pi](../raspberry/README.md#9-prières--coller-à-sa-mosquée) (mêmes variables).
- **Kopia** : note `KOPIA_REPO_PASSWORD` dans Vaultwarden **et** sur papier (sans lui, les sauvegardes sont illisibles).

## 10. Pare-feu Proxmox

```bash
scp proxmox/firewall/*.fw root@192.168.1.10:/etc/pve/firewall/     # depuis la racine du projet
```

| Fichier | Effet |
|---|---|
| `cluster.fw` | active le pare-feu (l'hôte Proxmox reste accessible) |
| `100.fw` | passerelle : 80/443/51820 ouverts, administration depuis la maison seulement |
| `101.fw` | Jellyfin : joignable par la passerelle et la maison, **ne peut rien joindre dans la maison** |
| `102.fw` | docker : maison + VPN ; Vaultwarden uniquement via la passerelle |

Vérifie que **Firewall** est coché sur la carte réseau de chaque VM/LXC (*Hardware* / *Network* → *Edit*).

**Test d'isolation** : depuis le LXC 101, `curl -m 3 http://192.168.1.30:3001` doit **échouer**,
et `curl -m 3 https://jellyfin.org` réussir.

## 11. Écran du serveur

Branche un écran sur la carte mère :

```bash
scp -r proxmox/hote root@192.168.1.10:/root/       # depuis ton PC
# sur l'hôte Proxmox :
bash /root/hote/install-glances.sh     # métriques matérielles + jeton API Proxmox
bash /root/hote/install-kiosk.sh       # affichage plein écran au démarrage
```

1. `install-glances.sh` affiche le **secret du jeton Proxmox** : copie-le dans `global.env`
   (`PVE_TOKEN_SECRET`), avec le nom du nœud (`PVE_NODE`).
2. Jellyfin → *Tableau de bord* → *Clés API* → **+** → `JELLYFIN_API_KEY`.
3. `ADGUARD_USER` / `ADGUARD_PASSWORD`, puis sur la VM docker : `./pixobordj.sh up infra`.

| Zone (`http://192.168.1.30:3001/#tableau`) | Contenu |
|---|---|
| Bandeau | date et heure, CPU / RAM / température / uptime, météo |
| Prières | prochaine prière + compte à rebours, horaires du jour |
| Serveur | graphiques CPU, mémoire, température, réseau |
| Stockage | disque système, disque de données, espace Kopia |
| Machines | Proxmox (VM/LXC actives), passerelle, Jellyfin, VM docker |
| Activité | Jellyfin (qui regarde quoi), AdGuard (pubs bloquées), Kopia (dernières sauvegardes) |

- **Thème** : `stacks/infra/homepage/config/custom.css` (variables `--lg-*` en haut du fichier), aux couleurs du logo.
  Le logo et le favicon sont dans `stacks/infra/homepage/images/` (servis par Homepage sous `/images/`).
- **Mascotte et personnage** : `config/custom.js` les place dans le bandeau du haut. Ils suivent l'état Docker des
  services (tout va bien, un service en panne, tout arrêté, la nuit). Leurs images sont une copie d'`animation/`
  dans `images/sprites/` : si tu modifies les sprites, recopie-les.
- **Zoom** : choisi selon la résolution (1920×1080 → 125 %, 1366×768 → 90 %) ;
  pour forcer : `bash /root/hote/install-kiosk.sh "" 1.1`.
- **Écran** : éteint de 23 h à 7 h ; à la main `ecran off` / `ecran on`.
  Page des prières seule : `bash /root/hote/install-kiosk.sh http://192.168.1.30:8090`.

## 12. Partage de fichiers public (optionnel)

Dans `/etc/caddy/Caddyfile` de la passerelle, décommente le bloc `partage.mondomaine.fr`, puis
`systemctl reload caddy`. Les liens de partage FileBrowser (mot de passe + expiration) deviennent
accessibles depuis Internet ; la connexion à FileBrowser reste réservée à la maison et au VPN.

## 13. Au quotidien

| Quoi | Comment |
|---|---|
| Proxmox | Nœud → *Updates* → *Upgrade* (1×/mois) |
| Passerelle / Jellyfin | mises à jour de sécurité automatiques (unattended-upgrades) |
| Jellyfin (nouvelle version) | `pct enter 101` → `apt update && apt upgrade` |
| wg-easy / ddns | `cd /opt/gateway && docker compose pull && docker compose up -d` |
| Stacks docker | `./pixobordj.sh update` (ou `update <stack>`) |
| Avant une grosse mise à jour | VM/LXC → *Snapshots* → *Take Snapshot* |
| Restaurer une VM | stockage `backup-pve` → *Backups* → *Restore* |

**Ordre de démarrage** : passerelle (1) → Jellyfin (2) → docker (3).

| Ce qui est sauvegardé | Par | Où |
|---|---|---|
| VM 100, LXC 101, VM 102 entières | Proxmox (chaque dimanche, 2 gardées) | disque 1 To, `/mnt/data/backup-pve` |
| Drive + AFFiNE + configs des stacks | Kopia (chaque semaine, 4 hebdo + 3 mensuelles) | disque 500 Go, `/mnt/backup/kopia` |
| Films / séries | non (trop gros, récupérables) | — |

Idéalement, ajoute une copie hors de la maison (disque chez un proche, ou Kopia → Backblaze B2).

## 14. Dépannage

| Symptôme | Cause et solution |
|---|---|
| « No valid subscription » à la connexion | normal avec les dépôts gratuits : clique *OK*. |
| VM : « KVM virtualisation configured, but not available » | VT-x désactivé dans le BIOS. |
| Pas de `/dev/dri` dans le LXC 101 / Jellyfin ne transcode pas en QSV | *Device Passthrough* absent ou **GID** différent de `getent group render` dans le LXC ; redémarre le LXC. |
| `/srv/media` vide dans la VM 102 | mapping virtiofs absent ou VM non redémarrée après l'ajout ; `sudo mount -a`. |
| AdGuard ne démarre pas : port 53 occupé | `systemd-resolved` occupe le port : étape 9 (DNSStubListener=no). |
| Caddy n'obtient pas de certificat | ports 80/443 non redirigés vers 192.168.1.20, CNAME absent, ou CGNAT (étape 1). `journalctl -u caddy -f`. |
| Jellyfin voit toutes les connexions venir de 192.168.1.20 | *Proxys connus* non renseigné (étape 7). |
| wg-easy : `Module ip_tables not found` | noyau sans iptables « legacy » : applique le même bloc `entrypoint` que dans `raspberry/compose.yaml` (bascule sur iptables-nft). |
| VPN connecté mais rien ne s'ouvre | redirection 51820/UDP, *Host* correct, *Allowed IPs* `192.168.1.0/24`, règles `102.fw`. |
| Une VM ne démarre plus après une mise à jour | *Snapshots* → revenir au snapshot, ou restaurer depuis `backup-pve`. |
| Disque `local-lvm` presque plein | `lvs pve` : si Data% > 90 %, réduis le volume Kopia ou fais le ménage dans les sauvegardes. |
