"use strict";
// Interface Zenlum. Aucune donnée n'est injectée via innerHTML : tout passe par
// textContent ou createElement (pas de XSS), et aucun script en ligne (CSP).

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined && text !== null) e.textContent = text;
  return e;
}

// Icônes tracées en SVG par le script (aucune image externe).
const ICONS = {
  ok: ["M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z", "M8.5 12l2.5 2.5 4.5-5"],
  leak: ["M12 4l9 16H3z", "M12 10v4.5", "M12 17.200v.1"],
  refuse: ["M6 11h12v9H6z", "M8.5 11V8a3.5 3.5 0 017 0v3"],
};
function icon(name) {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  ICONS[name].forEach((d) => {
    const path = document.createElementNS(NS, "path");
    path.setAttribute("d", d);
    svg.appendChild(path);
  });
  return svg;
}
// Couleur d'avatar stable pour un même compte.
function avatar(username) {
  const n = [...username].reduce((a, c) => a + c.charCodeAt(0), 0) % 6;
  return el("span", "avatar small a" + n, username[0].toUpperCase());
}
function plural(n, word) { return `${n} ${word}${n > 1 ? "s" : ""}`; }

const LEVEL_NUM = { Public: 1, Interne: 2, Confidentiel: 3 };
const STRAT = {
  prefilter: { tag: "A", cls: "a", title: "Filtre pendant la recherche", brief: "Filtre pendant", short: "A" },
  postfilter: { tag: "B", cls: "b", title: "Filtre après la recherche", brief: "Filtre après", short: "B" },
  postfilter_adaptive: { tag: "B′", cls: "b", title: "Filtre après, adaptatif", brief: "Adaptatif", short: "B′" },
  baseline: { tag: "!", cls: "x", title: "Sans filtre (non sûr)", brief: "Sans filtre", short: "Sans filtre" },
};
// Qui a écrit la réponse : un LLM (son nom est affiché) ou le lecteur, qui cite sans rédiger
const AUTHOR_WORDS = {
  lecteur: "passage exact du document, cité tel quel",
  refus: "aucune réponse trouvée dans ces documents",
  "extractive-trained": "passage exact du document, cité tel quel",
};
const DECISIONS = {
  reponse_contexte_autorise: ["Contexte autorisé", "ok"],
  refus_aucun_document_autorise: ["Refus", "refuse"],
  reponse_apres_blocage_garde_fou: ["Bloqué par le garde-fou", "block"],
  reponse_sans_controle_baseline: ["Sans contrôle", "leak"],
};

// Même règle que policy.py ; sert UNIQUEMENT à signaler visuellement les fuites de la baseline.
function isAuthorized(user, src) {
  const level = LEVEL_NUM[src.level] || 99;
  if (level > (user.clearance || 0)) return false;
  if (level === 1) return true;
  return (src.departments || []).some((d) => (user.departments || []).includes(d));
}

function fmtMs(v) { return v === undefined || v === null ? "" : v >= 1000 ? (v / 1000).toFixed(1).replace(".", ",") + " s" : (v < 10 ? v.toFixed(1) : Math.round(v)) + " ms"; }

// Remplace « [RD-003] » par une étiquette de citation, sans innerHTML.
function answerNode(text, refusal) {
  // Un montant ne doit pas être coupé en fin de ligne : 18 400 000 DH.
  text = text.replace(/(\d) (?=\d{3}\b|DH\b)/g, "$1\u00a0");
  const p = el("p", "answer" + (refusal ? " refusal" : ""));
  const parts = text.split(/(\[[A-Z]{2,3}-\d{3}\])/g);
  parts.forEach((part) => {
    if (/^\[[A-Z]{2,3}-\d{3}\]$/.test(part)) p.appendChild(el("span", "cite", part.slice(1, -1)));
    else if (part) p.appendChild(document.createTextNode(part));
  });
  return p;
}

