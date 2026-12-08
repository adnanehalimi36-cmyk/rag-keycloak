"""Expérience de montée en charge : le filtre de la stratégie A dégrade-t-il le rappel
quand l'index devient approximatif (HNSW) ?

Principe
  - Collection séparée (le corpus de démonstration n'est pas touché).
  - Corpus réel (324 documents) + N documents DISTRACTEURS : des phrases du corpus
    recombinées, chiffres remplacés au hasard, rattachées à un département et un
    niveau tirés au sort. Ils ne contiennent aucun fait de référence : seule la
    difficulté de la recherche augmente, pas la vérité terrain.
  - Index HNSW forcé (aucune recherche exacte implicite).
  - Pour chaque stratégie : Recall@5 avec HNSW et avec une recherche EXACTE de
    référence ; l'écart mesure la perte due à l'approximation.
  - Fuites, taille du contexte, latence p50 / p95.

Usage : python eval/scale_experiment.py --distractors 10000,40000
Résultats : eval/results/<date>_<commit>_scale/ (run.json, metrics.json, summary.md)
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "eval"))

from qdrant_client import models  # noqa: E402

from rag.config import Settings  # noqa: E402
from rag.embeddings import get_embedder  # noqa: E402
from rag.ingest import chunk_document  # noqa: E402
from rag.personas import PERSONAS, persona_claims  # noqa: E402
from rag.policy import DEPARTMENTS, is_authorized, principal_from_claims  # noqa: E402
from rag.strategies import LABELS, retrieve  # noqa: E402
from rag.vectorstore import VectorStore  # noqa: E402
from run_eval import git_info, mean, percentile  # noqa: E402

STRATEGIES = ["prefilter", "postfilter", "postfilter_adaptive", "baseline"]


def make_distractors(docs, facts, n, rng):
    """Documents plausibles mais sans aucun fait de référence."""
    answers = [f["answer"] for f in facts]
    sentences = []
    for d in docs:
        for para in d["text"].split("\n\n")[1:]:
            for s in re.split(r"(?<=[.!?])\s+", para):
                if len(s) > 40 and not any(a in s for a in answers):
                    sentences.append(s)
    out = []
    for i in range(n):
        body = " ".join(rng.sample(sentences, k=rng.randint(3, 5)))
        body = re.sub(r"\d", lambda _: str(rng.randint(0, 9)), body)   # chiffres brouillés
        dept = rng.choice(DEPARTMENTS)
        depts = [dept] + ([rng.choice([x for x in DEPARTMENTS if x != dept])] if rng.random() < 0.15 else [])
        level = rng.choice([1, 2, 2, 3, 3])
        out.append({"doc_id": f"DIS-{i:06d}", "title": "Note de travail", "departments": depts,
                    "level": level, "text": f"Note de travail\n\n{body}"})
    # contrôle : aucun fait de référence dans un distracteur
    for d in out[:2000]:
        assert not any(a in d["text"] for a in answers if not a[0].isdigit() and len(a) > 6)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--distractors", default="10000,40000")
    ap.add_argument("--questions-per-persona", type=int, default=40)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--modes", default="hnsw,exact", help="hnsw | exact | hnsw_efN (ef de recherche = N)")
    args = ap.parse_args()
    s = Settings()
    rng = random.Random(args.seed)
    started = time.time()

    docs = [json.loads(x) for x in open(s.documents_path, encoding="utf-8")]
    facts = [json.loads(x) for x in open(ROOT / "corpus" / "facts.jsonl", encoding="utf-8")]
    questions = [json.loads(x) for x in open(ROOT / "eval" / "questions.jsonl", encoding="utf-8")]
    # échantillon équilibré de questions autorisées + pièges par persona
    sample = []
    for p in PERSONAS:
        mine = [q for q in questions if q["persona"] == p.username]
        sample += rng.sample(mine, min(args.questions_per_persona, len(mine)))
    identities = {p.username: principal_from_claims(persona_claims(p)) for p in PERSONAS}
    embedder = get_embedder(s)
    qvec = {q["qid"]: embedder.embed([q["question"]])[0] for q in sample}

    results = []
    for n in [int(x) for x in args.distractors.split(",")]:
        coll = f"zenlum_scale_{n}"
        store = VectorStore(s.qdrant_url, coll)
        all_docs = docs + make_distractors(docs, facts, n, random.Random(args.seed + n))
        meta = {d["doc_id"]: (d["departments"], d["level"]) for d in all_docs}
        chunks = [c for d in all_docs for c in chunk_document(d)]
        t0 = time.perf_counter()
        vectors = []
        for i in range(0, len(chunks), 2000):
            part = chunks[i:i + 2000]
            vectors += embedder.embed([c["text"] if c["chunk_index"] == 0 else f"{c['title']}\n{c['text']}" for c in part])
        embed_s = time.perf_counter() - t0
        store.recreate(embedder.dim, force_hnsw=True)
        store.upsert(chunks, vectors)
        for _ in range(600):
            info = store.client.get_collection(coll)
            if info.status.value == "green" and (info.indexed_vectors_count or 0) >= len(chunks) * 0.99:
                break
            time.sleep(1)
        info = store.client.get_collection(coll)

        for mode in args.modes.split(","):
            if mode == "exact":
                store.search_params = models.SearchParams(exact=True)
            elif mode.startswith("hnsw_ef"):
                store.search_params = models.SearchParams(hnsw_ef=int(mode[7:]))
            else:
                store.search_params = None             # ef par défaut de la collection
            for q in sample[:20]:  # échauffement
                retrieve(store, qvec[q["qid"]], identities[q["persona"]], "prefilter")
            for st in STRATEGIES:
                hits, lat, leaks, short, rounds = [], [], [], [], []
                hits_restrictive = []
                for q in sample:
                    p = identities[q["persona"]]
                    r = retrieve(store, qvec[q["qid"]], p, st, k=s.top_k, fetch_k=s.postfilter_fetch_k,
                                 max_fetch_k=s.postfilter_max_fetch_k, chunks_per_doc=s.chunks_per_doc)
                    ids = [d.doc_id for d in r.docs]
                    lat.append(r.search_ms)
                    rounds.append(r.rounds)
                    leaks.append(int(any(not is_authorized(p, *meta[i]) for i in ids)))
                    if q["kind"] == "authorized":
                        h = int(q["target_doc"] in ids)
                        hits.append(h)
                        short.append(int(len(ids) < s.top_k))
                        if p.username == "jade.stagiaire":       # filtre le plus restrictif
                            hits_restrictive.append(h)
                results.append({
                    "distractors": n, "points": info.points_count, "indexed": info.indexed_vectors_count,
                    "mode": mode, "strategy": st, "n_queries": len(sample),
                    "recall_at_k": mean(hits), "recall_restrictive_filter": mean(hits_restrictive),
                    "context_short_rate": mean(short), "leaky_queries": sum(leaks),
                    "search_p50_ms": percentile(lat, 50), "search_p95_ms": percentile(lat, 95),
                    "mean_rounds": mean(rounds), "embed_s": round(embed_s, 1),
                })
                print(f"{n:>6} {mode:5} {st:20} recall={results[-1]['recall_at_k']:.3f} "
                      f"jade={results[-1]['recall_restrictive_filter']:.3f} fuites={sum(leaks)} "
                      f"p50={results[-1]['search_p50_ms']:.2f} p95={results[-1]['search_p95_ms']:.2f}")
        store.search_params = None
        store.client.delete_collection(coll)      # libère la mémoire

    g = git_info()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "eval" / "results" / f"{stamp}_{g['short']}_scale"
    out.mkdir(parents=True, exist_ok=True)
    run = {"date_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "git": g,
           "experiment": "montée en charge, HNSW forcé vs recherche exacte",
           "params": {"distractors": args.distractors, "questions_per_persona": args.questions_per_persona,
                      "seed": args.seed, "modes": args.modes, "k": s.top_k, "fetch_k": s.postfilter_fetch_k,
                      "max_fetch_k": s.postfilter_max_fetch_k, "hnsw": {"m": 16, "ef_construct": 100}},
           "embedder": embedder.describe(), "questions": len(sample),
           "duration_s": round(time.time() - started, 1)}
    (out / "run.json").write_text(json.dumps(run, indent=2, ensure_ascii=False))
    (out / "metrics.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))

    def f(x, pct=False):
        return "–" if x is None else (f"{x * 100:.1f} %" if pct else f"{x:.2f}")
    L = [f"# Montée en charge – {run['date_utc']}", "",
         f"Embedding `{run['embedder']['model']}` · {len(sample)} questions ({args.questions_per_persona} par rôle) · "
         f"k = {s.top_k} · fetch_k (B) = {s.postfilter_fetch_k} · HNSW m = 16, ef_construct = 100", "",
         "| Distracteurs | Points | Recherche | Stratégie | Recall@5 | Recall@5 (stagiaire) | Contexte < 5 | Fuites | p50 (ms) | p95 (ms) |",
         "|---:|---:|---|---|---:|---:|---:|---:|---:|---:|"]
    for r in results:
        L.append(f"| {r['distractors']} | {r['points']} | {r['mode']} | {LABELS[r['strategy']]} | {f(r['recall_at_k'], True)} | "
                 f"{f(r['recall_restrictive_filter'], True)} | {f(r['context_short_rate'], True)} | {r['leaky_queries']} | "
                 f"{f(r['search_p50_ms'])} | {f(r['search_p95_ms'])} |")
    (out / "summary.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))
    print(f"\nRésultats : {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
