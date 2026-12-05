#!/usr/bin/env bash
# =====================================================================
#  install-gateway.sh — installe la passerelle sur la VM 100 (Debian 13)
#
#  Installe : mises à jour automatiques, Caddy, CrowdSec + pare-feu
#  CrowdSec (nftables), Docker, puis lance wg-easy et ddns-updater.
#
#  Usage (depuis le dossier gateway/ copié sur la VM) :
#     sudo ./install-gateway.sh
#  Le script peut être relancé sans risque.
# =====================================================================
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo "Lance-moi avec sudo"; exit 1; }
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
step() { echo -e "\n\e[1;32m==> $*\e[0m"; }

step "Paquets de base + mises à jour de sécurité automatiques"
apt-get update
apt-get install -y curl gnupg ca-certificates debian-keyring debian-archive-keyring \
                   apt-transport-https unattended-upgrades
dpkg-reconfigure -f noninteractive unattended-upgrades

step "Caddy (dépôt officiel)"
if ! command -v caddy >/dev/null; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
    | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
    > /etc/apt/sources.list.d/caddy-stable.list
  chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
  apt-get update
  apt-get install -y caddy
fi
install -d -o caddy -g caddy /var/log/caddy
cp "$HERE/Caddyfile" /etc/caddy/Caddyfile
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
systemctl reload-or-restart caddy

step "CrowdSec + bouncer pare-feu"
if ! command -v cscli >/dev/null; then
  curl -s https://install.crowdsec.net | sh
  apt-get install -y crowdsec
fi
apt-get install -y crowdsec-firewall-bouncer-nftables
cscli collections install crowdsecurity/caddy
install -d /etc/crowdsec/acquis.d
cp "$HERE/crowdsec-caddy.yaml" /etc/crowdsec/acquis.d/caddy.yaml
systemctl restart crowdsec
systemctl enable --now crowdsec-firewall-bouncer

step "Docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi

step "wg-easy + ddns-updater"
install -d /opt/gateway
cp "$HERE/compose.yaml" /opt/gateway/compose.yaml
install -d /opt/gateway/ddns
if [[ ! -f /opt/gateway/ddns/config.json ]]; then
  cp "$HERE/ddns/config.json.example" /opt/gateway/ddns/config.json
  echo "⚠  Édite /opt/gateway/ddns/config.json (domaine + token DuckDNS)"
fi
chown -R 1000:1000 /opt/gateway/ddns
chmod 600 /opt/gateway/ddns/config.json
(cd /opt/gateway && docker compose up -d)

step "Terminé"
echo "  Caddy      : systemctl status caddy     | journal : journalctl -u caddy -f"
echo "  CrowdSec   : cscli metrics              | IP bannies : cscli decisions list"
echo "  wg-easy    : http://$(hostname -I | awk '{print $1}'):51821"
echo "  ddns       : http://$(hostname -I | awk '{print $1}'):8000"
