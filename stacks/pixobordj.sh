#!/usr/bin/env bash
# =====================================================================
#  pixobordj.sh — gère toutes les stacks d'un coup (ou une seule)
#
#  Usage :
#    ./pixobordj.sh setup                 crée les liens .env → global.env
#    ./pixobordj.sh up      [stack...]    démarre (ou applique les changements)
#    ./pixobordj.sh down    [stack...]    arrête
#    ./pixobordj.sh restart [stack...]    redémarre
#    ./pixobordj.sh update  [stack...]    télécharge les nouvelles images + redémarre
#    ./pixobordj.sh ps      [stack...]    état des conteneurs
#    ./pixobordj.sh logs    <stack>       logs en direct d'une stack
#    ./pixobordj.sh list                  liste les stacks
#
#  Sans nom de stack → agit sur toutes, dans l'ordre de ORDER.
#  Exemples :  ./pixobordj.sh up            ./pixobordj.sh update youtube
# =====================================================================
set -euo pipefail

STACKS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
GLOBAL_ENV="$STACKS_DIR/global.env"

# Ordre de démarrage (infra en premier pour le DNS).
# Les dossiers non listés ici sont ajoutés automatiquement à la fin.
ORDER=(infra dockge vaultwarden filebrowser affine youtube audio kopia)

# --- Couleurs ---
bold=$'\e[1m'; green=$'\e[32m'; yellow=$'\e[33m'; red=$'\e[31m'; reset=$'\e[0m'
info()  { echo "${bold}${green}==>${reset} ${bold}$*${reset}"; }
warn()  { echo "${yellow}⚠ $*${reset}"; }
fail()  { echo "${red}✖ $*${reset}" >&2; exit 1; }

# Toutes les stacks : ORDER d'abord, puis les autres dossiers contenant un compose
all_stacks() {
  local s seen=" "
  for s in "${ORDER[@]}"; do
    [[ -f "$STACKS_DIR/$s/compose.yaml" ]] && { echo "$s"; seen+="$s "; }
  done
  for d in "$STACKS_DIR"/*/; do
    s="$(basename "$d")"
    [[ -f "$d/compose.yaml" && "$seen" != *" $s "* ]] && echo "$s"
  done
}

# Stacks demandées (ou toutes si aucune)
pick_stacks() {
  if [[ $# -eq 0 ]]; then all_stacks; return; fi
  local s
  for s in "$@"; do
    [[ -f "$STACKS_DIR/$s/compose.yaml" ]] || fail "Stack inconnue : $s"
    echo "$s"
  done
}

# Exécute "docker compose <args>" dans le dossier d'une stack
compose() {
  local stack="$1"; shift
  [[ -e "$STACKS_DIR/$stack/.env" ]] || fail "$stack/.env manquant → lance d'abord : ./pixobordj.sh setup"
  (cd "$STACKS_DIR/$stack" && docker compose "$@")
}

cmd_setup() {
  [[ -f "$GLOBAL_ENV" ]] || fail "global.env introuvable → cp global.env.example global.env && nano global.env"
  chmod 600 "$GLOBAL_ENV"     # lisible uniquement par toi (mots de passe)
  local s
  for s in $(all_stacks); do
    local target="$STACKS_DIR/$s/.env"
    if [[ -e "$target" && ! -L "$target" ]]; then
      warn "$s/.env est un vrai fichier (pas un lien) → renommé en .env.bak"
      mv "$target" "$target.bak"
    fi
    ln -sfn ../global.env "$target"
    echo "  $s/.env → ../global.env"
  done
  # dossiers de données des conteneurs non-root : créés par toi, sinon Docker les crée en root
  mkdir -p "$STACKS_DIR/filebrowser/data"
  info "Liens créés."
}

cmd_up() {
  local s
  for s in $(pick_stacks "$@"); do info "up $s"; compose "$s" up -d --remove-orphans; done
}

cmd_down() {
  # Ordre inverse pour arrêter proprement
  local list; mapfile -t list < <(pick_stacks "$@")
  local i
  for (( i=${#list[@]}-1; i>=0; i-- )); do info "down ${list[i]}"; compose "${list[i]}" down; done
}

cmd_restart() {
  local s
  for s in $(pick_stacks "$@"); do info "restart $s"; compose "$s" restart; done
}

cmd_update() {
  local s
  for s in $(pick_stacks "$@"); do
    info "update $s"
    compose "$s" pull --ignore-buildable          # images téléchargées
    compose "$s" build --pull                     # images construites ici (ex. prieres)
    compose "$s" up -d --remove-orphans
  done
  info "Nettoyage des anciennes images"
  docker image prune -f
}

cmd_ps() {
  local s
  for s in $(pick_stacks "$@"); do info "$s"; compose "$s" ps; done
}

cmd_logs() {
  [[ $# -eq 1 ]] || fail "Usage : ./pixobordj.sh logs <stack>"
  compose "$1" logs -f --tail=100
}

usage() { sed -n '3,17p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

action="${1:-}"; shift || true
case "$action" in
  setup)   cmd_setup ;;
  up)      cmd_up "$@" ;;
  down)    cmd_down "$@" ;;
  restart) cmd_restart "$@" ;;
  update)  cmd_update "$@" ;;
  ps)      cmd_ps "$@" ;;
  logs)    cmd_logs "$@" ;;
  list)    all_stacks ;;
  *)       usage ;;
esac
