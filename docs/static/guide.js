// PixoBordj — script commun aux pages du guide (thème, copie des commandes, sommaire, progression)
const root = document.documentElement;
const toggle = document.querySelector(".theme-toggle");

function applyTheme(theme) {
    const dark = theme === "dark";
    root.dataset.theme = dark ? "dark" : "light";
    document.querySelector("#theme-color")?.setAttribute("content", dark ? "#0f172a" : "#f7f7f5");
    if (!toggle) return;
    toggle.setAttribute("aria-pressed", String(dark));
    toggle.setAttribute("aria-label", dark ? "Activer le thème clair" : "Activer le thème sombre");
    toggle.querySelector(".theme-toggle-icon").textContent = dark ? "☼" : "☾";
}
applyTheme(root.dataset.theme);
toggle?.addEventListener("click", () => {
    const next = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("pixoglace-theme", next); } catch (e) {}   // même clé que pixoglace.github.io
    applyTheme(next);
});

// Tes adresses : chaque IP du guide est remplacée par la tienne, partout (gardé dans ce navigateur seulement)
const FIELDS = {   // clé : [libellé, valeur du guide, où la trouver]
    box: ["Box", "192.168.1.254", "Passerelle par défaut du PC : ipconfig (Windows), ip route (Linux), netstat -rn (macOS)."],
    pi: ["Raspberry Pi", "192.168.1.87", "L'adresse réservée au Pi dans la box (étape Installer le système)."],
    pi2: ["Deuxième Pi (écran)", "192.168.1.88", "L'adresse réservée au Pi de l'écran."],
    pve: ["Hôte Proxmox", "192.168.1.10", "L'adresse donnée à Proxmox à l'installation (interface :8006)."],
    gw: ["Passerelle · VM 100", "192.168.1.20", "Caddy, CrowdSec, wg-easy."],
    jf: ["Jellyfin · LXC 101", "192.168.1.21", "Le conteneur Jellyfin du serveur."],
    docker: ["Docker · VM 102", "192.168.1.30", "La VM des stacks Docker."],
};
const LITERAL = { "192.168.1.1": "box" };   // le guide Proxmox écrit la box en .1
Object.entries(FIELDS).forEach(([k, f]) => { LITERAL[f[1]] = k; });
const VKEY = "pixobordj-adresses";
const IPV4 = /^(25[0-5]|2[0-4]\d|1?\d?\d)(\.(25[0-5]|2[0-4]\d|1?\d?\d)){3}$/;
const SVGNS = "http://www.w3.org/2000/svg";
let mine = {};
try { mine = JSON.parse(localStorage.getItem(VKEY) || "{}"); } catch (e) {}
const value = (k) => mine[k] || FIELDS[k][1];

function markAddresses(scope) {
    const walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT, {
        acceptNode: (n) => !n.parentElement.closest("[data-novars], script, style, title, .vars-form, .var")
            && /192\.168\.1\.\d/.test(n.data) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT,
    });
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach((n) => {
        const svg = n.parentElement.namespaceURI === SVGNS;
        const frag = document.createDocumentFragment();
        let last = 0;
        n.data.replace(/192\.168\.1\.(\d{1,3})(?!\d)/g, (ip, host, at) => {
            frag.append(n.data.slice(last, at));
            const el = svg ? document.createElementNS(SVGNS, "tspan") : document.createElement("span");
            el.setAttribute("class", "var");
            if (LITERAL[ip]) el.setAttribute("data-var", LITERAL[ip]);
            else el.setAttribute("data-host", host);      // autre adresse du réseau : suit le réseau de la box
            el.textContent = ip;
            frag.append(el);
            last = at + ip.length;
            return ip;
        });
        frag.append(n.data.slice(last));
        n.replaceWith(frag);
    });
}

function renderAddresses() {
    const net = value("box").split(".").slice(0, 3).join(".");
    document.querySelectorAll("[data-var]").forEach((el) => {
        el.textContent = value(el.getAttribute("data-var"));
        el.classList.toggle("is-mine", Boolean(mine[el.getAttribute("data-var")]));
    });
    document.querySelectorAll("[data-host]").forEach((el) => {
        el.textContent = `${net}.${el.getAttribute("data-host")}`;
        el.classList.toggle("is-mine", Boolean(mine.box));
    });
}

document.querySelectorAll(".vars-form").forEach((form) => {
    const grid = form.querySelector(".vars-fields");
    form.dataset.fields.split(",").forEach((k) => {
        const [label, def, hint] = FIELDS[k];
        const field = document.createElement("div");
        field.className = "var-field";
        field.innerHTML = `<label for="var-${k}">${label}</label>
            <input id="var-${k}" data-key="${k}" inputmode="decimal" autocomplete="off" spellcheck="false" placeholder="${def}" aria-describedby="hint-${k}">
            <small id="hint-${k}">${hint}</small>`;
        const input = field.querySelector("input");
        input.value = mine[k] || "";
        input.addEventListener("input", () => {
            const v = input.value.trim();
            const ok = !v || IPV4.test(v);
            input.setAttribute("aria-invalid", String(!ok));
            if (!ok) return;
            if (v) mine[k] = v; else delete mine[k];
            try { localStorage.setItem(VKEY, JSON.stringify(mine)); } catch (e) {}
            renderAddresses();
        });
        grid.append(field);
    });
    form.querySelector(".vars-reset")?.addEventListener("click", () => {
        mine = {};
        try { localStorage.removeItem(VKEY); } catch (e) {}
        form.querySelectorAll("input").forEach((i) => { i.value = ""; i.removeAttribute("aria-invalid"); });
        renderAddresses();
    });
});