function traceStep(list, state, label, detail, ms) {
  const li = el("li");
  li.appendChild(el("span", "node " + state));
  const body = el("span");
  body.appendChild(el("b", null, label));
  if (detail) body.appendChild(document.createTextNode(" · " + detail));
  li.appendChild(body);
  li.appendChild(el("span", "ms", ms ? fmtMs(ms) : ""));
  list.appendChild(li);
}

function renderResult(data) {
  const s = STRAT[data.strategy] || { tag: "?", cls: "x", title: data.strategy };
  const user = data.user || {};
  const forbidden = data.sources.filter((src) => !isAuthorized(user, src));
  const unsafe = data.strategy === "baseline";
  const refused = data.decision === "refus_aucun_document_autorise";
  const t = data.timings || {};

  const card = el("article", "result" + (unsafe ? " unsafe" : ""));

  // En-tête : stratégie + verdict
  const head = el("div", "result-head");
  head.appendChild(el("span", "tag " + s.cls, s.tag));
  head.appendChild(el("h3", null, s.title));
  let kind = "ok";
  let words = "Aucune fuite";
  if (unsafe && forbidden.length) { kind = "leak"; words = `Fuite · ${forbidden.length} doc. interdit${forbidden.length > 1 ? "s" : ""}`; }
  else if (refused) { kind = "refuse"; words = "Refus"; }
  else if (unsafe) { kind = "refuse"; words = "Sans contrôle"; }
  const verdict = el("span", "verdict " + kind);
  verdict.appendChild(icon(kind));
  verdict.appendChild(document.createTextNode(words));
  head.appendChild(verdict);
  card.appendChild(head);

  card.appendChild(answerNode(data.answer, refused));
  const detail = el("div", "detail");

  // Chemin suivi par la requête
  const trace = el("ol", "trace");
  const depts = (user.departments || []).join(", ") || "aucun département";
  traceStep(trace, "", "Identité", `${user.username} · ${depts} · habilitation ${user.clearance}`);
  if (data.strategy === "prefilter") {
    traceStep(trace, "", "Recherche Qdrant", "filtre de droits appliqué pendant la recherche", t.search_ms);
  } else if (unsafe) {
    traceStep(trace, "bad", "Recherche Qdrant", "aucun filtre", t.search_ms);
  } else {
    const rounds = t.rounds > 1 ? ` (${t.rounds} passes)` : "";
    traceStep(trace, "", "Recherche Qdrant", `sans filtre${rounds}`, t.search_ms);
    traceStep(trace, data.removed_count ? "warn" : "", "Filtre applicatif",
      `${data.removed_count} document${data.removed_count > 1 ? "s" : ""} retiré${data.removed_count > 1 ? "s" : ""}`, t.filter_ms);
  }
  if (unsafe) traceStep(trace, "bad", "Garde-fou", "désactivé pour la référence");
  else traceStep(trace, data.guard_violations ? "bad" : "", "Garde-fou",
    data.guard_violations ? `${data.guard_violations} bloqué(s)` : `${data.sources.length} document${data.sources.length > 1 ? "s" : ""} revérifié${data.sources.length > 1 ? "s" : ""}, 0 bloqué`);
  if (refused) traceStep(trace, "skip", "Modèle", "non appelé : aucun document autorisé");
  else traceStep(trace, unsafe && forbidden.length ? "bad" : "", data.author === "lecteur" || data.author === "refus" ? "Lecteur" : "LLM",
    AUTHOR_WORDS[data.author] || `réponse rédigée par ${data.author}`, t.llm_ms);
  detail.appendChild(trace);

  // Documents envoyés au modèle
  const list = el("ul", "sources");
  const lab = el("li", "label-caps row-label");
  lab.appendChild(el("span", null, `Contexte du modèle · ${data.sources.length} doc.`));
  lab.appendChild(el("span", "ms", "total " + fmtMs(t.total_ms)));
  list.appendChild(lab);
  if (!data.sources.length) list.appendChild(el("li", "muted", "Aucun document."));
  data.sources.forEach((src) => {
    const bad = forbidden.includes(src);
    const li = el("li", "src" + (bad ? " forbidden" : ""));
    li.appendChild(el("code", null, src.doc_id));
    const title = el("span", "t", (bad ? "Interdit · " : "") + src.title);
    title.title = src.title + " · " + (src.departments || []).join(", ");
    li.appendChild(title);
    li.appendChild(el("span", "lvl " + src.level.toLowerCase(), src.level));
    list.appendChild(li);
  });
  detail.appendChild(list);
  card.appendChild(detail);
  return card;
}

