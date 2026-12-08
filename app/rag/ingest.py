"""Ingestion du corpus dans Qdrant : découpage, embeddings, index de charge utile.

Usage : python -m rag.ingest   (depuis le dossier app/, ou via docker compose)
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone

from .config import Settings
from .embeddings import get_embedder
from .policy import RightsRegistry
from .vectorstore import VectorStore


def chunk_document(doc: dict, max_chars: int = 700) -> list[dict]:
    """Découpage par paragraphes, fragments d'au plus ~max_chars caractères.
    Chaque fragment hérite des métadonnées de droits du document."""
    chunks, cur = [], ""
    for para in doc["text"].split("\n\n"):
        if cur and len(cur) + len(para) + 2 > max_chars:
            chunks.append(cur)
            cur = para
        else:
            cur = f"{cur}\n\n{para}" if cur else para
    if cur:
        chunks.append(cur)
    return [{"doc_id": doc["doc_id"], "title": doc["title"], "departments": doc["departments"],
             "level": doc["level"], "chunk_index": i, "text": c} for i, c in enumerate(chunks)]


def wait_for_qdrant(store: VectorStore, timeout_s: int = 120) -> None:
    deadline = time.time() + timeout_s
    while True:
        try:
            store.client.get_collections()
            return
        except Exception:  # noqa: BLE001 - le service démarre
            if time.time() > deadline:
                raise
            time.sleep(2)


def run(settings: Settings | None = None) -> dict:
    s = settings or Settings()
    docs = [json.loads(line) for line in open(s.documents_path, encoding="utf-8")]
    registry = RightsRegistry.from_csv(s.rights_path)

    # Cohérence : les métadonnées indexées doivent être celles de la matrice de droits
    for d in docs:
        entry = registry.get(d["doc_id"])
        assert entry == (frozenset(d["departments"]), d["level"]), f"incohérence de droits : {d['doc_id']}"
    assert len(registry) == len(docs)

    store = VectorStore(s.qdrant_url, s.collection)
    wait_for_qdrant(store)
    embedder = get_embedder(s)

    chunks = [c for d in docs for c in chunk_document(d)]
    texts = [c["text"] if c["chunk_index"] == 0 else f"{c['title']}\n{c['text']}" for c in chunks]
    t0 = time.perf_counter()
    vectors = embedder.embed(texts)
    embed_s = time.perf_counter() - t0

    store.recreate(embedder.dim, force_hnsw=s.qdrant_force_hnsw)
    store.upsert(chunks, vectors)
    if s.qdrant_force_hnsw:   # mesurer seulement une fois le graphe HNSW construit
        for _ in range(300):
            info = store.client.get_collection(s.collection)
            if info.status.value == "green" and (info.indexed_vectors_count or 0) >= len(chunks):
                break
            time.sleep(1)

    manifest = {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "corpus_sha256": hashlib.sha256(s.documents_path.read_bytes()).hexdigest(),
        "documents": len(docs), "chunks": len(chunks), "points": store.count(),
        "embedder": embedder.describe(), "embed_seconds": round(embed_s, 2),
        "collection": s.collection, "force_hnsw": s.qdrant_force_hnsw,
        "indexed_vectors": store.client.get_collection(s.collection).indexed_vectors_count,
    }
    s.log_dir.mkdir(parents=True, exist_ok=True)
    (s.log_dir / "ingest_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return manifest


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, ensure_ascii=False))
