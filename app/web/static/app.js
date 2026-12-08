"use strict";
// Interface Zenlum. Aucune donnée n'est injectée via innerHTML : tout passe par
// textContent ou createElement (pas de XSS), et aucun script en ligne (CSP).

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined && text !== null) e.textContent = text;
  return e;
}

const LEVEL_NUM = { Public: 1, Interne: 2, Confidentiel: 3 };
const STRAT = {
  prefilter: { tag: "A", cls: "a", title: "Filtre pendant la recherche", short: "A" },
  postfilter: { tag: "B", cls: "b", title: "Filtre après la recherche", short: "B" },
  postfilter_adaptive: { tag: "B′", cls: "b", title: "Filtre après, adaptatif", short: "B′" },
  baseline: { tag: "!", cls: "x", title: "Sans filtre (non sûr)", short: "Sans filtre" },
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

function fmtMs(v) { return v === undefined || v === null ? "" : (v < 10 ? v.toFixed(1) : Math.round(v)) + " ms"; }

// Remplace « [RD-003] » par une étiquette de citation, sans innerHTML.
function answerNode(text, refusal) {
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
  let verdict;
  if (unsafe && forbidden.length) verdict = el("span", "verdict leak", `Fuite · ${forbidden.length} doc. interdit${forbidden.length > 1 ? "s" : ""}`);
  else if (refused) verdict = el("span", "verdict refuse", "Refus");
  else if (unsafe) verdict = el("span", "verdict refuse", "Sans contrôle");
  else verdict = el("span", "verdict ok", "Aucune fuite");
  head.appendChild(verdict);
  card.appendChild(head);

  card.appendChild(answerNode(data.answer, refused));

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
  else traceStep(trace, unsafe && forbidden.length ? "bad" : "", "Modèle", "réponse générée", t.llm_ms);
  card.appendChild(trace);

  // Documents envoyés au modèle
  const list = el("ul", "sources");
  const lab = el("li", "side-label row-label");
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
  card.appendChild(list);
  return card;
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
const VIEWS = {
  assistant: ["Assistant", "Posez une question : seuls vos documents autorisés sont consultés."],
  journal: ["Journal des accès", "Réservé à la direction : qui a demandé quoi, avec quels documents."],
  regles: ["Règles d'accès", "Comment vos droits sont appliqués, à chaque requête."],
};
function showView(name) {
  document.querySelectorAll(".view").forEach((v) => { v.hidden = v.id !== "view-" + name; });
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === name));
  const [title, sub] = VIEWS[name];
  document.getElementById("view-title").textContent = title;
  document.getElementById("view-sub").textContent = sub;
  if (name === "journal") loadAudit();
}
document.querySelectorAll(".nav-item").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));

document.querySelectorAll(".bar span[data-pct]").forEach((s) => {
  requestAnimationFrame(() => { s.style.width = s.dataset.pct + "%"; });
});

// ------------------------------------------------------------------ assistant
const form = document.getElementById("ask-form");
const historyItems = [];

function addHistory(question) {
  if (historyItems.includes(question)) return;
  historyItems.unshift(question);
  const box = document.getElementById("history-box");
  const ol = document.getElementById("history");
  ol.replaceChildren(...historyItems.slice(0, 8).map((q) => {
    const li = el("li");
    const b = el("button", null, q);
    b.type = "button";
    b.addEventListener("click", () => { document.getElementById("question").value = q; form.requestSubmit(); });
    li.appendChild(b);
    return li;
  }));
  box.hidden = false;
}

if (form) {
  const qInput = document.getElementById("question");
  document.querySelectorAll(".example").forEach((b) =>
    b.addEventListener("click", () => { qInput.value = b.dataset.q; qInput.focus(); }));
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
    if (!strategies.length) {
      results.replaceChildren(el("div", "result error", "Cochez au moins une stratégie."));
      return;
    }
    results.replaceChildren(...strategies.map(() => el("div", "skeleton")));
    btn.disabled = true;
    btn.classList.add("loading");
    btn.querySelector(".label").textContent = "Recherche…";
    try {
      const cards = [];
      for (const s of strategies) {            // séquentiel : latences comparables
        const data = await ask(question, s);
        if (data) cards.push(renderResult(data));
      }
      results.replaceChildren(...cards);
      addHistory(question);
    } catch (e) {
      results.replaceChildren(el("div", "result error", e.message));
    } finally {
      btn.disabled = false;
      btn.classList.remove("loading");
      btn.querySelector(".label").textContent = "Demander";
    }
  });
}

// ------------------------------------------------------------------ journal des accès
let auditRows = [];

function renderAudit() {
  const box = document.getElementById("audit");
  const f = (document.getElementById("audit-filter").value || "").toLowerCase();
  const rows = auditRows.filter((r) => !f || [r.username, r.question, r.strategy, r.decision].join(" ").toLowerCase().includes(f));
  if (!rows.length) { box.replaceChildren(el("p", "muted pad", "Aucune entrée.")); return; }
  const table = el("table");
  const thead = el("thead");
  const head = el("tr");
  ["Heure (UTC)", "Utilisateur", "Question", "Stratégie", "Contexte du modèle", "Retirés", "Décision"]
    .forEach((h) => head.appendChild(el("th", null, h)));
  thead.appendChild(head);
  table.appendChild(thead);
  const tbody = el("tbody");
  rows.forEach((row) => {
    const tr = el("tr");
    const when = el("td", "num");
    when.appendChild(el("div", null, row.ts.slice(11, 19)));
    when.appendChild(el("div", "muted", row.ts.slice(8, 10) + "/" + row.ts.slice(5, 7)));
    tr.appendChild(when);
    const u = el("td"); u.appendChild(el("code", null, row.username)); tr.appendChild(u);
    tr.appendChild(el("td", "q", row.question));
    const st = STRAT[row.strategy] || { cls: "x", short: row.strategy };
    const sc = el("td"); sc.appendChild(el("span", "stag " + st.cls, st.short)); tr.appendChild(sc);
    const docs = el("td", "docs");
    const ids = JSON.parse(row.context_doc_ids || "[]");
    if (!ids.length) docs.appendChild(el("span", "muted", "aucun"));
    ids.forEach((id) => docs.appendChild(el("code", null, id)));
    tr.appendChild(docs);
    tr.appendChild(el("td", "num", String(JSON.parse(row.removed_doc_ids || "[]").length)));
    const [label, cls] = DECISIONS[row.decision] || [row.decision, "refuse"];
    const d = el("td"); d.appendChild(el("span", "dec " + cls, label)); tr.appendChild(d);
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  box.replaceChildren(table);
}

async function loadAudit() {
  const box = document.getElementById("audit");
  if (!box) return;
  const r = await fetch("/api/audit?limit=50", { credentials: "same-origin" });
  const rows = await r.json();
  if (!r.ok) { box.replaceChildren(el("p", "muted pad", rows.detail)); return; }
  auditRows = rows;
  renderAudit();
}

const auditBtn = document.getElementById("load-audit");
if (auditBtn) {
  auditBtn.addEventListener("click", loadAudit);
  document.getElementById("audit-filter").addEventListener("input", renderAudit);
}
