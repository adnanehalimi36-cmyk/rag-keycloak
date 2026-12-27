# Montée en charge – 2026-12-27T21:53:28+00:00

Embedding `bge-m3` · 440 questions (40 par rôle) · k = 5 · fetch_k (B) = 20 · HNSW m = 16, ef_construct = 100

| Distracteurs | Points | Recherche | Stratégie | Recall@5 | Recall@5 (stagiaire) | Contexte < 5 | Fuites | p50 (ms) | p95 (ms) |
|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| 10000 | 10353 | hnsw | A – filtre pendant la recherche | 100.0 % | 100.0 % | 0.0 % | 0 | 9.91 | 12.11 |
| 10000 | 10353 | hnsw | B – filtre après la recherche | 100.0 % | 100.0 % | 5.8 % | 0 | 12.13 | 16.16 |
| 10000 | 10353 | hnsw | B' – filtre après, fetch_k adaptatif | 100.0 % | 100.0 % | 0.0 % | 0 | 13.34 | 79.29 |
| 10000 | 10353 | hnsw | Baseline – sans filtre (non sûre) | 99.6 % | 100.0 % | 0.0 % | 359 | 8.76 | 11.77 |
| 10000 | 10353 | hnsw_ef512 | A – filtre pendant la recherche | 100.0 % | 100.0 % | 0.0 % | 0 | 15.99 | 22.49 |
| 10000 | 10353 | hnsw_ef512 | B – filtre après la recherche | 100.0 % | 100.0 % | 5.8 % | 0 | 17.86 | 22.97 |
| 10000 | 10353 | hnsw_ef512 | B' – filtre après, fetch_k adaptatif | 100.0 % | 100.0 % | 0.0 % | 0 | 20.84 | 101.43 |
| 10000 | 10353 | hnsw_ef512 | Baseline – sans filtre (non sûre) | 99.6 % | 100.0 % | 0.0 % | 359 | 17.17 | 20.89 |
| 10000 | 10353 | exact | A – filtre pendant la recherche | 100.0 % | 100.0 % | 0.0 % | 0 | 10.62 | 28.90 |
| 10000 | 10353 | exact | B – filtre après la recherche | 100.0 % | 100.0 % | 5.8 % | 0 | 23.97 | 33.19 |
| 10000 | 10353 | exact | B' – filtre après, fetch_k adaptatif | 100.0 % | 100.0 % | 0.0 % | 0 | 28.78 | 125.23 |
| 10000 | 10353 | exact | Baseline – sans filtre (non sûre) | 99.6 % | 100.0 % | 0.0 % | 359 | 21.61 | 29.41 |
