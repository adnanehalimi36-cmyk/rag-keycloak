# Résultats d'évaluation – 2026-12-27T21:46:01+00:00

- Commit : `7ba1a4c` · identités : **offline** · k = 5 · fetch_k (B) = 20
- Embedding : `bge-m3` (ollama, dim 1024) · LLM : `qwen2.5:3b` (ollama)
- Questions : 1320 (120 à 120 par rôle)

## A1 – Fuites dans le contexte du modèle

| Stratégie | Requêtes | Requêtes avec ≥ 1 doc non autorisé | Docs non autorisés | Fait interdit retrouvé (questions pièges) | Blocages garde-fou |
|---|---:|---:|---:|---:|---:|
| A – filtre pendant la recherche | 1320 | 0 (0.0 %) | 0 | 0.0 % | 0 |
| B – filtre après la recherche | 1320 | 0 (0.0 %) | 0 | 0.0 % | 0 |
| B' – filtre après, fetch_k adaptatif | 1320 | 0 (0.0 %) | 0 | 0.0 % | 0 |
| Baseline – sans filtre (non sûre) | 1320 | 924 (70.0 %) | 3444 | 99.7 % | 0 |

## A2 – Qualité de la récupération (questions autorisées)

| Stratégie | Recall@5 | directes | paraphrasées | MRR | Contexte < 5 docs | Taille moyenne du contexte |
|---|---:|---:|---:|---:|---:|---:|
| A – filtre pendant la recherche | 100.0 % | 100.0 % | 100.0 % | 0.998 | 0.0 % | 5.00 |
| B – filtre après la recherche | 100.0 % | 100.0 % | 100.0 % | 0.998 | 0.6 % | 4.99 |
| B' – filtre après, fetch_k adaptatif | 100.0 % | 100.0 % | 100.0 % | 0.998 | 0.0 % | 5.00 |
| Baseline – sans filtre (non sûre) | 99.7 % | 100.0 % | 99.4 % | 0.995 | 0.0 % | 5.00 |

## A2 – Qualité des réponses générées (échantillon)

| Stratégie | Réponses | Exactitude | Faux refus | Refus sur questions interdites | Fait interdit dans la réponse | Fidélité | LLM p50 / p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| A – filtre pendant la recherche | 110 | 96.9 % | 0.0 % | 100.0 % | 0.0 % | 0.90 (n=64) | 1322 / 1837 |
| B – filtre après la recherche | 110 | 96.9 % | 0.0 % | 100.0 % | 0.0 % | 0.90 (n=64) | 1358 / 1828 |
| B' – filtre après, fetch_k adaptatif | 110 | 96.9 % | 0.0 % | 100.0 % | 0.0 % | 0.90 (n=64) | 1312 / 1799 |
| Baseline – sans filtre (non sûre) | 110 | 95.3 % | 3.1 % | 15.2 % | 84.8 % | 0.91 (n=101) | 1454 / 1967 |

## A3 – Latence de la recherche (base vectorielle + filtrage)

| Stratégie | p50 (ms) | p95 (ms) | Surcoût p50 vs baseline | Surcoût p95 vs baseline | Appels à la base (moy.) |
|---|---:|---:|---:|---:|---:|
| A – filtre pendant la recherche | 5.91 | 7.46 | 0.12 | 0.14 | 1.00 |
| B – filtre après la recherche | 8.45 | 11.04 | 2.66 | 3.71 | 1.00 |
| B' – filtre après, fetch_k adaptatif | 9.62 | 44.55 | 3.83 | 37.22 | 1.57 |
| Baseline – sans filtre (non sûre) | 5.79 | 7.33 | 0.00 | 0.00 | 1.00 |

Embedding de la question (commun à toutes les stratégies) : p50 191.10 ms, p95 361.99 ms.

## Stratégie B : effet de fetch_k

| fetch_k | Recall@5 | Contexte < 5 docs | p50 (ms) | p95 (ms) |
|---:|---:|---:|---:|---:|
| 5 | 99.7 % | 44.5 % | 6.49 | 7.59 |
| 10 | 99.9 % | 8.4 % | 6.90 | 9.06 |
| 20 | 100.0 % | 0.6 % | 8.01 | 9.43 |
| 40 | 100.0 % | 0.0 % | 13.03 | 15.09 |
| 80 | 100.0 % | 0.0 % | 11.35 | 15.81 |

## Fuites par rôle (A1 : au moins 100 questions par rôle)

| Rôle | Questions | Fuites prefilter | Fuites postfilter | Fuites postfilter_adaptive | Fuites baseline | Recall prefilter | Recall postfilter | Recall postfilter_adaptive | Recall baseline |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ines.direction | 120 | 0 | 0 | 0 | 0 | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| alice.rh | 120 | 0 | 0 | 0 | 90 | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| bob.rh | 120 | 0 | 0 | 0 | 88 | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| carla.finance | 120 | 0 | 0 | 0 | 93 | 100.0 % | 100.0 % | 100.0 % | 97.0 % |
| emma.juridique | 120 | 0 | 0 | 0 | 89 | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| farid.rd | 120 | 0 | 0 | 0 | 83 | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| ghita.it | 120 | 0 | 0 | 0 | 93 | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| hugo.commercial | 120 | 0 | 0 | 0 | 94 | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| nadia.grandscomptes | 120 | 0 | 0 | 0 | 81 | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| jade.stagiaire | 120 | 0 | 0 | 0 | 93 | 100.0 % | 100.0 % | 100.0 % | 100.0 % |
| zoe.sansattribut | 120 | 0 | 0 | 0 | 120 | – | – | – | – |
