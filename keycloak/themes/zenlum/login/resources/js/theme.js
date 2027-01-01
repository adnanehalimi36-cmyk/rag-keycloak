"use strict";
// Reprend le mode choisi dans l'application (app/web/static/theme.js). Le cookie n'est
// visible ici que si Keycloak et l'application partagent le même nom d'hôte ; sinon, mode clair.
if (/(?:^|;\s*)zenlum_theme=dark(?:;|$)/.test(document.cookie)) {
  document.documentElement.dataset.theme = "dark";
  document.documentElement.classList.add("pf-v5-theme-dark");
}
