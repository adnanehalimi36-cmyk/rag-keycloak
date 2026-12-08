# Montée en charge – 2026-12-08T01:14:07+00:00

Embedding `hashing-1024` · 440 questions (40 par rôle) · k = 5 · fetch_k (B) = 20 · HNSW m = 16, ef_construct = 100

| Distracteurs | Points | Recherche | Stratégie | Recall@5 | Recall@5 (stagiaire) | Contexte < 5 | Fuites | p50 (ms) | p95 (ms) |
|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| 40000 | 40353 | hnsw | A – filtre pendant la recherche | 69.2 % | 50.0 % | 0.0 % | 0 | 12.64 | 20.24 |
| 40000 | 40353 | hnsw | B – filtre après la recherche | 71.9 % | 38.9 % | 11.6 % | 0 | 12.90 | 15.68 |
| 40000 | 40353 | hnsw | B' – filtre après, fetch_k adaptatif | 73.2 % | 50.0 % | 0.0 % | 0 | 14.67 | 77.34 |
| 40000 | 40353 | hnsw | Baseline – sans filtre (non sûre) | 66.5 % | 33.3 % | 0.0 % | 362 | 9.93 | 13.15 |
| 40000 | 40353 | hnsw_ef512 | A – filtre pendant la recherche | 82.6 % | 66.7 % | 0.0 % | 0 | 26.73 | 36.41 |
| 40000 | 40353 | hnsw_ef512 | B – filtre après la recherche | 78.6 % | 61.1 % | 11.2 % | 0 | 28.20 | 36.38 |
| 40000 | 40353 | hnsw_ef512 | B' – filtre après, fetch_k adaptatif | 79.0 % | 61.1 % | 0.0 % | 0 | 27.71 | 131.28 |
| 40000 | 40353 | hnsw_ef512 | Baseline – sans filtre (non sûre) | 75.0 % | 55.6 % | 0.0 % | 359 | 20.95 | 24.53 |
| 40000 | 40353 | exact | A – filtre pendant la recherche | 84.4 % | 72.2 % | 0.0 % | 0 | 20.66 | 108.73 |
| 40000 | 40353 | exact | B – filtre après la recherche | 84.4 % | 72.2 % | 9.4 % | 0 | 65.50 | 91.11 |
| 40000 | 40353 | exact | B' – filtre après, fetch_k adaptatif | 84.4 % | 72.2 % | 0.0 % | 0 | 72.27 | 308.59 |
| 40000 | 40353 | exact | Baseline – sans filtre (non sûre) | 82.1 % | 72.2 % | 0.0 % | 359 | 84.08 | 96.99 |
