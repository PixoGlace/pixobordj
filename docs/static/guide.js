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