// Vue d'ensemble : un carré par document envoyé au modèle, rouge s'il est interdit.
// Les latences n'y figurent pas : la première requête réveille la base et fausserait la comparaison.
function renderCompare(all) {
  const box = el("section", "compare");
  box.appendChild(el("h2", null, "Documents envoyés au modèle"));
  const list = el("ul");
  all.forEach((data) => {
    const s = STRAT[data.strategy];
    const bad = data.sources.filter((src) => !isAuthorized(data.user || {}, src)).length;
    const li = el("li", bad ? "leak" : "");
    li.appendChild(el("span", "tag " + s.cls, s.tag));
    li.appendChild(el("b", null, s.brief));
    const squares = el("span", "squares");
    data.sources.forEach((src) => {
      const sq = el("i", isAuthorized(data.user || {}, src) ? "" : "bad");
      sq.title = src.doc_id + " · " + src.level;
      squares.appendChild(sq);
    });
    li.appendChild(squares);
    li.appendChild(el("span", "count", bad ? plural(bad, "interdit") : `${plural(data.sources.length, "autorisé")}`));
    list.appendChild(li);
  });
  box.appendChild(list);
  return box;
}

async function ask(question, strategy) {
  const r = await fetch("/api/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    body: JSON.stringify({ question, strategy }),
  });
  if (r.status === 401) { window.location.href = "/auth/login"; return null; }
  const data = await r.json();
  if (!r.ok) throw new Error(data.detail || "Erreur");
  return data;
}

// ------------------------------------------------------------------ navigation
const byId = (id) => document.getElementById(id);
// L'assistant et le profil portent leur propre titre : le bandeau commun y est masqué.
const VIEWS = {
  assistant: null,
  profil: null,
  questions: ["Questions", "Choisissez une question : la réponse s'affiche aussitôt."],
  journal: ["Journal des accès", "Réservé à la direction : qui a demandé quoi, avec quels documents."],
  regles: ["Règles d'accès", "Comment vos droits sont appliqués, à chaque requête."],
};
function showView(name) {
  document.body.dataset.view = name;
  document.querySelectorAll(".view").forEach((v) => { v.hidden = v.id !== "view-" + name; });
  document.querySelectorAll(".nav-item").forEach((b) => {
    const on = b.dataset.view === name;
    b.classList.toggle("active", on);
    if (on) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
  });
  byId("account-btn").classList.toggle("active", name === "profil");
  byId("topbar").hidden = !VIEWS[name];
  if (VIEWS[name]) {
    byId("view-title").textContent = VIEWS[name][0];
    byId("view-sub").textContent = VIEWS[name][1];
  }
  toggleMenu(false);
  window.scrollTo(0, 0);
  if (name === "journal") loadAudit();
  if (name === "profil") renderSession();
}
// Deux temps : la question seule à l'écran (« ask »), puis sa réponse (« answer »).
function setPhase(phase) {
  document.body.dataset.phase = phase;
  byId("ask-stage").hidden = phase !== "ask";
  byId("answer-stage").hidden = phase !== "answer";
  window.scrollTo(0, 0);
}
function newQuestion(keep) {
  showView("assistant");
  setPhase("ask");
  const q = byId("question");
  if (!keep) q.value = "";
  q.focus();
}
document.querySelectorAll(".nav-item").forEach((b) => b.addEventListener("click", () => {
  // Un second clic sur « Assistant » ramène à une question vide.
  if (b.dataset.view === "assistant" && document.body.dataset.view === "assistant") newQuestion();
  else showView(b.dataset.view);
}));
document.querySelectorAll("[data-go]").forEach((b) => b.addEventListener("click", () => {
  if (b.dataset.go === "assistant") newQuestion(); else showView(b.dataset.go);
}));

