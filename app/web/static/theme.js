"use strict";
// Mode clair ou sombre. Chargé avant la feuille de style : la bonne couleur est là dès le
// premier affichage. Le choix (« dark » ou « light », rien d'autre) est gardé dans un cookie,
// que la page de connexion Keycloak lit aussi quand elle est sur le même hôte.
(() => {
  const root = document.documentElement;
  const isDark = () => root.dataset.theme === "dark";
  const apply = (dark) => {
    root.dataset.theme = dark ? "dark" : "light";
    document.querySelectorAll("[data-theme-toggle]").forEach((b) => {
      b.setAttribute("aria-pressed", String(dark));
      b.title = dark ? "Revenir au mode clair" : "Passer au mode sombre";
    });
  };
  apply(/(?:^|;\s*)zenlum_theme=dark(?:;|$)/.test(document.cookie));

  function toggle(ev) {
    const dark = !isDark();
    document.cookie = `zenlum_theme=${dark ? "dark" : "light"}; path=/; max-age=31536000; samesite=lax`;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!document.startViewTransition || calm) { apply(dark); return; }
    // La nouvelle couleur s'ouvre en cercle depuis le bouton.
    const box = ev.currentTarget.getBoundingClientRect();
    const x = box.left + box.width / 2;
    const y = box.top + box.height / 2;
    const r = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
    document.startViewTransition(() => apply(dark)).ready.then(() => root.animate(
      { clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${r}px at ${x}px ${y}px)`] },
      { duration: 420, easing: "ease-out", pseudoElement: "::view-transition-new(root)" },
    )).catch(() => {});                        // animation ignorée si la page est masquée
  }
  document.addEventListener("DOMContentLoaded", () => {
    apply(isDark());
    document.querySelectorAll("[data-theme-toggle]").forEach((b) => b.addEventListener("click", toggle));
  });
})();
