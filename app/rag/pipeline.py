"""Chaîne complète : question -> embedding -> récupération -> garde-fou -> LLM -> journal."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

from . import guard
from .audit import AuditLog
from .config import Settings
from .embeddings import get_embedder
from .llm import REFUSAL, get_llm
from .policy import LEVELS, Principal, RightsRegistry
from .query import question_vector
from .strategies import STRATEGIES, Retrieval, retrieve
from .vectorstore import DocHit, VectorStore


@dataclass
class Answer:
    request_id: str
    question: str
    strategy: str
    answer: str
    decision: str
    sources: list[dict]
    removed_count: int
    guard_violations: list[str]
    timings: dict = field(default_factory=dict)
    context_doc_ids: list[str] = field(default_factory=list)
    author: str = ""                 # qui a écrit la réponse : nom du LLM, « lecteur » ou « refus »


def context_blocks(docs: list[DocHit]) -> list[str]:
    blocks = []
    for d in docs:
        body = "\n\n".join(c.text for c in sorted(d.chunks, key=lambda c: c.chunk_index))
        blocks.append(f"[{d.doc_id}] {d.title} ({LEVELS[d.level]})\n{body}")
    return blocks


class RagService:
    def __init__(self, settings: Settings, *, store=None, embedder=None, llm=None, registry=None, audit=None):
        self.settings = settings
        self.store = store or VectorStore(settings.qdrant_url, settings.collection)
        self.embedder = embedder or get_embedder(settings)
        self.llm = llm if llm is not None else get_llm(settings)
        self.registry = registry or RightsRegistry.from_csv(settings.rights_path)
        self.audit = audit if audit is not None else AuditLog(settings.log_dir)
        self._query_cache: dict = {}

    def embed(self, question: str, principal: Principal) -> tuple[list[float], float]:
        t0 = time.perf_counter()
        vec = question_vector(self.embedder, self.store, question, principal, self._query_cache)
        return vec, (time.perf_counter() - t0) * 1000

    def retrieve(self, principal: Principal, vector: list[float], strategy: str, **kw) -> Retrieval:
        s = self.settings
        return retrieve(self.store, vector, principal, strategy,
                        k=kw.get("k", s.top_k), fetch_k=kw.get("fetch_k", s.postfilter_fetch_k),
                        max_fetch_k=kw.get("max_fetch_k", s.postfilter_max_fetch_k),
                        chunks_per_doc=kw.get("chunks_per_doc", s.chunks_per_doc))

    def ask(self, principal: Principal, question: str, strategy: str = "prefilter", *,
            generate: bool = True, log: bool = True) -> Answer:
        if strategy not in STRATEGIES:
            raise ValueError(f"stratégie inconnue : {strategy}")
        request_id = uuid.uuid4().hex[:12]
        t0 = time.perf_counter()
        vector, embed_ms = self.embed(question, principal)
        r = self.retrieve(principal, vector, strategy)

        # F5 : garde-fou systématique, sauf pour la baseline qui sert justement
        # à montrer ce qui fuit quand aucun contrôle n'est appliqué.
        if strategy == "baseline":
            allowed, violations = r.docs, []
        else:
            g = guard.enforce(principal, r.docs, self.registry)
            allowed, violations = g.allowed, g.violations

        llm_ms, author = 0.0, "refus"
        if not allowed:
            text, decision = REFUSAL, "refus_aucun_document_autorise"
        else:
            decision = "reponse_contexte_autorise" if not violations else "reponse_apres_blocage_garde_fou"
            if strategy == "baseline":
                decision = "reponse_sans_controle_baseline"
            if generate:
                t1 = time.perf_counter()
                blocks = context_blocks(allowed)
                if hasattr(self.llm, "write"):
                    text, author = self.llm.write(question, blocks)
                else:
                    text = self.llm.answer(question, blocks)
                    author = getattr(self.llm, "model", "lecteur") if text != REFUSAL else "refus"
                llm_ms = (time.perf_counter() - t1) * 1000
            else:
                text = ""
        total_ms = (time.perf_counter() - t0) * 1000

        ans = Answer(
            request_id=request_id, question=question, strategy=strategy, answer=text, decision=decision,
            sources=[{"doc_id": d.doc_id, "title": d.title, "level": LEVELS[d.level],
                      "departments": d.departments, "score": round(d.score, 4)} for d in allowed],
            removed_count=len(r.removed_doc_ids), guard_violations=violations,
            timings={"embed_ms": round(embed_ms, 2), "search_ms": round(r.search_ms, 2),
                     "filter_ms": round(r.filter_ms, 3), "llm_ms": round(llm_ms, 1),
                     "total_ms": round(total_ms, 1), "rounds": r.rounds},
            context_doc_ids=[d.doc_id for d in allowed], author=author,
        )
        if log and self.audit:
            self.audit.record(
                request_id=request_id, username=principal.username, subject=principal.subject,
                roles=sorted(principal.roles), clearance=principal.clearance, question=question,
                strategy=strategy, candidates=r.candidates, removed_doc_ids=r.removed_doc_ids,
                context_doc_ids=ans.context_doc_ids, guard_violations=violations, decision=decision,
                latency_ms=ans.timings["total_ms"], model=getattr(self.llm, "name", None),
            )
        return ans
