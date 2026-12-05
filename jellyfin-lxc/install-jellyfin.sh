#!/usr/bin/env bash
# =====================================================================
#  install-jellyfin.sh — à lancer DANS le LXC 101 (Debian 13), en root
#    pct enter 101      (depuis le shell Proxmox)
#    bash install-jellyfin.sh
#
#  Installe Jellyfin depuis le dépôt officiel (avec jellyfin-ffmpeg,
#  qui contient déjà le pilote Intel pour Quick Sync), et donne au
#  service l'accès au GPU.
# =====================================================================
set -euo pipefail

apt-get update
apt-get install -y curl gnupg unattended-upgrades
dpkg-reconfigure -f noninteractive unattended-upgrades

# Dépôt + installation officiels Jellyfin
curl -fsSL https://repo.jellyfin.org/install-debuntu.sh | bash

# Accès au GPU : l'utilisateur jellyfin doit être dans le groupe "render"
usermod -aG render jellyfin
systemctl restart jellyfin

echo
echo "Vérifications :"
ls -l /dev/dri/ || echo "⚠ /dev/dri absent → vérifie le Device Passthrough du LXC"
echo "GID du groupe render dans ce LXC : $(getent group render | cut -d: -f3)"
echo "  (doit correspondre au GID mis dans Device Passthrough)"
ls /media || echo "⚠ /media vide → vérifie le point de montage mp0"
echo
echo "Jellyfin : http://$(hostname -I | awk '{print $1}'):8096"
