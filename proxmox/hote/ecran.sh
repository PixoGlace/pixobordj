#!/usr/bin/env bash
# =====================================================================
#  ecran — allume ou éteint l'écran du tableau de bord
#  Usage : ecran on | ecran off | ecran status
#  (installé dans /usr/local/bin/ecran par install-kiosk.sh)
# =====================================================================
set -euo pipefail

ACTION="${1:-status}"
KIOSK_UID="$(id -u kiosk)"
export XDG_RUNTIME_DIR="/run/user/$KIOSK_UID"

# Trouve le socket Wayland ouvert par cage
SOCKET="$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -name 'wayland-*' ! -name '*.lock' -printf '%f\n' 2>/dev/null | head -1)"
if [[ -z "$SOCKET" ]]; then
  echo "Le kiosque ne tourne pas (systemctl status kiosk)"; exit 1
fi
wlr() {
  runuser -u kiosk -- env XDG_RUNTIME_DIR="$XDG_RUNTIME_DIR" WAYLAND_DISPLAY="$SOCKET" wlr-randr "$@"
}

# Toutes les sorties vidéo connues (HDMI-A-1, DP-1…)
mapfile -t OUTPUTS < <(wlr | awk '/^[^ ]/ {print $1}')

case "$ACTION" in
  on|off)
    for o in "${OUTPUTS[@]}"; do wlr --output "$o" --"$ACTION"; done
    echo "Écran : $ACTION (${OUTPUTS[*]})" ;;
  status)
    wlr ;;
  *)
    echo "Usage : ecran on | off | status"; exit 1 ;;
esac
