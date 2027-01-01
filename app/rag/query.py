"""Requête enrichie du mode léger (HashingEmbedder uniquement ; bge-m3 n'en a pas besoin).

L'embedding lexical compare des mots, pas du sens. Deux corrections, appliquées à la seule
requête (les vecteurs des documents ne changent pas, aucune réindexation) :

1. Rareté : « Agriline » ou « Hélios » pèse plus que « montant » ou « prévu ».
2. Synonymes courants du vocabulaire d'entreprise : « racheter » cherche aussi « acquisition ».

La rareté est calculée UNIQUEMENT sur les documents que le compte a le droit de lire (même
filtre que la stratégie A) : l'ordre des résultats ne dit donc rien des documents interdits.
Les évaluations (eval/run_eval.py) gardent l'embedding brut, pour rester comparables.
"""
from __future__ import annotations

import math
import time

from .embeddings import FRENCH_STOPWORDS, HashingEmbedder, _normalize, tokenize
from .policy import Principal, qdrant_filter
from .synonyms import synonyms

_STOP = {_normalize(w) for w in FRENCH_STOPWORDS}
SYNONYM_WEIGHT = 0.5      # un synonyme prouve moins qu'un mot réellement écrit
RAW_WEIGHT = 0.5          # part gardée de l'embedding brut (suites de mots, fautes de frappe)
STATS_TTL_S = 300         # une matrice de droits modifiée puis réindexée est prise en compte sans redémarrer


class LexicalQuery:
    def __init__(self, embedder: HashingEmbedder, store):
        self.embedder, self.store = embedder, store
        self._stats: dict[tuple, tuple[float, dict[str, int], int]] = {}

    def _frequencies(self, principal: Principal) -> tuple[dict[str, int], int]:
        """(nombre de documents LISIBLES contenant chaque mot, nombre de documents lisibles)"""
        key = (principal.clearance, tuple(sorted(principal.departments)))
        known = self._stats.get(key)
        if known is None or time.monotonic() - known[0] > STATS_TTL_S:
            docs: dict[str, set[str]] = {}
            for doc_id, text in self.store.texts(qdrant_filter(principal)):
                docs.setdefault(doc_id, set()).update(tokenize(text))
            freq: dict[str, int] = {}
            for toks in docs.values():
                for t in toks:
                    freq[t] = freq.get(t, 0) + 1
            known = self._stats[key] = (time.monotonic(), freq, len(docs))
        return known[1], known[2]

    def vector(self, question: str, principal: Principal) -> list[float]:
        raw = self.embedder.embed([question])[0]
        freq, n = self._frequencies(principal)
        weights = {t: math.log(1 + n / freq[t]) for t in tokenize(question) if t in freq and t not in _STOP}
        for t in (w for words in synonyms(question).values() for w in words):
            if t in freq and t not in weights:
                weights[t] = SYNONYM_WEIGHT * math.log(1 + n / freq[t])
        if not weights:
            return raw
        vec = [0.0] * len(raw)
        for word_vec, w in zip(self.embedder.embed(list(weights)), weights.values()):
            vec = [a + w * b for a, b in zip(vec, word_vec)]
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [a / norm + RAW_WEIGHT * b for a, b in zip(vec, raw)]


def question_vector(embedder, store, question: str, principal: Principal, cache: dict | None = None) -> list[float]:
    """Vecteur de recherche d'une question, selon le moteur d'embedding configuré."""
    if not isinstance(embedder, HashingEmbedder):
        return embedder.embed([question])[0]
    cache = {} if cache is None else cache
    return cache.setdefault("lexical", LexicalQuery(embedder, store)).vector(question, principal)
