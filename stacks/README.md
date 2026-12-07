# Stacks Docker — VM 102 "docker" (192.168.1.30)

> L'installation de Proxmox, de la passerelle et de Jellyfin est dans
> [proxmox/README.md](../proxmox/README.md). Ce fichier ne concerne que la VM docker.

```
/opt/stacks/
├── global.env          ← TOUTES les variables (mots de passe, chemins…)
├── pixobordj.sh          ← gère toutes les stacks d'un coup
├── dockge/             ← interface web de gestion des stacks
├── infra/              ← AdGuard Home + Homepage
├── youtube/            ← Invidious (+ Companion + Postgres) + Pinchflat
├── audio/              ← AirPlay (Shairport-sync)
├── affine/             ← AFFiNE + Postgres + Redis
├── vaultwarden/
├── filebrowser/        ← FileBrowser Quantum (réglages : filebrowser.yaml)
├── prieres/            ← ton API d'horaires de prière (Python, construite ici)
└── kopia/
```

Jellyfin n'est plus ici : il tourne dans son propre LXC (101), isolé.
Chaque dossier = un `compose.yaml` indépendant. Le `.env` de chaque dossier
est un **lien** vers `global.env`.

## 1. Docker

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER      # puis déconnecte-toi / reconnecte-toi
```

## 2. Libérer le port 53 (pour AdGuard Home)

```bash
sudo sed -i 's/#\?DNSStubListener=.*/DNSStubListener=no/' /etc/systemd/resolved.conf
sudo ln -sf /run/systemd/resolve/resolv.conf /etc/resolv.conf
sudo systemctl restart systemd-resolved
```

## 3. Installer les stacks

```bash
sudo mkdir -p /opt/stacks && sudo chown $USER: /opt/stacks
# copie le contenu du dossier stacks/ dans /opt/stacks
cd /opt/stacks
chmod +x pixobordj.sh
cp global.env.example global.env && nano global.env   # remplis tout
./pixobordj.sh setup      # crée les liens .env → global.env
./pixobordj.sh up         # démarre tout
./pixobordj.sh ps         # vérifie (affine_migration "exited 0" = normal)
```

## 4. Au quotidien

| Action | Commande |
|---|---|
| Tout démarrer | `./pixobordj.sh up` |
| Une seule stack | `./pixobordj.sh up youtube` |
| Mettre à jour tout | `./pixobordj.sh update` |
| Mettre à jour une stack | `./pixobordj.sh update youtube` |
| Voir les logs | `./pixobordj.sh logs affine` |
| Arrêter une stack | `./pixobordj.sh down affine` |
| Après modif de global.env | `./pixobordj.sh up` |

Ou depuis le navigateur / l'iPhone : **Dockge** → `http://192.168.1.30:5001`.

**Ajouter un service** : crée `/opt/stacks/<nom>/compose.yaml`, ajoute ses
variables dans `global.env`, puis `./pixobordj.sh setup && ./pixobordj.sh up <nom>`.

## 5. AdGuard Home : à faire une fois

- **Réécritures DNS** (Filtres → Réécritures DNS) : `*.mondomaine.fr` → `192.168.1.20`.
  À la maison et en VPN, tes appareils vont alors directement à la passerelle
  (indispensable pour `vault.mondomaine.fr`, réservé au réseau privé).
- Mets `192.168.1.30` comme DNS dans le DHCP de ta box, si elle le permet
  (sinon, appareil par appareil).

## 6. Musique sur les enceintes (iPhone)

1. Dans Proxmox, passe le DAC USB à la VM 102 (voir proxmox/README.md, étape 8).
2. Dans la VM : `aplay -l` → numéro de carte → `AUDIO_DEVICE=hw:1` dans `global.env`.
3. `./pixobordj.sh up audio` → "Salon" apparaît dans AirPlay sur l'iPhone.
4. **YouTube sans pub** : appli **Yattee** → instance `http://192.168.1.30:3002` → AirPlay → "Salon".
5. **Playlists en local** : Pinchflat (`:8945`) → `/srv/media/musique` → Jellyfin.

## Adresses

| Service      | Adresse |
|--------------|---------|
| Homepage     | http://192.168.1.30:3001 |
| Dockge       | http://192.168.1.30:5001 |
| FileBrowser  | http://192.168.1.30:8083 |
| AFFiNE       | http://192.168.1.30:3010 |
| Invidious    | http://192.168.1.30:3002 |
| Pinchflat    | http://192.168.1.30:8945 |
| Vaultwarden  | https://vault.mondomaine.fr |
| AdGuard Home | http://192.168.1.30:3000 puis :8082 |
| Kopia        | http://192.168.1.30:51515 |
| Prières      | http://192.168.1.30:8090 (plein écran) · `/api/today` · `/docs` |
| AirPlay      | "Salon" dans le Centre de contrôle |