const main = document.querySelector("main");
if (main) { markAddresses(main); renderAddresses(); }

// Schémas : intégrés dans la page pour que leurs adresses suivent aussi (en file://, l'image reste telle quelle)
document.querySelectorAll(".figure-schema img").forEach(async (img) => {
    try {
        const res = await fetch(img.src);
        if (!res.ok) return;
        const svg = new DOMParser().parseFromString(await res.text(), "image/svg+xml").documentElement;
        if (svg.nodeName !== "svg") return;
        svg.setAttribute("aria-label", img.alt);
        svg.removeAttribute("width"); svg.removeAttribute("height");
        img.replaceWith(svg);
        markAddresses(svg);
        renderAddresses();
    } catch (e) {}
});

// Bouton « Copier » sur chaque bloc de commandes (sans les commentaires)
document.querySelectorAll(".terminal-card").forEach((card) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "copy-button";
    button.textContent = "Copier";
    card.querySelector(".terminal-bar").append(button);
    button.addEventListener("click", async () => {
        const pre = card.querySelector("pre").cloneNode(true);
        pre.querySelectorAll(".c").forEach((c) => c.remove());
        const text = pre.textContent.split("\n").map((l) => l.trimEnd()).join("\n").trim();
        try { await navigator.clipboard.writeText(text); button.textContent = "Copié ✓"; }
        catch (e) { button.textContent = "Sélectionne le texte"; }
        setTimeout(() => { button.textContent = "Copier"; }, 1600);
    });
});

// Sommaire : chapitre en cours surligné
const links = new Map([...document.querySelectorAll(".toc a")].map((a) => [a.hash.slice(1), a]));
const spy = new IntersectionObserver((entries) => {
    entries.filter((e) => e.isIntersecting).forEach((e) => {
        links.forEach((a) => a.removeAttribute("aria-current"));
        links.get(e.target.id)?.setAttribute("aria-current", "true");
    });
}, { rootMargin: "-20% 0px -70% 0px" });
document.querySelectorAll(".chapter").forEach((ch) => spy.observe(ch));

// Étapes : « J'ai terminé », lien vers la suivante, progression (mémorisée par guide, dans ce navigateur)
const KEY = `pixobordj-guide-done-${document.body.dataset.guide || "page"}`;
let done = [];
try { done = JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (e) {}
const chapters = [...document.querySelectorAll(".chapter")];
const steps = chapters.filter((ch) => !ch.hasAttribute("data-intro") && ch.id !== "depannage");

function refresh() {
    steps.forEach((ch) => {
        const ok = done.includes(ch.id);
        ch.classList.toggle("is-done", ok);
        ch.querySelector(".chapter-num").textContent = ok ? "✓" : ch.dataset.num;
        ch.querySelector(".done-toggle input").checked = ok;
        links.get(ch.id)?.classList.toggle("is-done", ok);
        const bubble = ch.querySelector(".bubble");
        if (bubble) {
            bubble.dataset.text ??= bubble.innerHTML;
            bubble.innerHTML = ok ? "Bien joué, étape terminée ! On passe à la suite ?" : bubble.dataset.text;
        }
    });
    renderAddresses();   // une bulle restaurée garde l'adresse affichée au moment de la copie
    const n = steps.filter((ch) => done.includes(ch.id)).length;
    const text = document.querySelector("#progress-text");
    if (text) text.textContent = `${n} / ${steps.length} étapes terminées`;
    const bar = document.querySelector("#progress-bar");
    if (bar) bar.style.width = `${steps.length ? (100 * n) / steps.length : 0}%`;
}

// La page Référence se consulte dans le désordre : ni cases ni « étape suivante »
if (document.body.dataset.guide !== "reference") chapters.forEach((ch, i) => {
    const end = document.createElement("div");
    end.className = "step-end";
    if (steps.includes(ch)) {
        ch.dataset.num = ch.querySelector(".chapter-num").textContent;
        const label = document.createElement("label");
        label.className = "done-toggle";
        label.innerHTML = "<input type=\"checkbox\"> J'ai terminé cette étape";
        label.querySelector("input").addEventListener("change", (e) => {
            done = e.target.checked ? [...new Set([...done, ch.id])] : done.filter((id) => id !== ch.id);
            try { localStorage.setItem(KEY, JSON.stringify(done)); } catch (err) {}
            refresh();
            const perso = ch.querySelector(".perso");
            if (perso && e.target.checked) {   // petit saut de joie, puis retour à l'attente
                perso.classList.add("is-happy");
                setTimeout(() => perso.classList.remove("is-happy"), 1350);
            }
        });
        end.append(label);
    }
    const next = chapters[i + 1];
    if (next) {
        const a = document.createElement("a");
        a.className = "next-step";
        a.href = `#${next.id}`;
        a.innerHTML = `Étape suivante : <b>${next.querySelector("h2").textContent} →</b>`;
        end.append(a);
    }
    if (end.children.length) ch.append(end);
});
refresh();

// Barre de lecture
const readingBar = document.querySelector(".reading-bar span");
if (readingBar) {
    addEventListener("scroll", () => {
        const max = document.documentElement.scrollHeight - innerHeight;
        readingBar.style.width = `${max > 0 ? (100 * scrollY) / max : 0}%`;
    }, { passive: true });
}

const year = document.querySelector("#current-year");
if (year) year.textContent = new Date().getFullYear();
