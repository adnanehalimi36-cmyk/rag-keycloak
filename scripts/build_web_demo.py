"""Exporte les données du projet pour la démo navigateur (webdemo/data/).

Les données viennent des fichiers du dépôt, jamais recopiées à la main :
corpus, questions, comptes (personas.py) et chiffres du run de référence.
Usage : python scripts/build_web_demo.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from rag.embeddings import HashingEmbedder  # noqa: E402
from rag.personas import PERSONAS, persona_claims  # noqa: E402

REFERENCE_RUN = "20261208T001822Z_80cd178"
OUT = ROOT / "webdemo" / "data"


def write_lines(path: Path, rows: list[dict]) -> None:
    """Un tableau JSON, un enregistrement par ligne (lisible et compact)."""
    path.write_text("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n]\n", encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    docs = [json.loads(x) for x in open(ROOT / "corpus" / "documents.jsonl", encoding="utf-8")]
    write_lines(OUT / "documents.json", [{k: d[k] for k in ("doc_id", "title", "departments", "level", "doc_type", "text")}
                                         for d in docs])
    qs = [json.loads(x) for x in open(ROOT / "eval" / "questions.jsonl", encoding="utf-8")]
    write_lines(OUT / "questions.json", [{k: q[k] for k in ("qid", "persona", "kind", "form", "question", "target_doc",
                                                            "expected_answer")} for q in qs])
    personas = [{"username": p.username, "name": f"{p.first_name} {p.last_name}", "description": p.description,
                 "claims": persona_claims(p)} for p in PERSONAS]
    write_lines(OUT / "personas.json", personas)

    run = ROOT / "eval" / "results" / REFERENCE_RUN
    metrics = json.loads((run / "metrics.json").read_text(encoding="utf-8"))
    reference = {"run": REFERENCE_RUN, "strategies": {
        st: {k: m[k] for k in ("recall_at_k", "queries_with_unauthorized_context", "context_short_rate", "n_queries")}
        for st, m in metrics["strategies"].items()}}
    (OUT / "reference.json").write_text(json.dumps(reference, ensure_ascii=False, indent=1), encoding="utf-8")

    # Vecteurs de contrôle pour le test du moteur JavaScript
    e = HashingEmbedder()
    samples = ["w:budget", "b:projet_helios", "c:recr", "Quel est le budget total du projet Hélios pour 2027 ?",
               docs[0]["text"], docs[100]["text"]]
    feats = [f for f in samples[:3]]
    import hashlib
    check = {"blake2b": {f: hashlib.blake2b(f.encode(), digest_size=8).hexdigest() for f in feats},
             "embed": {s: e.embed([s])[0] for s in samples[3:]}}
    (ROOT / "webdemo" / "check_vectors.json").write_text(json.dumps(check, ensure_ascii=False), encoding="utf-8")
    sizes = {p.name: p.stat().st_size for p in OUT.iterdir()}
    print(f"{len(docs)} documents, {len(qs)} questions, {len(personas)} comptes -> webdemo/data/ {sizes}")


if __name__ == "__main__":
    main()
