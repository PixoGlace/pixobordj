#!/usr/bin/env bash
# =====================================================================
#  install-kiosk.sh — à lancer sur l'HÔTE Proxmox, en root
#
#  Affiche le tableau de bord en plein écran sur l'écran branché au
#  serveur, dès le démarrage. Ultra léger : Cage (affichage minimal qui
#  ne lance qu'une appli) + Chromium. Pas de bureau complet.
#  Le GPU reste utilisable par Jellyfin pour le transcodage.
#
#  Usage :  bash install-kiosk.sh [URL] [ZOOM]
#    URL par défaut : le tableau de bord Homepage
#    ZOOM par défaut : choisi selon la résolution de l'écran branché
#      1920×1080 → 1.25   (écran 14" : texte lisible, tout tient à l'écran)
#      1600×900  → 1.05
#      1366×768  → 0.9
#    Ex. page des prières seule : bash install-kiosk.sh http://192.168.1.30:8090
#    Ex. forcer le zoom         : bash install-kiosk.sh "" 1.1
#
#  Mode terminal (Pi) : le tableau façon btop dans le terminal foot, sans
#  navigateur — quelques Mo de RAM au lieu de plusieurs centaines.
#    bash install-kiosk.sh terminal [URL du tableau] [TAILLE DES CARACTÈRES]
#    défauts : http://localhost:3001, et une taille en pixels calculée selon
#    l'écran pour avoir ~130 colonnes × 38 lignes (1080p → 24, 1440p → 32).
#    Plus grand = texte plus gros ; le tableau montre moins de détails.
#
#  Extinction de l'écran la nuit : voir ecran.sh (installé par ce script)
# =====================================================================
set -euo pipefail
[[ $EUID -eq 0 ]] || { echo "Lance-moi en root (shell Proxmox)"; exit 1; }
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TERMINAL=0
if [[ "${1:-}" == "terminal" ]]; then TERMINAL=1; shift; set -- "${1:-http://localhost:3001}" "${2:-}"; fi
URL="${1:-http://192.168.1.30:3001/#tableau}"
step() { echo -e "\n\e[1;32m==> $*\e[0m"; }

# Résolution de l'écran branché (sortie vidéo "connected"), ex. 1920x1080.
# Écran non détecté (éteint au moment de l'installation) : on suppose du 1080p.
screen_mode() {
  local status
  for status in /sys/class/drm/card*-*/status; do
    if [[ "$(cat "$status")" == "connected" ]]; then
      head -1 "$(dirname "$status")/modes" 2>/dev/null | grep -oE '^[0-9]+x[0-9]+' && return
    fi
  done
  echo 1920x1080
}

# Navigateur : zoom selon la largeur
detect_zoom() {
  local width; width="$(screen_mode | cut -dx -f1)"
  if   (( width >= 1920 )); then echo "1.25"
  elif (( width >= 1600 )); then echo "1.05"
  else                           echo "0.9"
  fi
}

# Terminal : taille des caractères (pixels) pour ~130 colonnes × 38 lignes, quel que soit l'écran.
# DejaVu Sans Mono : une case fait ~0,6 × la taille de large et ~1,17 × de haut.
detect_font() {
  local w h; IFS=x read -r w h <<<"$(screen_mode)"
  echo $(( h / 45 < w / 80 ? h / 45 : w / 80 ))
}

if (( TERMINAL )); then
  FONT="${2:-$(detect_font)}"
  APP_PKGS="foot python3-rich python3-pil fonts-dejavu-core"
  # Lancé depuis le dépôt (pas copié) : il y trouve animation/ (sprites), et un rsync + restart suffit
  SCRIPT="$(realpath "$HERE/../../raspberry/tableau/terminal.py")"
  APP="/usr/bin/foot -o pad=12x8 -o colors.background=140d0a -o colors.foreground=f6ebdc -f monospace:pixelsize=$FONT /usr/bin/python3 $SCRIPT $URL"
  echo "Mode terminal, écran $(screen_mode), caractères de $FONT px"
