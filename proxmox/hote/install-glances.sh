#!/usr/bin/env bash
# =====================================================================
#  install-glances.sh — à lancer sur l'HÔTE Proxmox, en root
#
#  1. Installe Glances (métriques matérielles : CPU, RAM, température,
#     disques, réseau) et le lance en service sur le port 61208.
#  2. Crée un utilisateur Proxmox en LECTURE SEULE + un jeton API
#     pour le widget Proxmox de Homepage, et affiche le secret.
#
#  Usage :  bash install-glances.sh
# =====================================================================
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Lance-moi en root (shell Proxmox)"; exit 1; }
step() { echo -e "\n\e[1;32m==> $*\e[0m"; }

step "Glances + serveur web"
apt-get update
apt-get install -y glances python3-fastapi python3-uvicorn python3-jinja2 lm-sensors
sensors-detect --auto >/dev/null 2>&1 || true     # active les capteurs de température

GLANCES_VERSION="$(glances --version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+' | head -1 || true)"
echo "Version de Glances : ${GLANCES_VERSION:-inconnue}"

# Disques à afficher : on masque les montages techniques de Proxmox
install -d /etc/glances
cat > /etc/glances/glances.conf <<'EOF'
[fs]
hide=/boot.*,/etc/pve.*,/run.*,/var/lib/lxcfs.*
EOF

cat > /etc/systemd/system/glances.service <<'EOF'
[Unit]
Description=Glances (métriques pour Homepage)
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/glances -w --bind 0.0.0.0 --port 61208 -C /etc/glances/glances.conf --disable-check-update
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now glances
sleep 5
if curl -fsS http://127.0.0.1:61208/api/4/cpu >/dev/null; then
  echo "Glances répond (API v4) → dans Homepage : version: 4"
elif curl -fsS http://127.0.0.1:61208/api/3/cpu >/dev/null; then
  echo "⚠ Glances répond en API v3 → remplace 'version: 4' par 'version: 3' dans widgets.yaml et services.yaml"
else
  echo "⚠ Glances ne répond pas encore : journalctl -u glances -n 30"
fi

step "Capteurs de température détectés (pour le widget 'Température CPU')"
curl -fsS http://127.0.0.1:61208/api/4/sensors 2>/dev/null \
  | python3 -c "import sys,json; [print('  -', s['label']) for s in json.load(sys.stdin)]" 2>/dev/null \
  || echo "  (aucun, ou API v3)"
echo "  → le nom 'Package id 0' doit apparaître ; sinon adapte 'sensor:...' dans services.yaml"

step "Utilisateur Proxmox en lecture seule pour Homepage"
pveum user add homepage@pve --comment "Homepage (lecture seule)" 2>/dev/null || echo "  (utilisateur déjà présent)"
pveum acl modify / --users homepage@pve --roles PVEAuditor
if pveum user token list homepage@pve 2>/dev/null | grep -q homepage; then
  echo "  Le jeton existe déjà. Pour en recréer un :"
  echo "    pveum user token remove homepage@pve homepage && bash $0"
else
  echo
  echo "  ⚠ Copie le SECRET ci-dessous dans global.env (PVE_TOKEN_SECRET) — il ne sera plus affiché :"
  pveum user token add homepage@pve homepage --privsep 0
fi

step "Terminé"
echo "  Glances : http://$(hostname -I | awk '{print $1}'):61208"
echo "  Nom du nœud Proxmox (PVE_NODE) : $(hostname)"
