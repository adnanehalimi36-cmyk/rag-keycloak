"""Accès à Qdrant : création de la collection, ingestion et recherche groupée par document."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

from qdrant_client import QdrantClient, models

NAMESPACE = uuid.UUID("6f1c2b8e-1d0a-4c8e-9a51-6b0f3e2d7a10")


@dataclass
class ChunkHit:
    text: str
    chunk_index: int
    score: float


@dataclass
class DocHit:
    doc_id: str
    title: str
    departments: list[str]
    level: int
    score: float
    chunks: list[ChunkHit] = field(default_factory=list)


class VectorStore:
    def __init__(self, url: str, collection: str):
        self.client = QdrantClient(url=url, timeout=60)
        self.collection = collection
        # None = Qdrant choisit (HNSW ou parcours exact) ; SearchParams(exact=True) = référence exacte
        self.search_params: models.SearchParams | None = None

    # ------------------------------------------------------------------ ingestion
    def recreate(self, dim: int, force_hnsw: bool = False) -> None:
        """Recrée la collection. force_hnsw : construit le graphe HNSW même pour une
        petite collection (sinon Qdrant fait une recherche exacte sous ~10 000 Ko)."""
        if self.client.collection_exists(self.collection):
            self.client.delete_collection(self.collection)
        hnsw = models.HnswConfigDiff(m=16, ef_construct=100,
                                     full_scan_threshold=10 if force_hnsw else None)  # minimum accepté par Qdrant (Ko)
        optim = models.OptimizersConfigDiff(indexing_threshold=1) if force_hnsw else None
        self.client.create_collection(
            self.collection,
            vectors_config=models.VectorParams(size=dim, distance=models.Distance.COSINE),
            hnsw_config=hnsw, optimizers_config=optim,
        )
        # Index de charge utile : indispensables pour un filtrage efficace (stratégie A)
        for name, schema in [("doc_id", models.PayloadSchemaType.KEYWORD),
                             ("departments", models.PayloadSchemaType.KEYWORD),
                             ("level", models.PayloadSchemaType.INTEGER)]:
            self.client.create_payload_index(self.collection, name, field_schema=schema, wait=True)

    def upsert(self, chunks: list[dict], vectors: list[list[float]]) -> None:
        points = [
            models.PointStruct(
                id=str(uuid.uuid5(NAMESPACE, f"{c['doc_id']}#{c['chunk_index']}")),
                vector=v,
                payload={k: c[k] for k in ("doc_id", "title", "departments", "level", "chunk_index", "text")},
            )
            for c, v in zip(chunks, vectors)
        ]
        for i in range(0, len(points), 256):
            self.client.upsert(self.collection, points=points[i:i + 256], wait=True)

    def count(self, flt: models.Filter | None = None) -> int:
        return self.client.count(self.collection, count_filter=flt, exact=True).count

    def doc_ids(self, flt: models.Filter | None = None) -> set[str]:
        ids, offset = set(), None
        while True:
            pts, offset = self.client.scroll(self.collection, scroll_filter=flt, limit=512, offset=offset,
                                             with_payload=["doc_id"], with_vectors=False)
            ids.update(p.payload["doc_id"] for p in pts)
            if offset is None:
                return ids

    def texts(self, flt: models.Filter | None = None):
        """(doc_id, titre + texte) de chaque fragment accepté par le filtre."""
        offset = None
        while True:
            pts, offset = self.client.scroll(self.collection, scroll_filter=flt, limit=512, offset=offset,
                                             with_payload=["doc_id", "title", "text"], with_vectors=False)
            for p in pts:
                yield p.payload["doc_id"], f"{p.payload['title']} {p.payload['text']}"
            if offset is None:
                return

    # ------------------------------------------------------------------ recherche
    def search_docs(self, vector: list[float], limit: int, flt: models.Filter | None = None,
                    chunks_per_doc: int = 2) -> list[DocHit]:
        """Les `limit` meilleurs DOCUMENTS (et leurs meilleurs fragments).
        Le regroupement est fait par Qdrant (group_by=doc_id) : le document est l'unité
        de droit et l'unité de mesure du Recall@k."""
        res = self.client.query_points_groups(
            self.collection, query=vector, group_by="doc_id", limit=limit,
            group_size=chunks_per_doc, query_filter=flt, with_payload=True,
            search_params=self.search_params,
        )
        out = []
        for g in res.groups:
            first = g.hits[0].payload
            out.append(DocHit(
                doc_id=first["doc_id"], title=first["title"], departments=list(first["departments"]),
                level=int(first["level"]), score=float(g.hits[0].score),
                chunks=[ChunkHit(h.payload["text"], int(h.payload["chunk_index"]), float(h.score)) for h in g.hits],
            ))
        return out