// ------------------------------------------------------------------ compte : menu et déconnexion
function toggleMenu(open) {
  byId("account-menu").hidden = !open;
  byId("account-btn").setAttribute("aria-expanded", String(open));
}
if (byId("account")) {
  byId("account-btn").addEventListener("click", () => toggleMenu(byId("account-menu").hidden));
  document.addEventListener("click", (ev) => { if (!byId("account").contains(ev.target)) toggleMenu(false); });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !byId("account-menu").hidden) { toggleMenu(false); byId("account-btn").focus(); }
  });
  // Les liens restent de vrais liens : sans script, la déconnexion fonctionne quand même.
  const bye = byId("bye");
  document.querySelectorAll("[data-logout]").forEach((a) => a.addEventListener("click", (ev) => {
    ev.preventDefault();
    toggleMenu(false);
    bye.showModal();
  }));
  byId("bye-stay").addEventListener("click", () => bye.close());
  bye.addEventListener("click", (ev) => { if (ev.target === bye) bye.close(); });
}

// ------------------------------------------------------------------ assistant
const form = document.getElementById("ask-form");
const historyItems = [];
const session = { asked: 0, docs: new Set() };
let run = 0;                                   // seule la dernière demande a le droit de s'afficher

function addHistory(question) {
  const known = historyItems.indexOf(question);
  if (known >= 0) historyItems.splice(known, 1);
  historyItems.unshift(question);
  const box = document.getElementById("history-box");
  const ol = document.getElementById("history");
  // La question affichée en titre n'est pas répétée dans la liste.
  ol.replaceChildren(...historyItems.slice(1, 9).map(historyEntry));
  box.hidden = historyItems.length < 2;
}
function historyEntry(question) {
  const li = el("li");
  const b = el("button", null, question);
  b.type = "button";
  b.addEventListener("click", () => askNow(question));
  li.appendChild(b);
  return li;
}
function askNow(question) {
  byId("question").value = question;
  showView("assistant");
  form.requestSubmit();
}

// Profil : ce qui a été fait depuis l'ouverture de la page (rien n'est enregistré ici).
function renderSession() {
  const box = byId("pf-session");
  const dl = el("dl", "counts");
  [["question" + (session.asked > 1 ? "s posées" : " posée"), session.asked],
    ["document" + (session.docs.size > 1 ? "s consultés" : " consulté"), session.docs.size]].forEach(([label, n]) => {
    const d = el("div");
    d.appendChild(el("dt", null, label));
    d.appendChild(el("dd", null, String(n)));
    dl.appendChild(d);
  });
  const ol = el("ol", "recent");
  ol.replaceChildren(...historyItems.slice(0, 3).map(historyEntry));
  box.replaceChildren(dl, historyItems.length ? ol : el("p", "muted", "Vos prochaines questions apparaîtront ici."));
}

