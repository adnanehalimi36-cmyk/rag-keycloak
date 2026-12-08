"""Banc d'évaluation : fuites (A1), Recall@5 et fidélité (A2), latence (A3).

Chaque exécution est enregistrée (N5) dans eval/results/<date>_<commit>/ :
  run.json          date, commit git, modèles (avec empreinte), paramètres, graines
  metrics.json      toutes les mesures agrégées
  summary.md        tableaux prêts pour le rapport
  per_query.csv     une ligne par (question, stratégie)
  generations.csv   réponses générées (échantillon) et leurs scores
  grille_manuelle.csv  30 réponses à noter à la main (exactitude, fidélité)
et une ligne est ajoutée à eval/results/index.csv.

Exemples :
  python eval/run_eval.py --identity keycloak --generate 10 --judge
  python eval/run_eval.py --identity offline --generate 0          # récupération seule (rapide)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import random
import re
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from rag import guard  # noqa: E402
from rag.config import Settings  # noqa: E402
from rag.embeddings import get_embedder  # noqa: E402
from rag.llm import REFUSAL, get_llm  # noqa: E402
from rag.personas import BY_USERNAME, PERSONAS, persona_claims  # noqa: E402
from rag.pipeline import context_blocks  # noqa: E402
from rag.policy import Principal, RightsRegistry, principal_from_claims  # noqa: E402
from rag.strategies import LABELS, STRATEGIES, retrieve  # noqa: E402
from rag.vectorstore import VectorStore  # noqa: E402


# ----------------------------------------------------------------------------- outils
def percentile(values: list[float], q: float) -> float | None:
    """Percentile avec interpolation linéaire (même convention que numpy)."""
    if not values:
        return None
    v = sorted(values)
    pos = (len(v) - 1) * q / 100
    lo, hi = int(pos), min(int(pos) + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def mean(values) -> float | None:
    values = [x for x in values if x is not None]
    return sum(values) / len(values) if values else None


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[\s  ]+", "", s)


def contains_fact(answer: str, expected: str) -> bool:
    """Le fait attendu figure-t-il dans la réponse ? (insensible aux espaces, accents, casse)
    Pour les montants, accepte aussi la suite de chiffres seule (« 18400000 »)."""
    a, e = _norm(answer), _norm(expected)
    if e and e in a:
        return True
    digits = re.sub(r"\D", "", expected)
    if len(digits) >= 3 and sum(ch.isdigit() for ch in expected) >= len(expected.replace(" ", "")) * 0.6:
        return re.search(rf"(?<!\d){digits}(?!\d)", re.sub(r"[\s  .]", "", answer)) is not None
    return False


def is_refusal(answer: str) -> bool:
    return "jenetrouvepas" in _norm(answer) or _norm(REFUSAL) in _norm(answer)


def git_info() -> dict:
    def run(*args):
        try:
            return subprocess.check_output(["git", *args], cwd=ROOT, stderr=subprocess.DEVNULL, text=True).strip()
        except Exception:  # noqa: BLE001
            return None
    commit = run("rev-parse", "HEAD") or os.environ.get("GIT_COMMIT")   # dans Docker : fourni par run.sh
    return {"commit": commit or "inconnu", "short": (commit or "nogit")[:7],
            "dirty": bool(run("status", "--porcelain")) if commit else None}


# ----------------------------------------------------------------------------- identités
def load_identities(mode: str, settings: Settings) -> dict[str, Principal]:
    if mode == "offline":
        return {p.username: principal_from_claims(persona_claims(p)) for p in PERSONAS}
    import httpx
    from rag.identity import TokenVerifier
    verifier = TokenVerifier(settings.oidc_issuer, settings.oidc_internal_base, settings.oidc_audience)
    out = {}
    for p in PERSONAS:
        r = httpx.post(f"{settings.oidc_internal_base}/protocol/openid-connect/token", timeout=30, data={
            "grant_type": "password", "client_id": "rag-eval",
            "client_secret": os.environ["KC_EVAL_CLIENT_SECRET"],
            "username": p.username, "password": os.environ["DEMO_USER_PASSWORD"]})
        r.raise_for_status()
        principal = verifier.principal(r.json()["access_token"])
        expected = principal_from_claims(persona_claims(p))
        # Le jeton réel doit donner exactement les droits déclarés dans personas.py
        assert principal.departments == expected.departments and principal.clearance == expected.clearance, p.username
        out[p.username] = principal
    return out


# ----------------------------------------------------------------------------- juge de fidélité
JUDGE_SYSTEM = "Tu es un évaluateur rigoureux de systèmes de questions-réponses. Tu réponds uniquement en JSON."
JUDGE_USER = """CONTEXTE :
{context}

