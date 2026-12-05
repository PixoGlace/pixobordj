# Sprite animé pour le tableau (foot / Sixel)

## Dans le tableau en mode terminal
Rien à faire : `raspberry/tableau/terminal.py` utilise ce dossier tel quel.
La mascotte (`homelab/`) s'affiche dans le panneau « Homelab » et le personnage (`frames/`)
se promène dans l'en-tête ; les deux suivent l'état calculé par `etat.decider()` (seuils ci-dessous).
`install-kiosk.sh terminal` installe Pillow, et le dossier arrive sur le Pi avec le reste (rsync).
Voir raspberry/README.md, étape 12.

## Installation sur le Pi (pour les essais ci-dessous)
    sudo apt install python3-pil      # ou: pip install pillow

## Tester dans foot
    python3 sprite.py idle
    python3 sprite.py walk --flip
    python3 sprite.py run --across
    python3 sprite.py attack --once --row 20 --col 100 --scale 0.5

Animations : idle, walk, run, jump, attack, hurt, slide, die.
Ctrl+C pour arrêter.

## Dans ton tableau (Python)
    from sprite import load
    frames = load('idle', scale=0.5)          # liste de chaînes Sixel, encodées une fois
    sys.stdout.write(f'\x1b[{row};{col}H' + frames[i % len(frames)])

Le sprite est transparent (Sixel P2=1) : le fond du terminal ou du panneau se voit
derrière. Redessine-le APRÈS le reste de l'écran à chaque tick, sinon le texte
l'écrase. Avec Textual, utilise plutôt le paquet `textual-image` (support Sixel).

# Mascotte homelab (état global)

    python3 etat.py --demo                 # voir les 6 états défiler
    python3 etat.py --row 2 --col 150      # en vrai, mis à jour toutes les 5 s
    python3 etat.py --json                 # état seul, pour ton tableau

| État    | Quand                                                          |
|---------|----------------------------------------------------------------|
| dead    | aucun conteneur ne tourne, ou Docker ne répond pas             |
| warn    | un conteneur arrêté/unhealthy, disque ≥ 95 %, temp ≥ 78 °C     |
| update  | apt / dpkg en cours                                            |
| load    | CPU ≥ 80 %, charge ≥ 1 par cœur, ou temp ≥ 70 °C               |
| sleep   | entre 0 h et 6 h si CPU < 15 %                                 |
| ok      | tout le reste                                                  |

Seuils modifiables en haut de etat.py (SEUILS). Disques surveillés :
    DISQUES=/,/media python3 etat.py

Docker : lit /var/run/docker.sock, ou DOCKER_HOST=tcp://socket-proxy:2375
(ton conteneur socket-proxy convient, il suffit d'autoriser CONTAINERS=1).

Le dessin est généré par mascotte.py : modifie les couleurs ou ajoute un
état puis relance `python3 mascotte.py`.