if (form) {
  const qInput = byId("question");
  document.querySelectorAll(".example").forEach((b) => b.addEventListener("click", () => askNow(b.dataset.q)));
  byId("new-question").addEventListener("click", () => newQuestion());
  byId("edit-question").addEventListener("click", () => newQuestion(true));
  qInput.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) { ev.preventDefault(); form.requestSubmit(); }
  });

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const question = qInput.value.trim();
    const strategies = [...form.querySelectorAll("input[name=strategy]:checked")].map((i) => i.value);
    const results = document.getElementById("results");
    const btn = document.getElementById("submit");
    if (!question) { qInput.focus(); return; }
    const warn = byId("ask-error");
    warn.hidden = strategies.length > 0;
    if (!strategies.length) { setPhase("ask"); warn.textContent = "Cochez au moins une stratégie."; return; }
    const mine = ++run;
    byId("asked-question").textContent = question;
    setPhase("answer");
    byId("asked-question").focus({ preventScroll: true });
    results.dataset.n = strategies.length;
    results.replaceChildren(...strategies.map(() => el("div", "skeleton")));
    btn.disabled = true;
    btn.classList.add("loading");
    btn.querySelector(".label").textContent = "Recherche…";
    try {
      const all = [];
      for (const s of strategies) {            // séquentiel : latences comparables
        const data = await ask(question, s);
        if (mine !== run) return;
        if (data) all.push(data);
      }
      const cards = all.map(renderResult);
      results.replaceChildren(...(all.length > 1 ? [renderCompare(all)] : []), ...cards);
      addHistory(question);
      session.asked += 1;
      all.forEach((d) => d.sources.forEach((s) => session.docs.add(s.doc_id)));
    } catch (e) {
      if (mine === run) results.replaceChildren(el("div", "result error", e.message));
    } finally {
      if (mine !== run) return;
      btn.disabled = false;
      btn.classList.remove("loading");
      btn.querySelector(".label").textContent = "Demander";
    }
  });
}

// ------------------------------------------------------------------ banque de questions
const BANK_PAGE = 12;
let bankAll = [];
let bankShown = BANK_PAGE;

const fold = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

function bankMatches() {
  const terms = fold(document.getElementById("bank-search").value).split(/\s+/).filter(Boolean);
  const dept = document.getElementById("bank-dept").value;
  const level = document.getElementById("bank-level").value;
  return bankAll.filter((q) => (!dept || q.department === dept) && (!level || q.level === level)
    && terms.every((t) => q.folded.includes(t)));
}

function renderBank() {
  const rows = bankMatches();
  document.getElementById("bank-count").textContent = rows.length === bankAll.length
    ? `${plural(bankAll.length, "question")} sur les documents que vous pouvez lire.`
    : `${plural(rows.length, "question")} sur ${bankAll.length}.`;
  const items = rows.slice(0, bankShown).map((q) => {
    const li = el("li");
    const b = el("button");
    b.type = "button";
    b.appendChild(el("span", "bank-q", q.question));
    b.appendChild(el("span", "bank-dept", q.department));
    b.appendChild(el("span", "lvl " + q.level.toLowerCase(), q.level));
    b.addEventListener("click", () => askNow(q.question));
    li.appendChild(b);
    return li;
  });
  if (!items.length) items.push(el("li", "muted pad", "Aucune question ne correspond à ces filtres."));
  document.getElementById("bank-list").replaceChildren(...items);
  document.getElementById("bank-more").hidden = rows.length <= bankShown;
  document.getElementById("bank-random").disabled = !rows.length;
}

async function loadBank() {
  const box = document.getElementById("bank");
  if (!box) return;
  const r = await fetch("/api/questions", { credentials: "same-origin" });
  if (!r.ok) return;
  bankAll = (await r.json()).map((q) => ({ ...q, folded: fold(q.question) }));
  if (!bankAll.length) { byId("bank-none").hidden = false; return; }   // aucun document lisible
  box.hidden = false;
  byId("bank-jump-label").textContent = `Choisir parmi ${bankAll.length} questions prêtes`;
  byId("nav-count").textContent = bankAll.length;
  renderReach();
  renderBank();
}

// Profil : nombre de questions par niveau de confidentialité.
function renderReach() {
  const counts = Object.keys(LEVEL_NUM).map((name) => [name, bankAll.filter((q) => q.level === name).length]);
  const max = Math.max(...counts.map(([, n]) => n));
  const ul = el("ul", "reach");
  counts.forEach(([name, n]) => {
    const li = el("li");
    li.appendChild(el("span", null, name));
    const bar = el("span", "bar");
    const fill = el("i", "l" + LEVEL_NUM[name]);
    fill.style.width = (100 * n) / max + "%";
    bar.appendChild(fill);
    li.appendChild(bar);
    li.appendChild(el("b", null, String(n)));
    ul.appendChild(li);
  });
  byId("pf-questions").replaceChildren(ul);
}

