"""Requête enrichie du mode léger : mieux chercher, sans rien révéler des documents interdits."""
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from rag.embeddings import HashingEmbedder, tokenize
from rag.personas import BY_USERNAME, PERSONAS, persona_claims
from rag.policy import principal_from_claims, qdrant_filter
from rag.query import LexicalQuery, question_vector
from rag.strategies import retrieve
from rag.synonyms import _SYNONYMS, synonyms


def who(name):
    return principal_from_claims(persona_claims(BY_USERNAME[name]))


def test_synonyms_are_general_words(settings):
    """Ni chiffre ni nom propre du corpus : la table ne peut pas contenir une réponse."""
    facts = [json.loads(x) for x in open(settings.corpus_dir / "facts.jsonl", encoding="utf-8")]
    answers = {w for f in facts for w in tokenize(f["answer"])}
    assert not any(c.isdigit() for c in _SYNONYMS)
    assert "voltaia" in answers and "voltaia" not in tokenize(_SYNONYMS)
    assert "acquisition" in synonyms("Qui Zenlum va-t-elle racheter ?")["racheter"]


def test_other_embedders_are_left_alone():
    class Semantic:
        def embed(self, texts):
            return [[1.0, 2.0] for _ in texts]
    assert question_vector(Semantic(), None, "Qui racheter ?", who("ines.direction")) == [1.0, 2.0]


@pytest.mark.parametrize("persona", PERSONAS, ids=lambda p: p.username)
def test_word_rarity_only_comes_from_readable_documents(persona, store, registry):
    principal = principal_from_claims(persona_claims(persona))
    texts = list(store.texts(qdrant_filter(principal)))
    assert all(registry.is_authorized(principal, doc_id) for doc_id, _ in texts)
    freq, n = LexicalQuery(HashingEmbedder(), store)._frequencies(principal)
    assert n == len({d for d, _ in texts})
    assert set(freq) == {t for _, text in texts for t in tokenize(text)}


def test_every_bank_question_finds_its_document(store, settings):
    """Compte direction, 684 questions : le bon document est dans les 5 premiers."""
    ines, emb, cache = who("ines.direction"), HashingEmbedder(), {}
    facts = [json.loads(x) for x in open(settings.corpus_dir / "facts.jsonl", encoding="utf-8")]
    bank = [(f[k], f["doc_id"]) for f in facts for k in ("question", "paraphrase")]

    def found(item):
        docs = retrieve(store, question_vector(emb, store, item[0], ines, cache), ines, "prefilter",
                        k=settings.top_k, fetch_k=settings.postfilter_fetch_k,
                        max_fetch_k=settings.postfilter_max_fetch_k, chunks_per_doc=settings.chunks_per_doc).docs
        return item[1] in [d.doc_id for d in docs]
    with ThreadPoolExecutor(4) as ex:
        missed = [q for (q, _), ok in zip(bank, ex.map(found, bank)) if not ok]
    assert not missed
