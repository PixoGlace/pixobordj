/* =====================================================================
   HOMEPAGE — mascotte et personnage PixoBordj dans le bandeau du haut
   Chargé automatiquement par Homepage (config/custom.js).
   Images : /images/sprites/ = copie de animation/frames et animation/homelab du dépôt.
   L'état vient de Homepage lui-même : l'état Docker de chaque service qui a
   « container: » et « server: » dans services.yaml.
   shortcut: règles recopiées d'animation/etat.py et du tableau du Pi (HERO, FPS) ; ici pas d'état
   « load » ni « update » (CPU et apt non lus) — à changer aux mêmes endroits.
   ===================================================================== */
(() => {
  const DIR = "/images/sprites";
  const HERO = { ok: "walk", sleep: "idle", warn: "hurt", dead: "die" };
  const FPS = { idle: 5, walk: 9, hurt: 8, die: 5, ok: 4, warn: 5, dead: 4, sleep: 3 };
  const SPEED = 40;                                   // px par seconde quand il marche
  let SP = null, STATE = "ok";

  const json = async (url) => {
    const r = await fetch(url, { cache: "no-store" });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  };

  // [conteneur, serveur] de tous les services, groupes imbriqués compris
  function containers(groups, out = []) {
    for (const g of groups || []) {
      for (const s of g.services || []) if (s.container && s.server) out.push([s.container, s.server]);
      containers(g.groups, out);
    }
    return out;
  }

  async function readState() {
    try {
      const list = containers(await json("/api/services"));
      const all = await Promise.all(list.map(([c, s]) =>
        json(`/api/docker/status/${encodeURIComponent(c)}/${encodeURIComponent(s)}`).catch(() => null)));
      const known = all.filter(Boolean);
      const bad = known.filter((d) => d.status !== "running" || d.health === "unhealthy").length;
      STATE = known.length && bad === known.length ? "dead"
        : bad ? "warn"
        : new Date().getHours() < 6 ? "sleep" : "ok";
    } catch (e) { /* API de Homepage injoignable : on garde l'état précédent */ }
  }

  // La scène se place entre les widgets de gauche (logo, Glances) et ceux de droite (date, météo).
  // Homepage (React) peut redessiner le bandeau : on la remet si elle a disparu.
  function scene() {
    let el = document.getElementById("pb-scene");
    if (el) return el;
    const right = document.getElementById("information-widgets-right");
    if (!right) return null;
    el = document.createElement("div");
    el.id = "pb-scene";
    el.innerHTML = '<img id="pb-hero" alt=""><img id="pb-mascot" alt="">';
    right.before(el);
    return el;
  }

  const show = (img, src) => { if (img.getAttribute("src") !== src) img.src = src; };

  function draw(t) {
    const el = scene();
    if (!el) return;
    const hero = el.querySelector("#pb-hero"), mascot = el.querySelector("#pb-mascot");
    const anim = HERO[STATE], n = SP.hero[anim];
    if (anim !== SP.anim) { SP.anim = anim; SP.t0 = t; }
    let i = Math.floor((t - SP.t0) * FPS[anim]);
    if (anim === "die") i = Math.min(i, n - 1);         // tombe une fois et reste au sol
    const room = Math.max(0, el.clientWidth - hero.offsetWidth - mascot.offsetWidth - 16);
    if (anim === "walk" && SP.last != null) {          // marche, demi-tour au bord de la scène
      SP.x += SP.dir * SPEED * (t - SP.last);
      if (SP.x < 0 || SP.x > room) { SP.dir = -SP.dir; SP.x = Math.max(0, Math.min(room, SP.x)); }
    }
    SP.last = t;
    show(hero, `${DIR}/frames/${anim}_${i % n}.png`);
    hero.style.transform = `translateX(${SP.x.toFixed(1)}px) scaleX(${SP.dir})`;
    show(mascot, `${DIR}/homelab/${STATE}_${Math.floor(t * FPS[STATE]) % SP.mascot[STATE]}.png`);
  }

  (async () => {
    try {
      const [h, m] = await Promise.all([json(`${DIR}/frames/anims.json`), json(`${DIR}/homelab/anims.json`)]);
      SP = { hero: h.anims, mascot: m.anims, x: 0, dir: 1, anim: null, t0: 0, last: null };
    } catch (e) { return; }                            // images absentes : Homepage reste tel quel
    for (const [d, anims] of [["frames", SP.hero], ["homelab", SP.mascot]])   // préchargement : pas de clignotement
      for (const [a, n] of Object.entries(anims)) for (let i = 0; i < n; i++) new Image().src = `${DIR}/${d}/${a}_${i}.png`;
    readState();
    setInterval(readState, 30000);
    (function loop() { draw(performance.now() / 1000); setTimeout(loop, 1000 / 12); })();
  })();
})();
