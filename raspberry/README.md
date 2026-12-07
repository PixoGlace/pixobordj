# PixoBordj Pi — un home lab complet sur Raspberry Pi 4

Films et séries pour toute la maison, pubs bloquées, tableau de bord sur un écran, accès depuis
l'extérieur par VPN… le tout sur un **Raspberry Pi 4 (8 Go)**, dans Docker, **sans service extérieur
ni abonnement**.

> Même guide en page web : [docs/raspberry.html](../docs/raspberry.html) (parcours) et
> [docs/reference.html](../docs/reference.html) (référence). Garder ce fichier et ces pages synchronisés.
> Version PC avec Proxmox : [proxmox/README.md](../proxmox/README.md). Un deuxième Pi ou un PC :
> [repartition/README.md](../repartition/README.md). Comparatif des deux : [README principal](../README.md).

![Tableau de bord PixoBordj](../docs/static/assets/tableau.webp)

Niveau : débutant, chaque notion est expliquée (encadrés **Comprendre**). Durée : une après-midi, en 11 étapes.
Prérequis pour un usage au quotidien : [README principal](../README.md#prérequis-pour-la-production).

## Sommaire

**Parcours**

0. [Ce que tu vas construire](#0-ce-que-tu-vas-construire)
1. [Matériel](#1-matériel)
2. [Installer le système](#2-installer-le-système)
3. [Préparer le Pi](#3-préparer-le-pi)
4. [Disque des médias](#4-disque-des-médias)
5. [Installer PixoBordj](#5-installer-pixobordj)
6. [AdGuard Home](#6-adguard-home)
7. [Jellyfin](#7-jellyfin)
8. [FileBrowser](#8-filebrowser)
9. [Tableau de bord](#9-tableau-de-bord)
10. [VPN WireGuard](#10-vpn-wireguard)
11. [Écran branché sur le Pi](#11-écran-branché-sur-le-pi)

**Référence**

- [Au quotidien](#au-quotidien) · [Variables .env](#variables-env) · [AdGuard](#adguard--bloquer-les-pubs-dun-site-précis)
  · [Jellyfin](#jellyfin--formats-et-rangement) · [Copier des fichiers](#copier-des-fichiers)
  · [Tableau de bord](#tableau-de-bord--les-cadres) · [VPN](#vpn--détails) · [Écran](#écran--détails)
  · [Option : prières](#option--prières) · [Dépannage](#dépannage)

---

## 0. Ce que tu vas construire

| Service | Adresse | Rôle |
|---|---|---|
| Jellyfin | http://192.168.1.87:8096 | films, séries, animés, musique (télé, téléphone, PC) |
| AdGuard Home | http://192.168.1.87:8082 | bloqueur de pubs et de pisteurs pour tout l'appareil |
| FileBrowser | http://192.168.1.87:8083 | déposer / ranger des films depuis un navigateur |
| Tableau de bord | http://192.168.1.87:3001 | calendrier, météo, santé du Pi, conteneurs, VPN, AdGuard, Jellyfin |
| VPN WireGuard | http://192.168.1.87:51821 | profils VPN (QR codes) pour l'accès depuis l'extérieur |

Ressources : environ **1,2 Go de RAM sur 8** et un CPU presque au repos.

**Les règles du jeu :**
- **Aucun service extérieur** (pas de DuckDNS, pas de compte en ligne). Seule exception : la météo du tableau (Open-Meteo, sans compte ni clé).
- **Un seul port ouvert sur la box** : 51820/UDP pour le VPN. Rien d'autre n'est visible depuis Internet.
- **La box n'est pas modifiée** (DHCP intact) : si le Pi est éteint, Internet marche toujours pour tout le monde.
- **Moindre privilège** : le tableau lit Docker en lecture seule via un proxy, sans droits ni port exposé.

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
 │ Raspberry Pi 4 — 192.168.1.87 — Docker (stack « pixobordj-pi ») │
 │                                                               │
 │  adguardhome :53 :8082   jellyfin :8096                       │
 │  filebrowser :8083       tableau  :3001    wg-easy :51820/udp │
 │                                                    :51821     │
 │  socket-proxy (lecture seule de Docker, pour le tableau)      │
 │                                                               │
 │  SSD/SD : système + /opt/pixobordj   Disque USB : /mnt/data   │
 └───────────────────────────────────────────────────────────────┘
```

```
pixobordj/
├── raspberry/                ← tout ce qui tourne sur le Pi
│   ├── compose.yaml          les services (prieres seulement avec son profil)
│   ├── .env.example          réglages (copier en .env)
│   └── tableau/              tableau de bord (FastAPI + une page HTML) et terminal.py (écran en mode terminal)
├── animation/                mascotte et personnage animés de l'écran en mode terminal
├── stacks/prieres/           application des prières, optionnelle (partagée avec la version Proxmox)
├── proxmox/hote/             install-kiosk.sh + ecran.sh (écran plein écran : terminal ou navigateur)
└── docs/                     pages web du guide
```

**Ce que tu vas apprendre :** piloter un serveur à distance (SSH, adresse fixe), Docker et Compose,
le réseau de la maison (DHCP, DNS, ports, redirection de la box), un VPN.

**Où vit chaque réglage** — comme un schéma réseau, mais pour la configuration : chaque niveau contient le suivant.

```
Box 192.168.1.254                          donne les adresses (DHCP) ; réserve celle du Pi, ouvre 51820/UDP seulement
└── Raspberry Pi « pixobordj-pi »          192.168.1.87 · Raspberry Pi OS Lite, piloté en SSH        (étapes 2-3)
    ├── /mnt/data/media                    disque USB : films, series, animes, musique              (étape 4)
    ├── /opt/pixobordj/raspberry           le projet : tout ce qui compte, à sauvegarder             (étape 5)
    │   ├── .env                           TES réglages : PI_HOST, MEDIA_PATH, COMPOSE_PROFILES, mots de passe
    │   └── compose.yaml                   la recette : services, ports, dossiers (on n'y touche pas)
    │       ├── adguardhome  :53 :8082     DNS de la maison, réglages dans adguard/                  (étape 6)
    │       ├── jellyfin     :8096         lit /mnt/data/media                                       (étape 7)
    │       ├── filebrowser  :8083         écrit dans /mnt/data/media ; réglages filebrowser.yaml    (étape 8)
    │       ├── tableau      :3001         + socket-proxy : lit Docker en lecture seule              (étape 9)
    │       └── wg-easy      :51820/udp    VPN, clés dans wireguard/, seul service vu d'Internet     (étape 10)
    └── kiosk (systemd)                    affiche http://localhost:3001 sur l'écran HDMI            (étape 11)
```

Les adresses de ce guide : box **192.168.1.254**, Pi **192.168.1.87**, utilisateur **pixobordj**.
Remplace-les par les tiennes si elles diffèrent (sur le [site](../docs/raspberry.html), un formulaire le fait pour toute la page).

---

## 1. Matériel

Un Pi 4 suffit largement, à condition de bien l'alimenter et de le garder au frais.

> **Comprendre.** Un serveur tourne jour et nuit : une alimentation trop faible fait ralentir le Pi et peut abîmer la carte SD, la chaleur le fait freiner. Le câble Ethernet donne un débit stable, indispensable pour envoyer un film à la télé ; le Wi-Fi reste pour les appareils qui bougent.

| Élément | Pourquoi |
|---|---|
| Raspberry Pi 4, 8 Go | 4 Go fonctionne, 8 Go laisse de la marge. |
| Alimentation officielle 5 V / 3 A | Une alimentation faible provoque des plantages aléatoires. |
| Boîtier ventilé ou radiateur | Le Pi 4 ralentit au-delà de 80 °C. |
| SSD USB 3 pour le système | Plus rapide qu'une carte SD, et ne s'use pas. |
| Disque USB 3 pour les médias | Sur un port **bleu**. Ici 1 To. |
| Câble Ethernet | Indispensable pour Jellyfin et le VPN. |
| Hub USB alimenté | Seulement pour SSD + disque 2,5" : le Pi ne fournit pas assez de courant pour deux disques. |

## 2. Installer le système

Raspberry Pi OS Lite, SSH activé, IP fixe. À la fin, le Pi se pilote en SSH depuis le PC.

> **Comprendre.** **Lite** veut dire sans bureau : le Pi n'a ni écran ni souris, on le pilote depuis le PC par **SSH**, un terminal à distance chiffré. La box donne les adresses (**DHCP**) ; un **bail fixe** lui demande de toujours donner la même au Pi, sinon tes appareils perdraient sa trace.

![Schéma : le PC prépare la carte, le Pi démarre sur la box qui lui réserve son IP, puis le PC s'y connecte en SSH](../docs/static/assets/schemas/systeme.svg)

1. **Installer Raspberry Pi OS Lite** sur la carte avec [Raspberry Pi Imager](https://www.raspberrypi.com/software/)
   (Windows, macOS ou Linux), carte SD ou SSD branché au PC. Imager avance en onglets, de gauche à droite :

   1. **Device** : *Raspberry Pi 4*, puis *Next*.

      <img src="../docs/static/assets/imager/1-device.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 1">

   2. **OS** : ouvre *Raspberry Pi OS (other)* (celui du haut a un bureau, inutile ici).

      <img src="../docs/static/assets/imager/2-os.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 2">

   3. Choisis *Raspberry Pi OS Lite (64-bit)* : sans bureau, plus léger.

      <img src="../docs/static/assets/imager/3-os-lite.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 3">

   4. **Storage** : ta carte SD ou ton SSD ; garde *Exclude system drives* coché.

      <img src="../docs/static/assets/imager/4-storage.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 4">

   5. **Customisation · Hostname** : `pixobordj-pi`.

      <img src="../docs/static/assets/imager/5-hostname.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 5">

   6. **Localisation** : Paris, `Europe/Paris`, clavier `fr`.

      <img src="../docs/static/assets/imager/6-localisation.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 6">

   7. **User** : `pixobordj` et un mot de passe solide (il servira pour SSH et `sudo`).

      <img src="../docs/static/assets/imager/7-user.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 7">

   8. **Remote access** : *Enable SSH*, *Use password authentication*. Wi-Fi vide, Raspberry Pi Connect désactivé.

      <img src="../docs/static/assets/imager/8-ssh.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 8">

   9. **Writing** : relis le résumé, *Write*, puis *I understand, erase and write* (la carte est effacée).

      <img src="../docs/static/assets/imager/9-write.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 9">

   10. **Done** : écriture vérifiée, *Finish* (5 à 10 minutes).

      <img src="../docs/static/assets/imager/10-done.svg" width="480" alt="Illustration de Raspberry Pi Imager, étape 10">

   > Illustrations redessinées d'après la documentation officielle d'Imager, pas des captures : selon ta
   > version, l'interface peut différer un peu ou être en français. Les réglages restent les mêmes.

   | Réglage | Valeur |
   |---|---|
   | Hostname | `pixobordj-pi` |
   | Localisation | `Europe/Paris` / clavier `fr` |
   | User | `pixobordj` + mot de passe |
   | Remote access | **Enable SSH**, authentification par mot de passe |

2. **Démarrer le Pi** en Ethernet sur la box. Le premier démarrage prend environ deux minutes.
3. **Fixer son IP** : dans la Bbox (`http://192.168.1.254`), bail DHCP statique `pixobordj-pi` → `192.168.1.87`.
   Redémarre le Pi pour qu'il la prenne.
4. **Se connecter**, depuis le PC :
   ```bash
   ssh pixobordj@192.168.1.87
   ```

**Résultat attendu :** l'invite `pixobordj@pixobordj-pi:~ $`.

<details><summary>Ça ne marche pas ?</summary>

- **Connection refused** : SSH non activé, reflasher en cochant l'option.
- **Timeout** : Pi pas encore démarré ou autre IP, voir la liste des appareils de la box.
- **Host key changed** après réinstallation : `ssh-keygen -R 192.168.1.87`.
</details>

## 3. Préparer le Pi

Mises à jour, Docker, fuseau horaire et mesure de la mémoire par conteneur. Un bloc à la fois.

> **Comprendre.** **Docker** range chaque service dans une boîte, un **conteneur**, avec tout ce dont il a besoin : on l'installe, le met à jour ou le supprime sans toucher au reste du système. Le groupe `docker` évite de taper `sudo` à chaque commande ; la ligne `cgroup_memory` demande à Linux de compter la mémoire de chaque conteneur.

1. **Mettre à jour** et activer les mises à jour de sécurité automatiques (`gdisk` sert à l'étape 4) :
   ```bash
   sudo apt update && sudo apt full-upgrade -y
   sudo apt install -y unattended-upgrades gdisk
   sudo dpkg-reconfigure -f noninteractive unattended-upgrades
   ```
2. **Installer Docker** et l'utiliser sans `sudo` :
   ```bash
   curl -fsSL https://get.docker.com | sudo sh
   sudo usermod -aG docker $USER
   ```
3. **Fuseau et cgroups.** Sans le fuseau, l'horloge est décalée. Sans `cgroup_memory` (coupé par défaut
   sur Raspberry Pi OS), le tableau n'affiche pas la RAM des conteneurs.
   ```bash
   sudo timedatectl set-timezone Europe/Paris
   grep -q cgroup_memory /boot/firmware/cmdline.txt || \
     sudo sed -i '1 s/$/ cgroup_enable=memory cgroup_memory=1/' /boot/firmware/cmdline.txt
   sudo reboot
   ```
4. **Vérifier** après reconnexion :
   ```bash
   docker run --rm hello-world
   date
   ```

**Résultat attendu :** `Hello from Docker!`, sans `sudo`, et l'heure en `CET` / `CEST`.

<details><summary>Ça ne marche pas ?</summary>

- **permission denied … docker.sock** : le groupe `docker` n'est pris qu'à la connexion suivante, `exit` puis reconnecte-toi.
- **Could not get lock** : `unattended-upgrades` tourne déjà, attends puis relance.
</details>

## 4. Disque des médias

Le disque USB devient `/mnt/data`, monté à chaque démarrage. Jellyfin le lit, FileBrowser y écrit.

> **Comprendre.** Un disque neuf est vide : on y crée une **partition**, on la formate en **ext4** (le format de Linux), puis on la **monte** : son contenu apparaît dans le dossier `/mnt/data`. `/etc/fstab` liste les montages à refaire à chaque démarrage ; `nofail` laisse démarrer le Pi même sans le disque.

![Schéma : disque USB, partition ext4 « data », montée sur /mnt/data, lue par Jellyfin et modifiée par FileBrowser](../docs/static/assets/schemas/disque.svg)

> ⚠ **Ces commandes effacent le disque.** Vérifie son nom avant de continuer, et surtout pas celui du système.

1. **Repérer le disque.** La taille aide : environ 931,5G pour 1 To. Les commandes suivantes supposent `/dev/sda`.
   ```bash
   lsblk
   ```
2. **Partitionner et formater** en ext4, avec l'étiquette `data` :
   ```bash
   sudo sgdisk -Z /dev/sda && sudo sgdisk -n1:0:0 /dev/sda
   sudo mkfs.ext4 -L data /dev/sda1
   ```
3. **Monter au démarrage.** `nofail` : si le disque est débranché, le Pi démarre quand même.
   ```bash
   sudo mkdir -p /mnt/data
   echo 'LABEL=data /mnt/data ext4 defaults,nofail 0 2' | sudo tee -a /etc/fstab
   sudo systemctl daemon-reload && sudo mount -a
   ```
4. **Créer les dossiers des médias**, à ton nom :
   ```bash
   sudo mkdir -p /mnt/data/media/{films,series,animes,musique}
   sudo chown -R $USER: /mnt/data/media
   df -h /mnt/data
   ```

**Résultat attendu :** `df` montre `/dev/sda1` monté sur `/mnt/data`, avec la taille du disque.

<details><summary>Ça ne marche pas ?</summary>

- **/mnt/data vide après un redémarrage** : vérifie la ligne avec `grep data /etc/fstab`, puis `sudo mount -a`.
- **Le disque se déconnecte tout seul** : pas assez de courant, voir le hub alimenté à l'étape 1.
</details>

## 5. Installer PixoBordj

On copie le projet sur le Pi, on remplit `.env`, et Docker lance tous les services d'un coup.

> **Comprendre.** `compose.yaml` est la recette : quels services, quels ports, quels dossiers. `.env` contient tes valeurs, que la recette lit. Un **port** est une porte sur une même adresse : `192.168.1.87:8096` mène à Jellyfin, `:8082` à AdGuard. `COMPOSE_PROFILES` choisit les services lancés sur cette machine.

1. **Copier le projet**, depuis le PC, dans le dossier qui contient `pixobordj/` :
   ```bash
   scp -r pixobordj pixobordj@192.168.1.87:
   ```
2. **Le ranger dans /opt** et créer le fichier de réglages, sur le Pi :
   ```bash
   sudo mv ~/pixobordj /opt/pixobordj && cd /opt/pixobordj/raspberry
   cp .env.example .env && nano .env
   ```

   | Variable | Valeur |
   |---|---|
   | `COMPOSE_PROFILES` | laisse la valeur de l'exemple : tous les services sur ce Pi |
   | `PUID` / `PGID` | ton utilisateur (commande `id`, en général 1000) |
   | `PI_HOST` | `192.168.1.87` |
   | `MEDIA_PATH` | `/mnt/data/media` |
   | `CITY`, `LAT`, `LON` | ta ville et ses coordonnées, pour la météo (clic droit dans une carte en ligne) |

   Les identifiants du tableau viendront aux étapes 9 et 10. Toutes les variables : [Variables .env](#variables-env).
3. **Lancer les services.** Les dossiers sont créés à ton nom avant, sinon Docker les crée en root et
   Jellyfin ou FileBrowser plantent. Le premier lancement prend quelques minutes.
   ```bash
   mkdir -p jellyfin/config jellyfin/cache filebrowser/data wireguard
   docker compose up -d --build
   docker compose ps
   ```

**Résultat attendu :** `adguardhome`, `filebrowser`, `jellyfin`, `socket-proxy`, `tableau` et `wg-easy` en `running`.

<details><summary>Ça ne marche pas ?</summary>

- **Jellyfin ou FileBrowser redémarre en boucle** : dossiers créés en root. `sudo chown -R $USER: jellyfin filebrowser` puis `docker compose up -d`.
- **Un service s'arrête** : `docker compose logs nom-du-service`.
</details>

## 6. AdGuard Home

AdGuard répond « rien » aux domaines de pub. On le configure, puis on le déclare comme DNS sur chaque
appareil à protéger : la box reste intacte.

> **Comprendre.** Le **DNS** est l'annuaire d'Internet : il traduit un nom (`doubleclick.net`) en adresse. Chaque pub commence par cette question ; AdGuard répond « nulle part » (`0.0.0.0`) et la pub ne se charge pas. On règle le DNS appareil par appareil pour ne pas toucher la box.

![Schéma : les appareils réglés interrogent AdGuard sur le Pi, qui répond 0.0.0.0 aux domaines publicitaires](../docs/static/assets/schemas/dns.svg)

1. **Lancer l'assistant** sur `http://192.168.1.87:3000` : langue, puis compte admin avec un mot de passe solide. Ensuite :
   - Interface web : **toutes les interfaces, port 80**.
   - Serveur DNS : **toutes les interfaces, port 53**.
   - Ignore les adresses affichées (`127.0.0.1`, `172.x.x.x`) : c'est le conteneur qui se voit de l'intérieur. Le Pi est en **192.168.1.87**.
   - Dernière étape, l'assistant propose de régler le routeur : **ne touche pas à la box**, on règle les appareils plus bas.

   <img src="../docs/static/assets/captures/adguard-1-interface.webp" width="480" alt="Assistant AdGuard : interface web, toutes les interfaces, port 80"> <img src="../docs/static/assets/captures/adguard-2-dns.webp" width="480" alt="Assistant AdGuard : serveur DNS, toutes les interfaces, port 53">

   *Captures de ce guide : une installation neuve avec les mêmes images Docker que le `compose.yaml` et les adresses du guide. Selon la version, un libellé peut changer ; les réglages restent les mêmes.*

   Ensuite, l'interface se trouve sur `http://192.168.1.87:8082`.
2. **Activer les listes** : *Filtres* → *Listes de blocage*. **AdGuard DNS filter** est déjà actif ; active aussi **AdAway Default Blocklist**, présente mais éteinte.

   <img src="../docs/static/assets/captures/adguard-3-listes.webp" width="480" alt="AdGuard : AdAway Default Blocklist et AdGuard DNS filter activées">
3. **Régler le DNS des appareils à protéger.** La Bbox ne permet pas de changer le DNS qu'elle distribue.

   | Appareil | Réglage |
   |---|---|
   | iPhone / iPad | Réglages → Wi-Fi → (i) → Configurer le DNS → Manuel → `192.168.1.87` |
   | Android | Wi-Fi → réseau → Modifier → IP statique → DNS 1 `192.168.1.87` |
   | Windows | Paramètres → Réseau → Modifier les options DNS → Manuel → IPv4 `192.168.1.87` |
   | Linux | `nmcli con mod "NOM" ipv4.dns 192.168.1.87 ipv4.ignore-auto-dns yes && nmcli con up "NOM"` |
   | Télé / console | Réglages réseau → DNS manuel `192.168.1.87` |

4. **Fermer les deux contournements.** L'IPv6 : la Bbox annonce aussi son DNS en IPv6, désactive l'IPv6
   dans la box (ou sur l'appareil). Le DNS sécurisé du navigateur : Chrome/Edge → Confidentialité →
   « Utiliser un DNS sécurisé » désactivé ; Firefox → « DNS via HTTPS » désactivé.
5. **Vérifier**, depuis un appareil réglé :
   ```bash
   nslookup doubleclick.net
   ```

   <img src="../docs/static/assets/captures/adguard-4-journal.webp" width="480" alt="Journal des requêtes AdGuard : doubleclick.net bloqué par le filtre">

**Résultat attendu :** la réponse `0.0.0.0`, et la requête bloquée dans le *Journal des requêtes* d'AdGuard.

<details><summary>Ça ne marche pas ?</summary>

- **Pas de 0.0.0.0** : l'appareil n'utilise pas le Pi. Reconnecte le Wi-Fi, puis vérifie l'IPv6 et le DNS sécurisé (sous-étape 4).
- **Le Pi est éteint** : seuls les appareils réglés perdent l'accès aux sites. Remets leur DNS en automatique.
</details>

Bloquer les pubs d'un site précis : [AdGuard](#adguard--bloquer-les-pubs-dun-site-précis).

## 7. Jellyfin

Le Netflix de la maison. Le Pi lit les vidéos sans peine, à condition de ne pas lui demander de les convertir.

> **Comprendre.** Si l'appareil sait lire le format du film, le Pi envoie le fichier tel quel : c'est la **lecture directe**, très légère. Sinon Jellyfin doit le **convertir** en direct (transcodage), un travail trop lourd pour le Pi : on garde des formats courants (vidéo H264, son AAC ou AC3, sous-titres SRT).

1. **Lancer l'assistant** sur `http://192.168.1.87:8096` : nom du serveur (`pixobordj-pi`), langue, compte admin.
2. **Ajouter les médiathèques.** Les chemins sont ceux vus par le conteneur, pas `/mnt/data`.

   | Type | Dossier |
   |---|---|
   | Films | `/media/films` |
   | Séries | `/media/series` |
   | Séries | `/media/animes` |
   | Musique | `/media/musique` |

   <img src="../docs/static/assets/captures/jellyfin-1-dossier.webp" width="480" alt="Jellyfin, Sélectionner un chemin : /media/films ; seul /media existe"> <img src="../docs/static/assets/captures/jellyfin-2-mediatheque.webp" width="480" alt="Jellyfin, Ajouter une médiathèque : Films, /media/films">

3. **Un compte par personne** : *Tableau de bord* → *Utilisateurs*.
4. **Vérifier le transcodage** : *Tableau de bord* → *Lecture* → *Transcodage* → *Accélération matérielle* sur **Aucun** (le réglage par défaut).

   <img src="../docs/static/assets/captures/jellyfin-3-transcodage.webp" width="480" alt="Jellyfin, Transcodage : Accélération matérielle sur Aucun">
5. **Connecter les applis** (télé, téléphone) à `http://192.168.1.87:8096`.

**Résultat attendu :** les films apparaissent avec leur affiche, et la lecture démarre sur la télé sans saccade.

<img src="../docs/static/assets/captures/jellyfin-4-accueil.webp" width="480" alt="Accueil de Jellyfin : Sintel et Big Buck Bunny, films libres de la Blender Foundation (CC BY)">

<details><summary>Ça ne marche pas ?</summary>

- **Médiathèque vide** : chemin en `/media/…` (pas `/mnt/data`), puis *Analyser toutes les médiathèques*.
- **Saccades** : le Pi convertit la vidéo. Formats à préférer : [Jellyfin](#jellyfin--formats-et-rangement).
</details>

## 8. FileBrowser

Pour déposer des films depuis un navigateur. FileBrowser ne voit que le disque des médias.

> **Comprendre.** Un conteneur ne voit que les dossiers qu'on lui prête (**volumes**). FileBrowser ne reçoit que le disque des médias : même avec un mauvais clic, il ne peut rien abîmer ailleurs sur le Pi.
> On utilise **FileBrowser Quantum**, la suite maintenue de FileBrowser (l'original est archivé depuis 2026). Ses réglages tiennent dans `filebrowser.yaml`.

1. **Lire le mot de passe initial** du compte `admin` :
   ```bash
   docker logs filebrowser 2>&1 | grep -i "initial admin password"
   ```
2. **Se connecter** sur `http://192.168.1.87:8083` avec `admin` et ce mot de passe : FileBrowser demande aussitôt d'en **choisir un nouveau**.
3. **Passer l'interface en français** : roue dentée → *Paramètres du profil* → *Langue* → **Français**.

   <img src="../docs/static/assets/captures/filebrowser-1-motdepasse.webp" width="480" alt="FileBrowser Quantum : Modifier votre mot de passe à la première connexion"> <img src="../docs/static/assets/captures/filebrowser-2-langue.webp" width="480" alt="FileBrowser Quantum, Paramètres du profil : Langue Français">

**Résultat attendu :** la source **Médias** avec les dossiers `films`, `series`, `animes` et `musique`.

<img src="../docs/static/assets/captures/filebrowser-3-dossiers.webp" width="480" alt="FileBrowser Quantum : source Médias avec animes, films, musique, series">

Gros dossiers depuis le PC avec `rsync` : [Copier des fichiers](#copier-des-fichiers).

## 9. Tableau de bord

Le tableau tourne déjà. On lui donne les accès à AdGuard et Jellyfin pour remplir leurs cadres.

> **Comprendre.** Les services exposent une **API**, une porte pour les programmes. Le tableau s'y connecte avec un compte ou une clé. Pour lister les conteneurs, il passe par `socket-proxy`, qui ne laisse que lire : c'est le **moindre privilège**.

1. **Ouvrir** `http://192.168.1.87:3001`. Les cadres sans accès expliquent quoi faire.
2. **Créer une clé API Jellyfin** : *Tableau de bord* → *Clés API* → **+**, nom `tableau`.
3. **Compléter .env** puis relancer le tableau :

   | Variable | Valeur |
   |---|---|
   | `ADGUARD_USER` / `ADGUARD_PASSWORD` | tes identifiants AdGuard |
   | `JELLYFIN_API_KEY` | la clé créée juste avant |

   ```bash
   docker compose up -d tableau
   ```

**Résultat attendu :** les cadres AdGuard et Jellyfin se remplissent. Le cadre VPN suivra à l'étape 10.

<details><summary>Ça ne marche pas ?</summary>

- **« Jellyfin : HTTP Error 401 »** : clé fausse ou supprimée, recrée-la.
- **La RAM des conteneurs reste vide** : `cgroup_memory` manque (étape 3).
</details>

Ce que montre chaque cadre : [Tableau de bord](#tableau-de-bord--les-cadres).

## 10. VPN WireGuard

Ton téléphone « à la maison » depuis la 4G : Jellyfin et le tableau aux adresses habituelles, pubs
bloquées. Un seul port ouvert, aucun service intermédiaire.

> **Comprendre.** Un **VPN** est un tunnel chiffré : le téléphone reçoit une adresse dans le réseau de la maison et tout y passe. La box n'a qu'une adresse sur Internet (l'**IP publique**) ; la **redirection de port** lui dit d'envoyer ce qui arrive sur 51820/UDP au Pi. Tout le reste reste fermé.

![Schéma : le téléphone en 4G passe par l'IP publique de la box, seul UDP 51820 est redirigé vers wg-easy sur le Pi](../docs/static/assets/schemas/vpn.svg)

1. **Vérifier l'IP publique.** Bbox → *Internet* : note l'**IP WAN**, et compare avec `https://ifconfig.me` sur le PC.
   Adresse différente ou en `100.64.x.x` : la box est derrière un CGNAT, demande une IPv4 publique à ton opérateur.
2. **Rediriger le port** : Bbox → NAT/PAT, **UDP 51820 → 192.168.1.87, port 51820**.
   > ⚠ **Rien d'autre.** Ne redirige jamais 51821 (interface wg-easy) ni 8096 (Jellyfin).
3. **Configurer wg-easy** sur `http://192.168.1.87:51821`, depuis la maison : compte admin avec un mot de
   passe solide, « installation existante » : *Non*, *Hôte* = l'IP WAN, *Port* `51820`. Puis *Panel Admin* → *Config* :
   **IPs autorisées** `192.168.1.0/24` (seul le trafic vers la maison passe par le VPN) et **DNS** `192.168.1.87`.
   Retire les lignes IPv6 avec *-*, puis *Sauvegarder*.

   <img src="../docs/static/assets/captures/wgeasy-1-hote.webp" width="480" alt="wg-easy : Hôte (adresse d'exemple) et Port 51820"> <img src="../docs/static/assets/captures/wgeasy-2-config.webp" width="480" alt="wg-easy, Config : IPs autorisées 192.168.1.0/24 et DNS 192.168.1.87">
4. **Un profil par appareil** : *Nouveau* → nom → *Créer un client*, puis l'icône QR code → appli **WireGuard** → *Scanner un QR code*.
   Sur PC : le fichier `.conf` (icône de téléchargement).

   <img src="../docs/static/assets/captures/wgeasy-3-client.webp" width="480" alt="wg-easy : Nouveau client, nom Téléphone"> <img src="../docs/static/assets/captures/wgeasy-4-qr.webp" width="480" alt="wg-easy : QR code du client, flouté (il contient la clé de l'appareil)">
5. **Afficher le cadre VPN** : `WG_USER` / `WG_PASSWORD` dans `.env`, puis :
   ```bash
   docker compose up -d tableau
   ```

**Résultat attendu :** Wi-Fi coupé, VPN actif en 4G : `http://192.168.1.87:8096` s'ouvre, et
« Données reçues » augmente dans l'appli WireGuard.

<details><summary>Ça ne marche pas ?</summary>

- **Connecté mais rien ne s'ouvre** : redirection 51820/UDP, *Host* = IP WAN actuelle, *Allowed IPs* = `192.168.1.0/24`.
- **« Module ip_tables not found »** : `compose.yaml` pas à jour, recopie-le puis `docker compose up -d --force-recreate wg-easy`.
- **L'IP de la box a changé** : [VPN](#vpn--détails).
</details>

Le dossier `wireguard/` contient les clés du VPN : ne le partage pas, sauvegarde-le. Appareil perdu : supprime son profil.

## 11. Écran branché sur le Pi

Un écran HDMI affiche le tableau dès le démarrage, sans bureau (Cage), éteint de 23 h à 7 h.

> **Comprendre.** **systemd** est le chef d'orchestre de Linux : il démarre les services au boot et les relance s'ils tombent. Le service `kiosk` lance **Cage**, qui affiche une seule application en plein écran, sans bureau.

![Schéma : le service kiosk lance Cage, qui affiche le tableau du port 3001 sur l'écran HDMI](../docs/static/assets/schemas/ecran.svg)

1. **Choisir l'affichage.**

   | | Terminal (conseillé) | Navigateur |
   |---|---|---|
   | Rendu | Façon btop, mascotte et personnage animés | La page web du tableau, figée par état |
   | Programme | `foot` + `tableau/terminal.py` | Chromium |
   | Mémoire | Bien moins qu'un navigateur | Plusieurs centaines de Mo |

2. **Installer le kiosque**, l'un ou l'autre. Relancer le script remplace l'affichage en place.
   ```bash
   sudo bash /opt/pixobordj/proxmox/hote/install-kiosk.sh terminal                          # terminal
   sudo bash /opt/pixobordj/proxmox/hote/install-kiosk.sh "http://localhost:3001/?eco" 1.0  # navigateur, tableau allégé
   ```
3. **Vérifier** que le service tourne :
   ```bash
   systemctl status kiosk --no-pager
   ```

**Résultat attendu :** `active (running)`, puis le tableau plein écran sur l'écran HDMI.

![Le tableau en mode terminal](../docs/static/assets/terminal.webp)

<details><summary>Ça ne marche pas ?</summary>

- **Écran noir** : `sudo journalctl -u kiosk -n 50`.
- **« L'utilisateur kiosk ne peut pas lire… »** :
  `sudo chmod o+x /opt/pixobordj /opt/pixobordj/raspberry && sudo chmod -R o+rX /opt/pixobordj/raspberry/tableau /opt/pixobordj/animation`
- **Tableau coupé** : zoom `1.0` en navigateur ; en terminal, texte plus petit avec `install-kiosk.sh terminal "" 20`.
- **Ni mascotte ni personnage** en terminal : `python3-pil` manque ou `animation/` n'est pas sur le Pi.
</details>

---

# Référence

## Au quotidien

Toutes les commandes se lancent dans `/opt/pixobordj/raspberry`.

| Action | Commande |
|---|---|
| État | `docker compose ps` |
| Logs | `docker compose logs -f jellyfin` |
| Après modif de .env | `docker compose up -d` |
| Après modif du code | `docker compose up -d --build` |
| Mettre à jour | `docker compose pull --ignore-buildable && docker compose build --pull && docker compose up -d --remove-orphans && docker image prune -f` |
| Température | `vcgencmd measure_temp` (sous 70 °C au repos) |
| Place restante | `df -h / /mnt/data` |

**Envoyer des modifications du PC vers le Pi**, sans écraser les réglages ni les données du Pi :
```bash
rsync -av --exclude .env --exclude 'raspberry/adguard/' --exclude 'raspberry/jellyfin/' \
  --exclude 'raspberry/filebrowser/' --exclude 'raspberry/wireguard/' \
  pixobordj/ pixobordj@192.168.1.87:/opt/pixobordj/
```
Puis sur le Pi : `docker compose up -d --build` et `sudo systemctl restart kiosk`.

**Sauvegarder et restaurer.** `/opt/pixobordj/raspberry` contient tout ce qui compte : `.env`, réglages
AdGuard, Jellyfin, FileBrowser et clés du VPN.
```bash
ssh pixobordj@192.168.1.87 'cd /opt/pixobordj && sudo tar czf - raspberry' > pixobordj-pi-$(date +%F).tar.gz
```
Sur un Pi neuf : étapes 2 à 5, puis `sudo tar xzf pixobordj-pi-AAAA-MM-JJ.tar.gz -C /opt/pixobordj` et
`docker compose up -d --build`. Les films ne sont pas sauvegardés : garde-les sur un autre disque si tu y tiens.

## Variables .env

Après chaque modification : `docker compose up -d`.

| Variable | Rôle |
|---|---|
| `COMPOSE_PROFILES` | services lancés sur cette machine : `adguard,jellyfin,filebrowser,tableau,vpn` (tous ; ajoute `prieres` pour l'[option prières](#option--prières)) |
| `PUID` / `PGID` | ton utilisateur (commande `id`, en général 1000) |
| `PI_HOST` | IP du Pi, `192.168.1.87` |
| `MEDIA_PATH` | dossier des médias, `/mnt/data/media` |
| `TZ` | `Europe/Paris` |
| `CITY`, `LAT`, `LON` | ville et coordonnées de la météo (et des prières si activées) |
| `ADGUARD_USER` / `ADGUARD_PASSWORD` | identifiants AdGuard, pour le tableau |
| `JELLYFIN_API_KEY` | Jellyfin → Tableau de bord → Clés API |
| `WG_USER` / `WG_PASSWORD` | compte admin de wg-easy (sans double authentification) |
| `PRAYER_*`, `HIJRI_OFFSET` | [option prières](#option--prières) |
| `TABLEAU_PORT`, `MACHINES`, `ADGUARD_URL`, `JELLYFIN_URL`, `WG_URL`, `PRIERES_URL`, `ADGUARD_ORIGIN_URL` | plusieurs machines, vides sur une seule : [repartition/README.md](../repartition/README.md) |

## AdGuard : bloquer les pubs d'un site précis

1. Ouvre le site sur un appareil réglé, puis AdGuard → *Journal des requêtes*, filtré sur son IP.
2. Repère les domaines publicitaires (`ads`, `track`, `pop`, `analytics`…).
3. *Filtres* → *Règles personnalisées*, une règle par domaine : `||rank.similarweb.com^`
4. Recharge le site. **Une règle à la fois** : si la vidéo ne se lance plus, retire la dernière.

Ne bloque jamais les domaines qui servent la vidéo (lecteurs, hébergeurs). Les pubs servies par le site
lui-même sont invisibles pour un DNS : pour celles-là, ajoute l'extension **uBlock Origin** au navigateur.

## Jellyfin : formats et rangement

**Pour une lecture directe** : vidéo H264 (ou HEVC si la télé le lit), son AAC ou AC3, sous-titres SRT.
Évite les sous-titres image (PGS) et le 4K HDR. Qualité **Maximum / Auto** dans les applis.
Le tableau de bord signale tout **transcodage** en rouge.

**Ranger une série :**
```
series/
└── Dragon Ball (1986)/
    ├── Saison 01/
    │   └── Dragon Ball S01E01.mkv
    └── … ou directement les épisodes ici
```
Un dossier par épisode, et Jellyfin croit que chaque dossier est une saison. Pour tout remonter à la racine :
```bash
cd "/mnt/data/media/animes/Dragon Ball (1986)"
find . -mindepth 2 -type f -exec mv -n -t . {} +   # remonte les fichiers
find . -name '*.nfo' -delete                         # anciennes fiches
find . -mindepth 1 -type d -empty -delete            # dossiers vides
```
Puis dans Jellyfin : la série → *⋮* → *Actualiser les métadonnées* → **Remplacer toutes les métadonnées**.

## Copier des fichiers

| Pour copier… | Utilise |
|---|---|
| Quelques fichiers, depuis un téléphone | FileBrowser, `http://192.168.1.87:8083` |
| Un gros dossier depuis le PC | `rsync -avP "Dragon Ball (1986)" pixobordj@192.168.1.87:/mnt/data/media/animes/` (reprend s'il est coupé) |
| Les fichiers du projet | `scp` vers `/opt/pixobordj` (hors de portée de FileBrowser) |

## Tableau de bord : les cadres

Conçu pour un écran 16:9, du 1080p au 4K : tout tient sans défilement et le texte de chaque cadre s'adapte à sa taille.

| Cadre | Contenu |
|---|---|
| Bandeau | horloge, date, état des services et du Pi, météo sur 3 jours |
| Calendrier | jours fériés (or), prochains événements en J-x |
| Raspberry Pi | jauges CPU, mémoire, température, courbe des 5 dernières minutes, réseau, disques |
| Conteneurs | une tuile par service : état, CPU, RAM, durée ; un clic ouvre le service |
| VPN | chaque profil : en ligne (et volume téléchargé), « vu il y a… » ou « jamais connecté » |
| AdGuard | pubs bloquées sur 24 h, courbe heure par heure |
| Jellyfin | qui regarde quoi, alerte transcodage, nombre de films, séries, épisodes |

**Sécurité** : le tableau lit Docker via `socket-proxy` (lecture seule, aucun port publié), tourne sans
droits (système de fichiers en lecture seule, aucune capacité) et ne renvoie jamais les clés du VPN au navigateur.

## VPN : détails

**Si l'IP de la box change** (panne, changement d'offre), le VPN ne se connecte plus. Mets la nouvelle IP
dans wg-easy (*Admin → Config → Host*), et sur chaque appareil, dans le tunnel, le *point de terminaison*
`nouvelle-ip:51820`.

**Pourquoi le compose modifie le démarrage de wg-easy** : le noyau récent du Pi (6.18) n'a plus l'ancien
iptables « legacy » que l'image choisit par défaut (erreur `Module ip_tables not found`). Le `compose.yaml`
bascule l'image sur `iptables-nft` avant son démarrage normal.

## Écran : détails

| Action | Commande |
|---|---|
| Éteindre / rallumer l'écran | `ecran off` · `ecran on` |
| Recharger (après une mise à jour) | `sudo systemctl restart kiosk` |
| Voir les erreurs de l'affichage | `sudo journalctl -u kiosk -n 50` |
| Désactiver l'affichage | `sudo systemctl disable --now kiosk` |
| Changer de mode ou d'adresse | relancer `install-kiosk.sh` |

**Mode terminal.** Il lit la même API que la page (`:3001`) et montre tout ce qui tient à l'écran : plus il
y a de place, plus il en montre (tous les conteneurs, la météo de la semaine).

| Zone | Contenu |
|---|---|
| En-tête | grande horloge, date, météo du moment (ressenti, vent, humidité) ; le personnage s'y promène |
| Météo | jusqu'à 7 jours |
| Système | courbes CPU, température et réseau sur 10 min, charge, mémoire, place libre des disques |
| Calendrier | mois en cours, jours fériés (orange), prochains événements en J-x |
| Homelab | la mascotte et l'état global en clair |
| Conteneurs, Jellyfin, VPN, AdGuard | comme sur la page ; un conteneur en panne reste toujours visible, en rouge |

Taille du texte : calculée selon la résolution pour avoir environ 130 colonnes × 38 lignes (24 px en 1080p,
32 px en 1440p). Pour la forcer, en pixels : `install-kiosk.sh terminal "" 28`. Le kiosque lance
`terminal.py` directement depuis `/opt/pixobordj` : après un `rsync`, `sudo systemctl restart kiosk` suffit.

Essayer depuis le PC : `python3 raspberry/tableau/terminal.py http://192.168.1.87:3001` (paquets
`python3-rich` et `python3-pil`). La mascotte et le personnage n'apparaissent que dans un terminal qui
affiche le Sixel, comme `foot`.

**Mode navigateur.** Le second argument de `install-kiosk.sh` est le zoom : `1.0` pour le tableau, qui
s'adapte déjà à l'écran. `?eco` allège la page pour le Pi : horloge sans secondes, compte à rebours à la
minute, aucune animation (mascotte et personnage figés sur une image par état), rafraîchissements espacés.

**États de la mascotte et du personnage :**

| État | Quand | Le personnage |
|---|---|---|
| Tout va bien | le reste du temps | patrouille dans l'en-tête |
| Gros calcul | CPU ≥ 80 %, charge ≥ 1 par cœur ou ≥ 70 °C | court |
| Attention | un conteneur arrêté ou malsain, un disque ≥ 95 %, ≥ 78 °C | a mal |
| Services morts | aucun conteneur ne tourne, ou le tableau ne répond plus | tombe et reste au sol |
| Au repos | entre 0 h et 6 h si le CPU est sous 15 % | reste immobile |
| Mise à jour | `apt` / `dpkg` en cours sur le Pi | patrouille |

Les seuils se règlent en haut de `animation/etat.py`.

## Option : prières

Désactivées par défaut, et absentes des pages web du guide. Pour les activer, ajoute `prieres` à
`COMPOSE_PROFILES` dans `.env` (`COMPOSE_PROFILES=adguard,jellyfin,filebrowser,tableau,vpn,prieres`), puis `docker compose up -d`. Cela démarre le service des prières
(`http://192.168.1.87:8090`, page plein écran et API) et ajoute au tableau de bord le cadre des prières,
la date hégirienne et les fêtes islamiques (page web et mode terminal). Pour les désactiver : retire
`prieres` de la ligne, puis `docker compose rm -sf prieres && docker compose up -d tableau`.

Un ancien `.env` avec `PRAYER_CITY` / `PRAYER_LAT` / `PRAYER_LON` marche encore (repris si `CITY` / `LAT` / `LON` sont absents).

Les horaires sont **calculés sur le Pi** (calcul astronomique, sans Internet). Pour qu'ils collent à ceux
de ta mosquée (Mawaqit, calendrier papier…) :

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

| Variable | Rôle |
|---|---|
| `PRAYER_METHOD` | `UOIF` (12°), `MWL`, `ISNA`, `EGYPT`, `MAKKAH`, `KARACHI`, `TURKEY`, `TEHRAN` ou `CUSTOM` |
| `PRAYER_FAJR_ANGLE`, `PRAYER_ISHA_ANGLE`, `PRAYER_ISHA_MINUTES` | seulement en mode `CUSTOM` |
| `PRAYER_ASR` | `STANDARD` ou `HANAFI` |
| `PRAYER_HIGH_LAT` | `ANGLE_BASED` (recommandé), `NIGHT_MIDDLE`, `ONE_SEVENTH` ou `NONE` |
| `PRAYER_TUNE` | décalages en minutes, ex. `dhuhr:7,asr:1,maghrib:5` |
| `HIJRI_OFFSET` | `-1` ou `1` si la mosquée a un jour d'écart (calendrier Umm al-Qura) |

Routes utiles : `/api/today`, `/api/month/2026/12` (calendrier à imprimer), `/docs` (documentation interactive).
Écran avec la page des prières seule : `sudo bash /opt/pixobordj/proxmox/hote/install-kiosk.sh http://localhost:8090 1.0`.

## Dépannage

| Problème | Solution |
|---|---|
| Jellyfin ou FileBrowser redémarre en boucle | Docker a créé leurs dossiers en root. `sudo chown -R $USER: jellyfin filebrowser` puis `docker compose up -d`. |
| L'horloge est décalée d'une heure | `sudo timedatectl set-timezone Europe/Paris` et `TZ=Europe/Paris` dans `.env`. |
| AdGuard ne bloque aucune pub | L'appareil n'utilise pas le Pi comme DNS : règle le DNS à la main, coupe l'IPv6 de la box et le DNS sécurisé du navigateur (étape 6). `nslookup doubleclick.net` doit répondre `0.0.0.0`. |
| Tableau : « Jellyfin : HTTP Error 401 » | Clé API fausse ou supprimée : recrée-la, colle-la dans `JELLYFIN_API_KEY`, puis `docker compose up -d tableau`. |
| Tableau : la RAM des conteneurs reste vide | La ligne `cgroup_memory` manque dans `/boot/firmware/cmdline.txt` (étape 3). Ajoute-la et redémarre. |
| L'écran n'affiche pas la nouvelle version ou est mal cadré | `sudo systemctl restart kiosk`. Tableau coupé : en navigateur, relance `install-kiosk.sh` avec le zoom `1.0` ; en terminal, baisse la taille du texte (`install-kiosk.sh terminal "" 20`). |
| Mode terminal : ni mascotte ni personnage | `python3-pil` manque (relance `install-kiosk.sh terminal`) ou `animation/` n'est pas sur le Pi (`rsync`). Erreurs : `sudo journalctl -u kiosk -n 50`. |
| install-kiosk.sh : « L'utilisateur kiosk ne peut pas lire… » | `sudo chmod o+x /opt/pixobordj /opt/pixobordj/raspberry && sudo chmod -R o+rX /opt/pixobordj/raspberry/tableau /opt/pixobordj/animation` (le `.env` reste privé). |
| wg-easy : « Module ip_tables not found » | Le `compose.yaml` n'est pas à jour (bloc `entrypoint` de wg-easy). Recopie-le puis `docker compose up -d --force-recreate wg-easy`. |
| L'interface wg-easy (:51821) ne répond pas | wg-easy a peut-être été lancé sur le PC au lieu du Pi, ou il a planté : `docker compose logs wg-easy` **sur le Pi**. |
| Le VPN se connecte mais rien ne s'ouvre | Vérifie la redirection 51820/UDP, que *Host* est l'IP WAN actuelle et que *Allowed IPs* vaut `192.168.1.0/24`. Dans l'appli WireGuard, « Données reçues » doit augmenter. |
| Après une mise à jour, plus aucun service ne démarre | Les services se choisissent par profil : ajoute `COMPOSE_PROFILES=adguard,jellyfin,filebrowser,tableau,vpn` dans `.env`, puis `docker compose up -d`. |
| Après une mise à jour, FileBrowser redemande un mot de passe | Le projet est passé à **FileBrowser Quantum** (l'original est archivé). Fichiers intacts, comptes et liens à refaire : recopie `compose.yaml` et `filebrowser.yaml`, `mkdir -p filebrowser/data`, `docker compose up -d filebrowser`, puis l'[étape 8](#8-filebrowser). Une fois connecté : `rm -rf filebrowser/database filebrowser/config`. |
| Le Pi chauffe (plus de 80 °C) | Ajoute un ventilateur ou un radiateur. `vcgencmd get_throttled` doit répondre `0x0`. |
| Prières décalées de quelques minutes | [Option : prières](#option--prières) (méthode, angles, `PRAYER_TUNE`). |
