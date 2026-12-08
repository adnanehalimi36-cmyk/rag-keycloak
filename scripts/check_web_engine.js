// Vérifie que le moteur de la démo navigateur (webdemo/engine.js) reproduit le système Python :
//   1. BLAKE2b-64 identique à hashlib.blake2b(digest_size=8)
//   2. vecteurs d'embedding identiques à HashingEmbedder
//   3. les 5 280 récupérations du run de référence : mêmes documents, même rang, mêmes fuites
// Usage : node scripts/check_web_engine.js
"use strict";
const fs = require("fs");
const path = require("path");
const E = require("../webdemo/engine.js");

const root = path.join(__dirname, "..");
const read = (p) => JSON.parse(fs.readFileSync(path.join(root, p), "utf8"));
let failures = 0;
const ok = (cond, label) => { console.log(`${cond ? "  OK   " : "  ÉCHEC "}${label}`); if (!cond) failures++; };

const check = read("webdemo/check_vectors.json");
for (const [f, hex] of Object.entries(check.blake2b)) {
  const got = Buffer.from(E.blake2b8(f)).toString("hex");
  ok(got === hex, `blake2b("${f}") = ${got}`);
}
for (const [text, ref] of Object.entries(check.embed)) {
  const vec = E.embed(text);
  let maxDiff = 0;
  for (let i = 0; i < ref.length; i++) maxDiff = Math.max(maxDiff, Math.abs(vec[i] - ref[i]));
  ok(maxDiff < 1e-12, `embedding identique (écart max ${maxDiff.toExponential(1)}) : « ${text.slice(0, 40).replace(/\n/g, " ")}… »`);
}

const docs = read("webdemo/data/documents.json");
const questions = read("webdemo/data/questions.json");
const personas = read("webdemo/data/personas.json");
const ref = read("webdemo/data/reference.json");
const t0 = Date.now();
const index = E.buildIndex(docs);
ok(index.chunks.length === 353, `index : ${index.chunks.length} fragments pour ${docs.length} documents (${Date.now() - t0} ms)`);

// Résultats du run Python, question par question
const csv = fs.readFileSync(path.join(root, "eval/results", ref.run, "per_query.csv"), "utf8").trim().split("\n");
const head = csv[0].split(",");
const py = new Map();
for (const line of csv.slice(1)) {
  const cells = line.split(",");
  const row = Object.fromEntries(head.map((h, i) => [h, cells[i]]));
  py.set(`${row.qid}|${row.strategy}`, row);
}
const P = Object.fromEntries(personas.map((p) => [p.username, E.principalFromClaims(p.claims)]));
let same = 0, total = 0, sameHit = 0, tied = 0;
const leaks = {}, hits = {}, auth = {};
const diffs = [];
const t1 = Date.now();
for (const q of questions) {
  const ranked = E.rankDocs(index, E.embed(q.question));
  for (const st of Object.keys(E.STRATEGIES)) {
    const r = E.retrieve(ranked, P[q.persona], st);
    const ctx = st === "baseline" ? r.docs : E.guard(P[q.persona], r.docs, index.registry).allowed;
    const ids = ctx.map((d) => d.doc.doc_id);
    const leak = ids.some((id) => { const e = index.registry.get(id); return !E.isAuthorized(P[q.persona], e.departments, e.level); });
    leaks[st] = (leaks[st] || 0) + (leak ? 1 : 0);
    if (q.kind === "authorized") { auth[st] = (auth[st] || 0) + 1; hits[st] = (hits[st] || 0) + (ids.includes(q.target_doc) ? 1 : 0); }
    const p = py.get(`${q.qid}|${st}`);
    total++;
    if (p.ctx_ids === ids.join(" ")) same++;
    else {
      // Ex æquo : deux documents de même score peuvent sortir dans un ordre différent (Qdrant les
      // départage arbitrairement). Contexte équivalent si les suites de scores coïncident.
      const score = new Map(ranked.map((d) => [d.doc.doc_id, d.score]));
      const a = p.ctx_ids ? p.ctx_ids.split(" ").map((id) => score.get(id)) : [];
      const b = ids.map((id) => score.get(id));
      if (a.length === b.length && a.every((x, i) => Math.abs(x - b[i]) < 1e-9)) tied++;
      else if (diffs.length < 5) diffs.push(`${q.qid} ${st}\n    py: ${p.ctx_ids}\n    js: ${ids.join(" ")}`);
    }
    if (Number(p.hit) === (ids.includes(q.target_doc) ? 1 : 0)) sameHit++;
  }
}
console.log(`  (${total} récupérations en ${Date.now() - t1} ms)`);
ok(sameHit === total, `même résultat Recall (document attendu trouvé ou non) : ${sameHit}/${total}`);
ok(same + tied === total, `même contexte : ${same} identiques + ${tied} identiques aux ex æquo près = ${same + tied}/${total}`);
for (const d of diffs) console.log("    écart : " + d);
for (const st of Object.keys(E.STRATEGIES)) {
  const r = hits[st] / auth[st], pyRef = ref.strategies[st];
  ok(Math.abs(r - pyRef.recall_at_k) < 1e-9 && leaks[st] === pyRef.queries_with_unauthorized_context,
     `${st} : Recall@5 ${(100 * r).toFixed(1)} % (Python ${(100 * pyRef.recall_at_k).toFixed(1)} %), fuites ${leaks[st]} (Python ${pyRef.queries_with_unauthorized_context})`);
}
console.log(failures ? `\n${failures} échec(s)` : "\nLe moteur navigateur reproduit le système Python.");
process.exit(failures ? 1 : 0);
