# Montée en charge – 2026-12-08T01:09:15+00:00

Embedding `hashing-1024` · 440 questions (40 par rôle) · k = 5 · fetch_k (B) = 20 · HNSW m = 16, ef_construct = 100

| Distracteurs | Points | Recherche | Stratégie | Recall@5 | Recall@5 (stagiaire) | Contexte < 5 | Fuites | p50 (ms) | p95 (ms) |
|---:|---:|---|---|---:|---:|---:|---:|---:|---:|
| 10000 | 10353 | hnsw | A – filtre pendant la recherche | 83.0 % | 72.2 % | 0.0 % | 0 | 6.00 | 7.60 |
| 10000 | 10353 | hnsw | B – filtre après la recherche | 82.6 % | 66.7 % | 4.9 % | 0 | 7.35 | 8.39 |
| 10000 | 10353 | hnsw | B' – filtre après, fetch_k adaptatif | 83.0 % | 72.2 % | 0.0 % | 0 | 10.01 | 67.66 |
| 10000 | 10353 | hnsw | Baseline – sans filtre (non sûre) | 75.4 % | 61.1 % | 0.0 % | 352 | 8.36 | 11.69 |
| 10000 | 10353 | exact | A – filtre pendant la recherche | 87.1 % | 72.2 % | 0.0 % | 0 | 9.53 | 25.56 |
| 10000 | 10353 | exact | B – filtre après la recherche | 87.1 % | 72.2 % | 4.5 % | 0 | 14.25 | 22.42 |
| 10000 | 10353 | exact | B' – filtre après, fetch_k adaptatif | 87.1 % | 72.2 % | 0.0 % | 0 | 20.56 | 111.59 |
| 10000 | 10353 | exact | Baseline – sans filtre (non sûre) | 86.2 % | 72.2 % | 0.0 % | 352 | 17.35 | 21.59 |
| 40000 | 40353 | hnsw | A – filtre pendant la recherche | 69.6 % | 66.7 % | 0.0 % | 0 | 13.43 | 15.91 |
| 40000 | 40353 | hnsw | B – filtre après la recherche | 72.3 % | 50.0 % | 10.3 % | 0 | 10.46 | 14.85 |
| 40000 | 40353 | hnsw | B' – filtre après, fetch_k adaptatif | 72.3 % | 50.0 % | 0.0 % | 0 | 13.96 | 79.68 |
| 40000 | 40353 | hnsw | Baseline – sans filtre (non sûre) | 66.5 % | 44.4 % | 0.0 % | 364 | 7.57 | 9.55 |
| 40000 | 40353 | exact | A – filtre pendant la recherche | 84.4 % | 72.2 % | 0.0 % | 0 | 18.33 | 92.78 |
| 40000 | 40353 | exact | B – filtre après la recherche | 84.4 % | 72.2 % | 9.4 % | 0 | 69.26 | 99.53 |
| 40000 | 40353 | exact | B' – filtre après, fetch_k adaptatif | 84.4 % | 72.2 % | 0.0 % | 0 | 91.23 | 402.33 |
| 40000 | 40353 | exact | Baseline – sans filtre (non sûre) | 82.1 % | 72.2 % | 0.0 % | 359 | 77.02 | 93.72 |