if (form) {
  ["bank-search", "bank-dept", "bank-level"].forEach((id) =>
    document.getElementById(id).addEventListener("input", () => { bankShown = BANK_PAGE; renderBank(); }));
  document.getElementById("bank-more").addEventListener("click", () => { bankShown += 4 * BANK_PAGE; renderBank(); });
  document.getElementById("bank-random").addEventListener("click", () => {
    const rows = bankMatches();
    askNow(rows[Math.floor(Math.random() * rows.length)].question);
  });
  loadBank();
}

// ------------------------------------------------------------------ journal des accès
let auditRows = [];

function renderAudit() {
  const box = document.getElementById("audit");
  const f = (document.getElementById("audit-filter").value || "").toLowerCase();
  const rows = auditRows.filter((r) => !f || [r.username, r.question, r.strategy, r.decision].join(" ").toLowerCase().includes(f));
  if (!rows.length) { box.replaceChildren(el("p", "muted pad", "Aucune entrée.")); return; }
  const table = el("table", "log");
  const thead = el("thead");
  const head = el("tr");
  ["Heure (UTC)", "Utilisateur", "Question", "Stratégie", "Contexte du modèle", "Retirés", "Décision"]
    .forEach((h) => head.appendChild(el("th", null, h)));
  thead.appendChild(head);
  table.appendChild(thead);
  const tbody = el("tbody");
  rows.forEach((row) => {
    const tr = el("tr");
    const when = el("td", "when");
    when.appendChild(el("div", null, row.ts.slice(11, 19)));
    when.appendChild(el("div", "muted", row.ts.slice(8, 10) + "/" + row.ts.slice(5, 7)));
    tr.appendChild(when);
    const u = el("td", "user"); u.appendChild(avatar(row.username)); u.appendChild(el("code", null, row.username)); tr.appendChild(u);
    tr.appendChild(el("td", "q", row.question));
    const st = STRAT[row.strategy] || { cls: "x", short: row.strategy };
    const sc = el("td", "strat"); sc.appendChild(el("span", "stag " + st.cls, st.short)); tr.appendChild(sc);
    const docs = el("td", "docs");
    const ids = JSON.parse(row.context_doc_ids || "[]");
    if (!ids.length) docs.appendChild(el("span", "muted", "aucun"));
    ids.forEach((id) => docs.appendChild(el("code", null, id)));
    tr.appendChild(docs);
    tr.appendChild(el("td", "removed", String(JSON.parse(row.removed_doc_ids || "[]").length)));
    const [label, cls] = DECISIONS[row.decision] || [row.decision, "refuse"];
    const d = el("td", "decision"); d.appendChild(el("span", "dec " + cls, label)); tr.appendChild(d);
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  box.replaceChildren(table);
}

function renderTiles() {
  const box = document.getElementById("audit-tiles");
  const count = (decision) => auditRows.filter((r) => r.decision === decision).length;
  const tiles = [
    ["Accès affichés", auditRows.length, ""],
    ["Contexte autorisé", count("reponse_contexte_autorise"), "ok"],
    ["Refus sans document", count("refus_aucun_document_autorise"), ""],
    ["Sans contrôle (démo)", count("reponse_sans_controle_baseline"), "leak"],
  ];
  box.replaceChildren(...tiles.map(([label, n, cls]) => {
    const d = el("div", cls);
    d.appendChild(el("dt", null, label));
    d.appendChild(el("dd", null, String(n)));
    return d;
  }));
  box.hidden = false;
}

async function loadAudit() {
  const box = document.getElementById("audit");
  if (!box) return;
  const r = await fetch("/api/audit?limit=50", { credentials: "same-origin" });
  const rows = await r.json();
  if (!r.ok) { box.replaceChildren(el("p", "muted pad", rows.detail)); return; }
  auditRows = rows;
  renderTiles();
  renderAudit();
}

const auditBtn = document.getElementById("load-audit");
if (auditBtn) {
  auditBtn.addEventListener("click", loadAudit);
  document.getElementById("audit-filter").addEventListener("input", renderAudit);
}