else
  ZOOM="${2:-$(detect_zoom)}"
  APP_PKGS="chromium"
  APP="/usr/bin/chromium --kiosk --noerrdialogs --disable-infobars --no-first-run --disable-session-crashed-bubble --disable-features=Translate --check-for-update-interval=31536000 --incognito --ozone-platform=wayland --lang=fr --force-device-scale-factor=$ZOOM \"$URL\""
  echo "Zoom de l'affichage : $ZOOM"
fi

step "Paquets : cage, $APP_PKGS, wlr-randr, polices"
apt-get update
apt-get install -y --no-install-recommends \
  cage $APP_PKGS wlr-randr fonts-noto-core fonts-noto-color-emoji dbus-user-session

step "Utilisateur 'kiosk' sans droits d'administration"
id kiosk >/dev/null 2>&1 || useradd --create-home --shell /usr/sbin/nologin kiosk
if (( TERMINAL )) && ! runuser -u kiosk -- test -r "$SCRIPT"; then
  echo "L'utilisateur kiosk ne peut pas lire $SCRIPT : chmod o+rx sur les dossiers du dépôt"; exit 1
fi
usermod -aG video,render,input kiosk

# Autorisation de session (requis pour démarrer l'affichage sur l'écran)
cat > /etc/pam.d/cage <<'EOF'
auth           required        pam_unix.so nodelay
account        required        pam_unix.so
session        required        pam_unix.so
session        required        pam_systemd.so
EOF

step "Service kiosque (URL : $URL)"
cat > /etc/systemd/system/kiosk.service <<EOF
[Unit]
Description=Tableau de bord plein écran
After=systemd-user-sessions.service network-online.target
Wants=network-online.target
Conflicts=getty@tty1.service

[Service]
User=kiosk
PAMName=cage
TTYPath=/dev/tty1
TTYReset=yes
TTYVHangup=yes
StandardInput=tty-fail
UtmpIdentifier=tty1
UtmpMode=user
Environment=XDG_SESSION_TYPE=wayland
# Attend que le tableau de bord réponde (la VM docker démarre après l'hôte),
# 5 minutes maximum, puis affiche quand même la page
TimeoutStartSec=400
ExecStartPre=/bin/sh -c 'for i in \$\$(seq 1 60); do curl -fs -o /dev/null "${URL%%#*}" && exit 0; sleep 5; done; exit 0'
ExecStart=/usr/bin/cage -d -s -- $APP
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

step "Extinction de l'écran la nuit (23h → 7h)"
install -m 755 "$HERE/ecran.sh" /usr/local/bin/ecran
cat > /etc/systemd/system/ecran-off.service <<'EOF'
[Unit]
Description=Éteint l'écran du tableau de bord
[Service]
Type=oneshot
ExecStart=/usr/local/bin/ecran off
EOF
cat > /etc/systemd/system/ecran-off.timer <<'EOF'
[Unit]
Description=Éteint l'écran chaque soir
[Timer]
OnCalendar=*-*-* 23:00:00
Persistent=false
[Install]
WantedBy=timers.target
EOF
cat > /etc/systemd/system/ecran-on.service <<'EOF'
[Unit]
Description=Rallume l'écran du tableau de bord
[Service]
Type=oneshot
ExecStart=/usr/local/bin/ecran on
EOF
cat > /etc/systemd/system/ecran-on.timer <<'EOF'
[Unit]
Description=Rallume l'écran chaque matin
[Timer]
OnCalendar=*-*-* 07:00:00
Persistent=false
[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl disable --now getty@tty1.service 2>/dev/null || true
systemctl enable --now ecran-off.timer ecran-on.timer
systemctl enable kiosk.service
systemctl restart kiosk.service   # restart et non --now : applique la nouvelle URL / le zoom s'il tournait déjà

step "Terminé"
echo "  État du kiosque     : systemctl status kiosk"
echo "  Changer de page     : bash $0 <nouvelle URL>"
echo "  Changer le zoom     : bash $0 \"\" 1.1   (plus grand = texte plus gros)"
echo "  Mode terminal       : bash $0 terminal [URL du tableau] [taille des caractères en px]"
echo "  Écran on / off      : ecran on | ecran off"
echo "  Horaires d'extinction : systemctl edit ecran-off.timer (ou ecran-on.timer)"
echo "  Désactiver le kiosque : systemctl disable --now kiosk && systemctl enable --now getty@tty1"
