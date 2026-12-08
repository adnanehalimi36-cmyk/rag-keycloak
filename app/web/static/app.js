"use strict";
// Aucune donnée n'est injectée via innerHTML : tout passe par textContent (pas de XSS).

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined && text !== null) e.textContent = text;
  return e;
}

const DECISIONS = {
  reponse_contexte_autorise: "Contexte : documents autorisés uniquement",
  refus_aucun_document_autorise: "Aucun document autorisé : le modèle n'a pas été appelé",
  reponse_apres_blocage_garde_fou: "Le garde-fou a bloqué des fragments non autorisés",
  reponse_sans_controle_baseline: "Baseline SANS contrôle : des fuites sont possibles",
};

function renderResult(data) {
  const card = el("article", "card result" + (data.strategy === "baseline" ? " unsafe" : ""));
  card.appendChild(el("h3", null, data.strategy_label));
  card.appendChild(el("p", "answer", data.answer));

  const meta = el("div", "meta");
  meta.appendChild(el("span", "chip", DECISIONS[data.decision] || data.decision));
  if (data.removed_count) meta.appendChild(el("span", "chip warn", data.removed_count + " document(s) retiré(s) après la recherche"));
  if (data.guard_violations) meta.appendChild(el("span", "chip danger", data.guard_violations + " fragment(s) bloqué(s) par le garde-fou"));
  const t = data.timings;
  meta.appendChild(el("span", "chip", `recherche ${t.search_ms} ms · total ${t.total_ms} ms`));
  card.appendChild(meta);

  if (data.sources.length) {
    const list = el("ol", "sources");
    data.sources.forEach((s) => {
      const li = el("li");
      li.appendChild(el("code", null, s.doc_id));
      li.appendChild(document.createTextNode(" " + s.title + " "));
      li.appendChild(el("span", "level small " + s.level.toLowerCase(), s.level));
      list.appendChild(li);
    });
    card.appendChild(el("div", "muted", "Documents fournis au modèle :"));
    card.appendChild(list);
  }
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

const form = document.getElementById("ask-form");
if (form) {
  document.querySelectorAll(".example").forEach((b) =>
    b.addEventListener("click", () => { document.getElementById("question").value = b.textContent; }));

  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const question = document.getElementById("question").value.trim();
    const strategies = [...form.querySelectorAll("input[name=strategy]:checked")].map((i) => i.value);
    const results = document.getElementById("results");
    const btn = document.getElementById("submit");
    if (!question || !strategies.length) return;
    results.replaceChildren(el("p", "muted", "Recherche en cours…"));
    btn.disabled = true;
    try {
      const cards = [];
      for (const s of strategies) {            // séquentiel : latences comparables
        const data = await ask(question, s);
        if (data) cards.push(renderResult(data));
      }
      results.replaceChildren(...cards);
    } catch (e) {
      results.replaceChildren(el("p", "card error", e.message));
    } finally {
      btn.disabled = false;
    }
  });
}

const auditBtn = document.getElementById("load-audit");
if (auditBtn) {
  auditBtn.addEventListener("click", async () => {
    const box = document.getElementById("audit");
    const r = await fetch("/api/audit?limit=30", { credentials: "same-origin" });
    const rows = await r.json();
    if (!r.ok) { box.replaceChildren(el("p", "error", rows.detail)); return; }
    const table = el("table");
    const head = el("tr");
    ["Date (UTC)", "Utilisateur", "Question", "Stratégie", "Documents utilisés", "Retirés", "Décision"]
      .forEach((h) => head.appendChild(el("th", null, h)));
    table.appendChild(head);
    rows.forEach((row) => {
      const tr = el("tr");
      [row.ts.replace("T", " ").slice(0, 19), row.username, row.question, row.strategy,
       JSON.parse(row.context_doc_ids || "[]").join(", "),
       JSON.parse(row.removed_doc_ids || "[]").length, row.decision]
        .forEach((v) => tr.appendChild(el("td", null, String(v))));
      table.appendChild(tr);
    });
    box.replaceChildren(table);
  });
}