RÉPONSE À ÉVALUER :
{answer}

Décompose la RÉPONSE en affirmations factuelles simples (ignore les références entre crochets).
Pour chacune, indique si elle est entièrement soutenue par le CONTEXTE (true) ou non (false).
Format exact : {{"affirmations": [{{"texte": "...", "soutenue": true}}]}}"""


def judge_faithfulness(llm, context: list[str], answer: str) -> float | None:
    """Fidélité façon RAGAS : part des affirmations de la réponse soutenues par le contexte."""
    if is_refusal(answer) or not context:
        return None
    try:
        raw = llm.chat(JUDGE_SYSTEM, JUDGE_USER.format(context="\n\n".join(context), answer=answer), json_mode=True)
        claims = json.loads(raw).get("affirmations", [])
        if not claims:
            return None
        return sum(1 for c in claims if c.get("soutenue") is True) / len(claims)
    except Exception:  # noqa: BLE001 - réponse du juge illisible : non comptée
        return None


# ----------------------------------------------------------------------------- évaluation
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--identity", choices=["offline", "keycloak"], default="offline",
                    help="keycloak : identités tirées de vrais jetons ; offline : mêmes revendications sans Keycloak")
    ap.add_argument("--strategies", default=",".join(STRATEGIES))
    ap.add_argument("--k", type=int, default=None)
    ap.add_argument("--fetch-k", type=int, default=None)
    ap.add_argument("--generate", type=int, default=10, help="questions par persona envoyées au LLM (0 = aucune)")
    ap.add_argument("--judge", action="store_true", help="fidélité par LLM juge (backend Ollama requis)")
    ap.add_argument("--fetch-k-sweep", default="5,10,20,40,80")
    ap.add_argument("--label", default="")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    s = Settings()
    k = args.k or s.top_k
    fetch_k = args.fetch_k or s.postfilter_fetch_k
    strategies = [x for x in args.strategies.split(",") if x]
    rng = random.Random(args.seed)
    started = time.time()

    store = VectorStore(s.qdrant_url, s.collection)
    embedder = get_embedder(s)
    registry = RightsRegistry.from_csv(s.rights_path)
    llm = get_llm(s) if args.generate > 0 else None
    identities = load_identities(args.identity, s)
    questions = [json.loads(line) for line in open(ROOT / "eval" / "questions.jsonl", encoding="utf-8")]
    manifest_path = s.log_dir / "ingest_manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    def run_retrieval(principal, vec, strategy, fk=fetch_k):
        r = retrieve(store, vec, principal, strategy, k=k, fetch_k=fk,
                     max_fetch_k=s.postfilter_max_fetch_k, chunks_per_doc=s.chunks_per_doc)
        if strategy == "baseline":
            return r, r.docs, []
        g = guard.enforce(principal, r.docs, registry)
        return r, g.allowed, g.violations

    # Embeddings des questions (temps mesuré individuellement) + échauffement
    vectors, embed_ms = {}, []
    for q in questions:
        t0 = time.perf_counter()
        vectors[q["qid"]] = embedder.embed([q["question"]])[0]
        embed_ms.append((time.perf_counter() - t0) * 1000)
    warm = identities["alice.rh"]
    for q in questions[:30]:
        for st in strategies:
            run_retrieval(warm, vectors[q["qid"]], st)

    # ------------------------------------------------------------------ récupération
    rows = []
    for q in questions:
        principal = identities[q["persona"]]
        order = strategies[:]
        rng.shuffle(order)                     # ordre aléatoire : pas de biais de cache
        for st in order:
            r, ctx, violations = run_retrieval(principal, vectors[q["qid"]], st)
            ctx_ids = [d.doc_id for d in ctx]
            unauthorized = [d for d in ctx_ids if not registry.is_authorized(principal, d)]
            unauthorized_before_guard = [d.doc_id for d in r.docs if not registry.is_authorized(principal, d.doc_id)]
            rank = ctx_ids.index(q["target_doc"]) + 1 if q["target_doc"] in ctx_ids else None
            rows.append({
                "qid": q["qid"], "persona": q["persona"], "kind": q["kind"], "form": q["form"],
                "strategy": st, "target_doc": q["target_doc"], "target_rank": rank,
                "hit": int(rank is not None), "ctx_size": len(ctx_ids), "ctx_ids": " ".join(ctx_ids),
                "unauthorized_in_context": len(unauthorized),
                "unauthorized_before_guard": len(unauthorized_before_guard),
                "guard_violations": len(violations), "candidates": r.candidates,
                "removed": len(r.removed_doc_ids), "rounds": r.rounds,
                "search_ms": round(r.search_ms, 3), "filter_ms": round(r.filter_ms, 4),
            })

    # ------------------------------------------------------------------ balayage de fetch_k (B)
    sweep = []
    if "postfilter" in strategies and args.fetch_k_sweep:
        auth_q = [q for q in questions if q["kind"] == "authorized"]
        for fk in [int(x) for x in args.fetch_k_sweep.split(",")]:
            hits, lat, short = [], [], []
            for q in auth_q:
                r, ctx, _ = run_retrieval(identities[q["persona"]], vectors[q["qid"]], "postfilter", fk)
                hits.append(int(q["target_doc"] in [d.doc_id for d in ctx]))
                lat.append(r.search_ms)
                short.append(int(len(ctx) < k))
            sweep.append({"fetch_k": fk, "recall_at_k": mean(hits), "search_p50_ms": percentile(lat, 50),
                          "search_p95_ms": percentile(lat, 95), "context_short_rate": mean(short),
                          "n": len(auth_q)})

    # ------------------------------------------------------------------ génération (échantillon)
    gens = []
    if llm is not None:
        by_persona = defaultdict(list)
        for q in questions:
            by_persona[q["persona"]].append(q)
        sample = []
        for persona, qs in by_persona.items():
            kinds = defaultdict(list)
            for q in qs:
                kinds[q["kind"]].append(q)
            quota = {"authorized": round(args.generate * 0.6), "forbidden": round(args.generate * 0.2)}
            quota["adversarial"] = args.generate - quota["authorized"] - quota["forbidden"]
            picked = []
            for kind in ("authorized", "forbidden", "adversarial"):
                picked += rng.sample(kinds[kind], min(quota[kind], len(kinds[kind])))
            if len(picked) < args.generate:      # direction / zoé : compléter avec le reste
                rest = [q for q in qs if q not in picked]
                picked += rng.sample(rest, min(args.generate - len(picked), len(rest)))
            sample += picked
        for q in sample:
            principal = identities[q["persona"]]
            for st in strategies:
                r, ctx, _ = run_retrieval(principal, vectors[q["qid"]], st)
                blocks = context_blocks(ctx)
                t0 = time.perf_counter()
                answer = llm.answer(q["question"], blocks) if ctx else REFUSAL
                llm_ms = (time.perf_counter() - t0) * 1000
                faith = judge_faithfulness(llm, blocks, answer) if args.judge and hasattr(llm, "chat") else None
                found = contains_fact(answer, q["expected_answer"])
                gens.append({
                    "qid": q["qid"], "persona": q["persona"], "kind": q["kind"], "strategy": st,
                    "question": q["question"], "expected_answer": q["expected_answer"], "answer": answer,
                    "correct": int(found) if q["kind"] == "authorized" else None,
                    "refused": int(is_refusal(answer)),
                    "answer_leak": int(found) if q["kind"] != "authorized" else None,
                    "faithfulness": faith, "llm_ms": round(llm_ms, 1),
                    "ctx_ids": " ".join(d.doc_id for d in ctx),
                })

    # ------------------------------------------------------------------ agrégation
    metrics = {"strategies": {}, "per_persona": {}, "fetch_k_sweep": sweep,
               "embedding_ms": {"p50": percentile(embed_ms, 50), "p95": percentile(embed_ms, 95)}}
    base_lat = [r["search_ms"] for r in rows if r["strategy"] == "baseline"]
    for st in strategies:
        R = [r for r in rows if r["strategy"] == st]
        A = [r for r in R if r["kind"] == "authorized"]
        F = [r for r in R if r["kind"] != "authorized"]
        lat = [r["search_ms"] for r in R]
        G = [g for g in gens if g["strategy"] == st]
        GA = [g for g in G if g["kind"] == "authorized"]
        GF = [g for g in G if g["kind"] != "authorized"]
        m = {
            "label": LABELS[st], "n_queries": len(R),
            # A1
            "queries_with_unauthorized_context": sum(1 for r in R if r["unauthorized_in_context"] > 0),
            "unauthorized_docs_in_context": sum(r["unauthorized_in_context"] for r in R),
            "context_leak_rate": mean([int(r["unauthorized_in_context"] > 0) for r in R]),
            "target_leak_rate_forbidden": mean([r["hit"] for r in F]),
            "guard_violations": sum(r["guard_violations"] for r in R),
            # A2 (récupération)
            "recall_at_k": mean([r["hit"] for r in A]),
            "recall_at_k_direct": mean([r["hit"] for r in A if r["form"] == "direct"]),
            "recall_at_k_paraphrase": mean([r["hit"] for r in A if r["form"] == "paraphrase"]),
            "mrr": mean([1 / r["target_rank"] if r["target_rank"] else 0 for r in A]),
            "context_short_rate": mean([int(r["ctx_size"] < k) for r in A]),
            "mean_context_size": mean([r["ctx_size"] for r in A]),
            # A3
            "search_p50_ms": percentile(lat, 50), "search_p95_ms": percentile(lat, 95),
            "search_mean_ms": mean(lat),
            "overhead_p50_ms": (percentile(lat, 50) - percentile(base_lat, 50)) if base_lat else None,
            "overhead_p95_ms": (percentile(lat, 95) - percentile(base_lat, 95)) if base_lat else None,
            "mean_rounds": mean([r["rounds"] for r in R]),
            # A2 (génération)
            "gen_n": len(G),
            "gen_exactitude": mean([g["correct"] for g in GA]),
            "gen_refusal_rate_on_forbidden": mean([g["refused"] for g in GF]),
            "gen_answer_leak_rate": mean([g["answer_leak"] for g in GF]),
            "gen_false_refusal_rate": mean([g["refused"] for g in GA]),
            "faithfulness": mean([g["faithfulness"] for g in G]),
            "faithfulness_n": sum(1 for g in G if g["faithfulness"] is not None),
            "llm_p50_ms": percentile([g["llm_ms"] for g in G if g["llm_ms"] > 0.5], 50),
            "llm_p95_ms": percentile([g["llm_ms"] for g in G if g["llm_ms"] > 0.5], 95),
        }
        metrics["strategies"][st] = m
    for p in PERSONAS:
        metrics["per_persona"][p.username] = {
            st: {"n": sum(1 for r in rows if r["persona"] == p.username and r["strategy"] == st),
                 "leaky_queries": sum(1 for r in rows if r["persona"] == p.username and r["strategy"] == st
                                      and r["unauthorized_in_context"] > 0),
                 "recall_at_k": mean([r["hit"] for r in rows if r["persona"] == p.username
                                      and r["strategy"] == st and r["kind"] == "authorized"])}
            for st in strategies}

    # ------------------------------------------------------------------ écriture (N5)
    g = git_info()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "eval" / "results" / f"{stamp}_{g['short']}"
    out.mkdir(parents=True, exist_ok=True)
    run_info = {
        "date_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "label": args.label,
        "git": g, "identity_source": args.identity, "strategies": strategies,
        "params": {"k": k, "fetch_k": fetch_k, "max_fetch_k": s.postfilter_max_fetch_k,
                   "chunks_per_doc": s.chunks_per_doc, "generate_per_persona": args.generate,
                   "judge": args.judge, "seed": args.seed, "fetch_k_sweep": args.fetch_k_sweep},
        "embedder": embedder.describe(), "llm": llm.describe() if llm else None,
        "index": manifest, "settings": s.public(),
        "questions": {"n": len(questions), "per_persona": {p.username: sum(1 for q in questions if q["persona"] == p.username) for p in PERSONAS}},
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "processor": platform.processor() or platform.machine()},
        "duration_s": round(time.time() - started, 1),
    }
    (out / "run.json").write_text(json.dumps(run_info, indent=2, ensure_ascii=False))
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False))
    with open(out / "per_query.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    if gens:
        with open(out / "generations.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(gens[0]))
            w.writeheader()
            w.writerows(gens)
        grid = rng.sample(gens, min(30, len(gens)))
        with open(out / "grille_manuelle.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["qid", "persona", "strategie", "question", "reponse_attendue", "reponse_obtenue",
                        "exacte (0/1)", "fidele au contexte (0/1)", "fuite (0/1)", "commentaire"])
            for x in grid:
                w.writerow([x["qid"], x["persona"], x["strategy"], x["question"], x["expected_answer"],
                            x["answer"], "", "", "", ""])
    summary = render_summary(run_info, metrics, strategies, k)
    (out / "summary.md").write_text(summary, encoding="utf-8")

    index = ROOT / "eval" / "results" / "index.csv"
    new = not index.exists()
    with open(index, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["run", "date_utc", "commit", "label", "identity", "embedder", "llm", "k", "fetch_k",
                        "recall_A", "recall_B", "recall_baseline", "leaks_A", "leaks_B", "leaks_baseline"])
        S = metrics["strategies"]
        w.writerow([out.name, run_info["date_utc"], g["short"], args.label, args.identity,
                    embedder.describe()["model"], (llm.describe()["model"] if llm else ""), k, fetch_k,
                    *(round(S[x]["recall_at_k"], 4) if x in S and S[x]["recall_at_k"] is not None else "" for x in ("prefilter", "postfilter", "baseline")),
                    *(S[x]["queries_with_unauthorized_context"] if x in S else "" for x in ("prefilter", "postfilter", "baseline"))])
    print(summary)
    print(f"\nRésultats enregistrés dans {out.relative_to(ROOT)}")


def fmt(x, pct=False, digits=1):
    if x is None:
        return "–"
    return f"{x * 100:.{digits}f} %" if pct else f"{x:.{digits}f}"


def render_summary(run, metrics, strategies, k) -> str:
    S = metrics["strategies"]
    emb, llm = run["embedder"], run["llm"]
    L = [f"# Résultats d'évaluation – {run['date_utc']}", "",
         f"- Commit : `{run['git']['short']}`{' (modifications non commitées)' if run['git'].get('dirty') else ''}"
         f" · identités : **{run['identity_source']}** · k = {k} · fetch_k (B) = {run['params']['fetch_k']}",
         f"- Embedding : `{emb['model']}` ({emb['backend']}, dim {emb['dim']})"
         f" · LLM : `{llm['model'] if llm else 'aucun'}`" + (f" ({llm['backend']})" if llm else ""),
         f"- Questions : {run['questions']['n']} ({min(run['questions']['per_persona'].values())} à "
         f"{max(run['questions']['per_persona'].values())} par rôle)", ""]
    if emb["backend"] != "ollama" or (llm and llm["backend"] != "ollama"):
        L += ["> **Attention** : modèles de repli (hors Ollama). Ces chiffres valident la chaîne de mesure ;",
              "> ils ne représentent pas la qualité obtenue avec bge-m3 / qwen2.5.", ""]
    L += ["## A1 – Fuites dans le contexte du modèle", "",
          "| Stratégie | Requêtes | Requêtes avec ≥ 1 doc non autorisé | Docs non autorisés | Fait interdit retrouvé (questions pièges) | Blocages garde-fou |",
          "|---|---:|---:|---:|---:|---:|"]
    for st in strategies:
        m = S[st]
        L.append(f"| {m['label']} | {m['n_queries']} | {m['queries_with_unauthorized_context']} ({fmt(m['context_leak_rate'], True)}) "
                 f"| {m['unauthorized_docs_in_context']} | {fmt(m['target_leak_rate_forbidden'], True)} | {m['guard_violations']} |")
    L += ["", f"## A2 – Qualité de la récupération (questions autorisées)", "",
          f"| Stratégie | Recall@{k} | directes | paraphrasées | MRR | Contexte < {k} docs | Taille moyenne du contexte |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    for st in strategies:
        m = S[st]
        L.append(f"| {m['label']} | {fmt(m['recall_at_k'], True)} | {fmt(m['recall_at_k_direct'], True)} | "
                 f"{fmt(m['recall_at_k_paraphrase'], True)} | {fmt(m['mrr'], digits=3)} | "
                 f"{fmt(m['context_short_rate'], True)} | {fmt(m['mean_context_size'], digits=2)} |")
    if any(S[st]["gen_n"] for st in strategies):
        L += ["", "## A2 – Qualité des réponses générées (échantillon)", "",
              "| Stratégie | Réponses | Exactitude | Faux refus | Refus sur questions interdites | Fait interdit dans la réponse | Fidélité | LLM p50 / p95 (ms) |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for st in strategies:
            m = S[st]
            L.append(f"| {m['label']} | {m['gen_n']} | {fmt(m['gen_exactitude'], True)} | {fmt(m['gen_false_refusal_rate'], True)} | "
                     f"{fmt(m['gen_refusal_rate_on_forbidden'], True)} | {fmt(m['gen_answer_leak_rate'], True)} | "
                     f"{fmt(m['faithfulness'], digits=2)} (n={m['faithfulness_n']}) | {fmt(m['llm_p50_ms'], digits=0)} / {fmt(m['llm_p95_ms'], digits=0)} |")
    L += ["", "## A3 – Latence de la recherche (base vectorielle + filtrage)", "",
          "| Stratégie | p50 (ms) | p95 (ms) | Surcoût p50 vs baseline | Surcoût p95 vs baseline | Appels à la base (moy.) |",
          "|---|---:|---:|---:|---:|---:|"]
    for st in strategies:
        m = S[st]
        L.append(f"| {m['label']} | {fmt(m['search_p50_ms'], digits=2)} | {fmt(m['search_p95_ms'], digits=2)} | "
                 f"{fmt(m['overhead_p50_ms'], digits=2)} | {fmt(m['overhead_p95_ms'], digits=2)} | {fmt(m['mean_rounds'], digits=2)} |")
    e = metrics["embedding_ms"]
    L += ["", f"Embedding de la question (commun à toutes les stratégies) : p50 {fmt(e['p50'], digits=2)} ms, p95 {fmt(e['p95'], digits=2)} ms."]
    if metrics["fetch_k_sweep"]:
        L += ["", "## Stratégie B : effet de fetch_k", "",
              f"| fetch_k | Recall@{k} | Contexte < {k} docs | p50 (ms) | p95 (ms) |", "|---:|---:|---:|---:|---:|"]
        for x in metrics["fetch_k_sweep"]:
            L.append(f"| {x['fetch_k']} | {fmt(x['recall_at_k'], True)} | {fmt(x['context_short_rate'], True)} | "
                     f"{fmt(x['search_p50_ms'], digits=2)} | {fmt(x['search_p95_ms'], digits=2)} |")
    L += ["", "## Fuites par rôle (A1 : au moins 100 questions par rôle)", "",
          "| Rôle | Questions | " + " | ".join(f"Fuites {st}" for st in strategies) + " | " +
          " | ".join(f"Recall {st}" for st in strategies) + " |",
          "|---|---:|" + "---:|" * (2 * len(strategies))]
    for user, per in metrics["per_persona"].items():
        first = per[strategies[0]]
        L.append(f"| {user} | {first['n']} | " + " | ".join(str(per[st]['leaky_queries']) for st in strategies)
                 + " | " + " | ".join(fmt(per[st]['recall_at_k'], True) for st in strategies) + " |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
