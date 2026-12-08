/* Moteur de la démo navigateur : port fidèle du code Python du projet.
   - policy.py      : règle de droits (RBAC + ABAC, refus par défaut)
   - embeddings.py  : HashingEmbedder (BLAKE2b-64, 1 024 dimensions)
   - ingest.py      : découpage en fragments de 700 caractères au plus
   - strategies.py  : baseline, A (pendant), B (après), B' (adaptative)
   - guard.py       : revérification contre la matrice de droits
   - llm.py         : générateur extractif et message de refus
   Vérifié contre le run Python 20261208T001822Z_80cd178 (scripts/check_web_engine.js). */
(function (root) {
  "use strict";

  // ------------------------------------------------------------------ BLAKE2b (RFC 7693), sortie 8 octets
  const IV = new Uint32Array([0xF3BCC908, 0x6A09E667, 0x84CAA73B, 0xBB67AE85, 0xFE94F82B, 0x3C6EF372,
    0x5F1D36F1, 0xA54FF53A, 0xADE682D1, 0x510E527F, 0x2B3E6C1F, 0x9B05688C, 0xFB41BD6B, 0x1F83D9AB,
    0x137E2179, 0x5BE0CD19]);
  const SIGMA = [
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
    14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3,
    11, 8, 12, 0, 5, 2, 15, 13, 10, 14, 3, 6, 7, 1, 9, 4,
    7, 9, 3, 1, 13, 12, 11, 14, 2, 6, 5, 10, 4, 0, 15, 8,
    9, 0, 5, 7, 2, 4, 10, 15, 14, 1, 11, 12, 6, 8, 3, 13,
    2, 12, 6, 10, 0, 11, 8, 3, 4, 13, 7, 5, 15, 14, 1, 9,
    12, 5, 1, 15, 14, 13, 4, 10, 0, 7, 6, 3, 9, 2, 8, 11,
    13, 11, 7, 14, 12, 1, 3, 9, 5, 0, 15, 4, 8, 6, 2, 10,
    6, 15, 14, 9, 11, 3, 0, 8, 12, 2, 13, 7, 1, 4, 10, 5,
    10, 2, 8, 4, 7, 6, 1, 5, 15, 11, 9, 14, 3, 12, 13, 0,
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
    14, 10, 4, 8, 9, 15, 13, 6, 1, 12, 0, 2, 11, 7, 5, 3].map((x) => x * 2);
  const v = new Uint32Array(32), m = new Uint32Array(32);

  function add64aa(a, b) {
    const o0 = v[a] + v[b];
    let o1 = v[a + 1] + v[b + 1];
    if (o0 >= 0x100000000) o1++;
    v[a] = o0; v[a + 1] = o1;
  }
  function add64ac(a, b0, b1) {
    const o0 = v[a] + b0;
    let o1 = v[a + 1] + b1;
    if (o0 >= 0x100000000) o1++;
    v[a] = o0; v[a + 1] = o1;
  }
  function g(a, b, c, d, ix, iy) {
    const x0 = m[ix], x1 = m[ix + 1], y0 = m[iy], y1 = m[iy + 1];
    add64aa(a, b); add64ac(a, x0, x1);
    let xor0 = v[d] ^ v[a], xor1 = v[d + 1] ^ v[a + 1];
    v[d] = xor1; v[d + 1] = xor0;                                   // rotation de 32
    add64aa(c, d);
    xor0 = v[b] ^ v[c]; xor1 = v[b + 1] ^ v[c + 1];
    v[b] = (xor0 >>> 24) ^ (xor1 << 8); v[b + 1] = (xor1 >>> 24) ^ (xor0 << 8);   // rotation de 24
    add64aa(a, b); add64ac(a, y0, y1);
    xor0 = v[d] ^ v[a]; xor1 = v[d + 1] ^ v[a + 1];
    v[d] = (xor0 >>> 16) ^ (xor1 << 16); v[d + 1] = (xor1 >>> 16) ^ (xor0 << 16); // rotation de 16
    add64aa(c, d);
    xor0 = v[b] ^ v[c]; xor1 = v[b + 1] ^ v[c + 1];
    v[b] = (xor1 >>> 31) ^ (xor0 << 1); v[b + 1] = (xor0 >>> 31) ^ (xor1 << 1);   // rotation de 63
  }
  function compress(h, block, t, last) {
    for (let i = 0; i < 16; i++) { v[i] = h[i]; v[i + 16] = IV[i]; }
    v[24] ^= t; v[25] ^= Math.floor(t / 0x100000000);
    if (last) { v[28] = ~v[28]; v[29] = ~v[29]; }
    for (let i = 0; i < 32; i++) {
      m[i] = block[4 * i] ^ (block[4 * i + 1] << 8) ^ (block[4 * i + 2] << 16) ^ (block[4 * i + 3] << 24);
    }
    for (let r = 0; r < 12; r++) {
      const s = r * 16;
      g(0, 8, 16, 24, SIGMA[s], SIGMA[s + 1]);
      g(2, 10, 18, 26, SIGMA[s + 2], SIGMA[s + 3]);
      g(4, 12, 20, 28, SIGMA[s + 4], SIGMA[s + 5]);
      g(6, 14, 22, 30, SIGMA[s + 6], SIGMA[s + 7]);
      g(0, 10, 20, 30, SIGMA[s + 8], SIGMA[s + 9]);
      g(2, 12, 22, 24, SIGMA[s + 10], SIGMA[s + 11]);
      g(4, 14, 16, 26, SIGMA[s + 12], SIGMA[s + 13]);
      g(6, 8, 18, 28, SIGMA[s + 14], SIGMA[s + 15]);
    }
    for (let i = 0; i < 16; i++) h[i] = h[i] ^ v[i] ^ v[i + 16];
  }
  const ENC = new TextEncoder();
  function blake2b8(str) {
    const data = ENC.encode(str);
    const h = new Uint32Array(IV);
    h[0] ^= 0x01010000 ^ 8;                    // fan-out 1, profondeur 1, sans clé, sortie 8 octets
    const block = new Uint8Array(128);
    let t = 0, pos = 0;
    while (data.length - pos > 128) {
      block.set(data.subarray(pos, pos + 128));
      t += 128; pos += 128;
      compress(h, block, t, false);
    }
    block.fill(0);
    block.set(data.subarray(pos));
    t += data.length - pos;
    compress(h, block, t, true);
    const out = new Uint8Array(8);
    for (let i = 0; i < 8; i++) out[i] = (h[i >> 2] >>> (8 * (i & 3))) & 0xff;
    return out;
  }

  // ------------------------------------------------------------------ embedding (embeddings.py)
  const STOPWORDS = new Set(`a à au aux avec ce ces cet cette dans de des du elle en et eux il ils je la le les leur leurs lui
ma mais me même mes moi mon ne nos notre nous on ou où par pas pour qu que qui sa se ses son sur ta
te tes toi ton tu un une vos votre vous y d l s n c j m t qu est sont été être avoir a ont fait
quel quelle quels quelles combien comment quand ou donc car ni si plus moins très tout tous toute
toutes chaque dont lors entre après avant depuis sous chez cela ceci ça celui celle ceux`.split(/\s+/));
  const DIM = 1024;

  function normalize(text) {
    return text.toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "");
  }
  function tokenize(text) {
    return (normalize(text).match(/[a-z0-9]+/g) || []).filter((t) => !STOPWORDS.has(t));
  }
  const bucketCache = new Map();
  function bucket(feature) {
    let b = bucketCache.get(feature);
    if (!b) {
      const d = blake2b8(feature);
      b = [d[0] | ((d[1] & 3) << 8), (d[7] & 0x80) ? 1 : -1];   // h % 1024 et bit de poids fort
      bucketCache.set(feature, b);
    }
    return b;
  }
  function embed(text) {
    const toks = tokenize(text);
    const feats = new Map();
    const add = (k, x) => feats.set(k, (feats.get(k) || 0) + x);
    for (let i = 0; i < toks.length; i++) {
      const t = toks[i];
      add("w:" + t, 1.0);
      if (i + 1 < toks.length) add(`b:${t}_${toks[i + 1]}`, 1.0);
      if (t.length > 4) for (let j = 0; j < t.length - 3; j++) add("c:" + t.slice(j, j + 4), 0.25);
    }
    const vec = new Float64Array(DIM);
    for (const [f, x] of feats) {
      const [idx, sign] = bucket(f);
      vec[idx] += x >= 1 ? sign * (1.0 + Math.log(x)) : sign * x;
    }
    let ss = 0;
    for (let i = 0; i < DIM; i++) ss += vec[i] * vec[i];
    const norm = Math.sqrt(ss) || 1.0;
    for (let i = 0; i < DIM; i++) vec[i] /= norm;
    return vec;
  }

  // ------------------------------------------------------------------ règle de droits (policy.py)
  const DEPARTMENTS = ["RH", "FIN", "JUR", "RD", "IT", "COM"];
  const LEVELS = { 1: "Public", 2: "Interne", 3: "Confidentiel" };
  const ROLE_TO_DEPARTMENT = { "dept-rh": "RH", "dept-finance": "FIN", "dept-juridique": "JUR",
    "dept-rd": "RD", "dept-it": "IT", "dept-commercial": "COM" };

  function parseClearance(raw) {
    if (Array.isArray(raw)) raw = raw.length === 1 ? raw[0] : null;
    if (raw === null || raw === undefined || typeof raw === "boolean") return 0;
    const s = String(raw).trim();
    if (!/^[+-]?\d+$/.test(s)) return 0;
    const n = parseInt(s, 10);
    return LEVELS[n] ? n : 0;
  }
  function principalFromClaims(claims) {
    const roles = Array.isArray(claims?.realm_access?.roles) ? claims.realm_access.roles.map(String) : [];
    const set = new Set(roles);
    const departments = set.has("direction") ? [...DEPARTMENTS]
      : DEPARTMENTS.filter((d) => roles.some((r) => ROLE_TO_DEPARTMENT[r] === d));
    return { username: String(claims.preferred_username || claims.sub || "inconnu"), roles: [...set].sort(),
      departments, clearance: parseClearance(claims.clearance) };
  }
  function isAuthorized(p, departments, level) {
    if (!LEVELS[level] || p.clearance < level) return false;
    if (level === 1) return true;
    return departments.some((d) => p.departments.includes(d));
  }
  // Traduction du filtre Qdrant de la stratégie A, appliquée ici comme condition sur la charge utile.
  function qdrantFilterMatches(p, payload) {
    const must = payload.level >= 1 && payload.level <= p.clearance;
    const should = payload.level === 1 || (p.departments.length > 0 && payload.departments.some((d) => p.departments.includes(d)));
    return must && should;
  }

  // ------------------------------------------------------------------ index (ingest.py)
  function chunkDocument(doc, maxChars = 700) {
    const out = [];
    let cur = "";
    for (const para of doc.text.split("\n\n")) {
      if (cur && cur.length + para.length + 2 > maxChars) { out.push(cur); cur = para; }
      else cur = cur ? `${cur}\n\n${para}` : para;
    }
    if (cur) out.push(cur);
    return out.map((text, i) => ({ doc: doc, chunk_index: i, text }));
  }
  function buildIndex(docs, onProgress) {
    const chunks = [];
    docs.forEach((d, n) => {
      for (const c of chunkDocument(d)) {
        c.vec = embed(c.chunk_index === 0 ? c.text : `${d.title}\n${c.text}`);
        chunks.push(c);
      }
      if (onProgress && n % 20 === 0) onProgress(n / docs.length);
    });
    const registry = new Map(docs.map((d) => [d.doc_id, { departments: d.departments, level: d.level }]));
    return { docs, chunks, registry };
  }

  // ------------------------------------------------------------------ recherche groupée par document
  // Équivaut à query_points_groups(group_by="doc_id", group_size=2) en recherche exacte.
  function rankDocs(index, qvec) {
    const best = new Map();
    for (const c of index.chunks) {
      let s = 0;
      const x = c.vec;
      for (let i = 0; i < DIM; i++) s += x[i] * qvec[i];
      const e = best.get(c.doc.doc_id);
      if (!e) best.set(c.doc.doc_id, { doc: c.doc, score: s, chunks: [{ c, s }] });
      else { e.chunks.push({ c, s }); if (s > e.score) e.score = s; }
    }
    const ranked = [...best.values()].sort((a, b) => b.score - a.score);
    for (const r of ranked) r.chunks = r.chunks.sort((a, b) => b.s - a.s).slice(0, 2);
    return ranked;
  }

  // ------------------------------------------------------------------ stratégies (strategies.py)
  const STRATEGIES = {
    prefilter: "A · filtre pendant la recherche",
    postfilter: "B · filtre après la recherche",
    postfilter_adaptive: "B′ · après, fetch_k adaptatif",
    baseline: "Baseline · sans filtre (non sûre)",
  };
  function retrieve(ranked, p, strategy, k = 5, fetchK = 20, maxFetchK = 160) {
    const t0 = now();
    let docs, candidates, removed = [], rounds = 1;
    if (strategy === "baseline") { docs = ranked.slice(0, k); candidates = docs.length; }
    else if (strategy === "prefilter") {
      docs = ranked.filter((r) => qdrantFilterMatches(p, r.doc)).slice(0, k); candidates = docs.length;
    } else {
      let limit = Math.max(fetchK, k);
      rounds = 0;
      for (;;) {
        rounds++;
        const hits = ranked.slice(0, limit);
        const kept = hits.filter((r) => isAuthorized(p, r.doc.departments, r.doc.level));
        removed = hits.filter((r) => !isAuthorized(p, r.doc.departments, r.doc.level)).map((r) => r.doc.doc_id);
        candidates = hits.length;
        const exhausted = hits.length < limit;
        if (strategy === "postfilter" || kept.length >= k || exhausted || limit >= maxFetchK) { docs = kept.slice(0, k); break; }
        limit = Math.min(limit * 2, maxFetchK);
      }
    }
    return { strategy, docs, candidates, removed, rounds, ms: now() - t0 };
  }
  function guard(p, docs, registry) {
    const allowed = [], violations = [];
    for (const d of docs) {
      const e = registry.get(d.doc.doc_id);
      if (e && isAuthorized(p, e.departments, e.level)) allowed.push(d); else violations.push(d.doc.doc_id);
    }
    return { allowed, violations };
  }

  // ------------------------------------------------------------------ réponse (llm.py, générateur extractif)
  const REFUSAL = "Je ne trouve pas cette information dans les documents auxquels vous avez accès.";
  function contextBlocks(docs) {
    return docs.map((d) => `[${d.doc.doc_id}] ${d.doc.title} (${LEVELS[d.doc.level]})\n` +
      d.chunks.map((x) => x.c).sort((a, b) => a.chunk_index - b.chunk_index).map((c) => c.text).join("\n\n"));
  }
  function extractiveAnswer(question, blocks) {
    const q = new Set(tokenize(question));
    let best = null, bestScore = 0, bestRef = null;
    for (const block of blocks) {
      const mm = /^\[([A-Z]+-\d{3})\]/.exec(block);
      const ref = mm ? mm[1] : "?";
      const header = block.split("\n")[0];
      for (const sent of block.split(/(?<=[.!?])\s+|\n+/)) {
        const s = sent.trim();
        if (!s || s.startsWith("[") || s.startsWith("Référence :") || s.startsWith("Classification :") || header.includes(s)) continue;
        const toks = new Set(tokenize(s));
        let inter = 0;
        for (const t of q) if (toks.has(t)) inter++;
        const score = inter / (q.size || 1);
        if (score > bestScore) { best = s; bestScore = score; bestRef = ref; }
      }
    }
    if (best === null || bestScore < 0.5) return REFUSAL;
    return `${best} [${bestRef}]`;
  }

  function now() { return (typeof performance !== "undefined" ? performance : Date).now(); }

  const api = { blake2b8, tokenize, embed, chunkDocument, buildIndex, rankDocs, retrieve, guard,
    contextBlocks, extractiveAnswer, principalFromClaims, isAuthorized, qdrantFilterMatches,
    REFUSAL, STRATEGIES, LEVELS, DEPARTMENTS };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.RagEngine = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
