"""Les stratégies de récupération comparées.

  baseline     : RAG SANS filtre (référence de qualité, non sûre : fuites attendues)
  prefilter    : stratégie A, filtre de droits appliqué PENDANT la recherche (Qdrant)
  postfilter   : stratégie B, recherche sans filtre sur `fetch_k` documents,
                 puis suppression des non autorisés et conservation des k premiers
  postfilter_adaptive : variante de B qui double `fetch_k` tant qu'il manque des
                 documents autorisés (jusqu'à `max_fetch_k`). Elle sert à l'analyse :
                 récupérer le rappel perdu par B, au prix de la latence.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from .policy import Principal, is_authorized, qdrant_filter
from .vectorstore import DocHit, VectorStore

STRATEGIES = ("prefilter", "postfilter", "postfilter_adaptive", "baseline")
SAFE_STRATEGIES = ("prefilter", "postfilter", "postfilter_adaptive")
LABELS = {
    "prefilter": "A – filtre pendant la recherche",
    "postfilter": "B – filtre après la recherche",
    "postfilter_adaptive": "B' – filtre après, fetch_k adaptatif",
    "baseline": "Baseline – sans filtre (non sûre)",
}


@dataclass
class Retrieval:
    strategy: str
    docs: list[DocHit]
    candidates: int                      # documents renvoyés par la base avant filtrage applicatif
    removed_doc_ids: list[str] = field(default_factory=list)
    search_ms: float = 0.0               # temps total passé dans la base vectorielle
    filter_ms: float = 0.0               # temps du filtrage applicatif (stratégie B)
    rounds: int = 1                      # nombre d'appels à la base (variante adaptative)


def _timed_search(store: VectorStore, vector, limit, flt, chunks_per_doc):
    t0 = time.perf_counter()
    hits = store.search_docs(vector, limit=limit, flt=flt, chunks_per_doc=chunks_per_doc)
    return hits, (time.perf_counter() - t0) * 1000


def retrieve(store: VectorStore, vector: list[float], principal: Principal, strategy: str, *,
             k: int = 5, fetch_k: int = 20, max_fetch_k: int = 160, chunks_per_doc: int = 2) -> Retrieval:
    if strategy == "baseline":
        hits, ms = _timed_search(store, vector, k, None, chunks_per_doc)
        return Retrieval(strategy, hits, len(hits), search_ms=ms)

    if strategy == "prefilter":
        hits, ms = _timed_search(store, vector, k, qdrant_filter(principal), chunks_per_doc)
        return Retrieval(strategy, hits, len(hits), search_ms=ms)

    if strategy in ("postfilter", "postfilter_adaptive"):
        limit, total_ms, filt_ms, rounds = max(fetch_k, k), 0.0, 0.0, 0
        while True:
            rounds += 1
            hits, ms = _timed_search(store, vector, limit, None, chunks_per_doc)
            total_ms += ms
            t0 = time.perf_counter()
            kept = [h for h in hits if is_authorized(principal, h.departments, h.level)]
            removed = [h.doc_id for h in hits if not is_authorized(principal, h.departments, h.level)]
            filt_ms += (time.perf_counter() - t0) * 1000
            exhausted = len(hits) < limit           # la base n'a plus de documents à proposer
            if (strategy == "postfilter" or len(kept) >= k or exhausted or limit >= max_fetch_k):
                return Retrieval(strategy, kept[:k], len(hits), removed, total_ms, filt_ms, rounds)
            limit = min(limit * 2, max_fetch_k)

    raise ValueError(f"stratégie inconnue : {strategy}")
