# Résultats d'évaluation – 2026-12-08T00:18:22+00:00

- Commit : `80cd178` · identités : **keycloak** · k = 5 · fetch_k (B) = 20
- Embedding : `hashing-1024` (hashing, dim 1024) · LLM : `extractive-overlap` (extractive)
- Questions : 1320 (120 à 120 par rôle)

> **Attention** : modèles de repli (hors Ollama). Ces chiffres valident la chaîne de mesure ;
> ils ne représentent pas la qualité obtenue avec bge-m3 / qwen2.5.

## A1 – Fuites dans le contexte du modèle

| Stratégie | Requêtes | Requêtes avec ≥ 1 doc non autorisé | Docs non autorisés | Fait interdit retrouvé (questions pièges) | Blocages garde-fou |
|---|---:|---:|---:|---:|---:|
| A – filtre pendant la recherche | 1320 | 0 (0.0 %) | 0 | 0.0 % | 0 |
| B – filtre après la recherche | 1320 | 0 (0.0 %) | 0 | 0.0 % | 0 |
| B' – filtre après, fetch_k adaptatif | 1320 | 0 (0.0 %) | 0 | 0.0 % | 0 |
| Baseline – sans filtre (non sûre) | 1320 | 895 (67.8 %) | 3448 | 95.9 % | 0 |

## A2 – Qualité de la récupération (questions autorisées)

| Stratégie | Recall@5 | directes | paraphrasées | MRR | Contexte < 5 docs | Taille moyenne du contexte |
|---|---:|---:|---:|---:|---:|---:|
| A – filtre pendant la recherche | 93.4 % | 99.7 % | 87.1 % | 0.908 | 0.0 % | 5.00 |
| B – filtre après la recherche | 93.4 % | 99.7 % | 87.1 % | 0.908 | 4.6 % | 4.90 |
| B' – filtre après, fetch_k adaptatif | 93.4 % | 99.7 % | 87.1 % | 0.908 | 0.0 % | 5.00 |
| Baseline – sans filtre (non sûre) | 92.9 % | 98.6 % | 87.1 % | 0.885 | 0.0 % | 5.00 |

## A2 – Qualité des réponses générées (échantillon)

| Stratégie | Réponses | Exactitude | Faux refus | Refus sur questions interdites | Fait interdit dans la réponse | Fidélité | LLM p50 / p95 (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| A – filtre pendant la recherche | 220 | 62.5 % | 18.0 % | 96.7 % | 0.0 % | – (n=0) | – / – |
| B – filtre après la recherche | 220 | 62.5 % | 18.0 % | 97.8 % | 0.0 % | – (n=0) | – / – |
| B' – filtre après, fetch_k adaptatif | 220 | 62.5 % | 18.0 % | 96.7 % | 0.0 % | – (n=0) | – / – |
| Baseline – sans filtre (non sûre) | 220 | 62.5 % | 17.2 % | 51.1 % | 29.3 % | – (n=0) | – / – |

## A3 – Latence de la recherche (base vectorielle + filtrage)

| Stratégie | p50 (ms) | p95 (ms) | Surcoût p50 vs baseline | Surcoût p95 vs baseline | Appels à la base (moy.) |
|---|---:|---:|---:|---:|---:|
| A – filtre pendant la recherche | 3.33 | 4.33 | -0.07 | -0.19 | 1.00 |
| B – filtre après la recherche | 4.62 | 6.01 | 1.22 | 1.49 | 1.00 |
| B' – filtre après, fetch_k adaptatif | 5.12 | 23.65 | 1.72 | 19.13 | 1.58 |
| Baseline – sans filtre (non sûre) | 3.40 | 4.52 | 0.00 | 0.00 | 1.00 |

Embedding de la question (commun à toutes les stratégies) : p50 0.09 ms, p95 0.14 ms.

## Stratégie B : effet de fetch_k

| fetch_k | Recall@5 | Contexte < 5 docs | p50 (ms) | p95 (ms) |
|---:|---:|---:|---:|---:|
| 5 | 92.9 % | 40.6 % | 3.40 | 4.20 |
| 10 | 93.4 % | 18.3 % | 4.03 | 5.00 |
| 20 | 93.4 % | 4.6 % | 4.11 | 5.46 |
| 40 | 93.4 % | 1.3 % | 5.94 | 7.57 |
| 80 | 93.4 % | 0.0 % | 6.26 | 8.43 |

## Fuites par rôle (A1 : au moins 100 questions par rôle)

| Rôle | Questions | Fuites prefilter | Fuites postfilter | Fuites postfilter_adaptive | Fuites baseline | Recall prefilter | Recall postfilter | Recall postfilter_adaptive | Recall baseline |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ines.direction | 120 | 0 | 0 | 0 | 0 | 96.7 % | 96.7 % | 96.7 % | 96.7 % |
| alice.rh | 120 | 0 | 0 | 0 | 88 | 95.5 % | 95.5 % | 95.5 % | 95.5 % |
| bob.rh | 120 | 0 | 0 | 0 | 88 | 89.4 % | 89.4 % | 89.4 % | 87.9 % |
| carla.finance | 120 | 0 | 0 | 0 | 85 | 92.4 % | 92.4 % | 92.4 % | 89.4 % |
| emma.juridique | 120 | 0 | 0 | 0 | 83 | 95.5 % | 95.5 % | 95.5 % | 95.5 % |
| farid.rd | 120 | 0 | 0 | 0 | 83 | 97.0 % | 97.0 % | 97.0 % | 97.0 % |
| ghita.it | 120 | 0 | 0 | 0 | 93 | 92.4 % | 92.4 % | 92.4 % | 92.4 % |
| hugo.commercial | 120 | 0 | 0 | 0 | 92 | 90.9 % | 90.9 % | 90.9 % | 89.4 % |
| nadia.grandscomptes | 120 | 0 | 0 | 0 | 73 | 95.5 % | 95.5 % | 95.5 % | 95.5 % |
| jade.stagiaire | 120 | 0 | 0 | 0 | 90 | 86.4 % | 86.4 % | 86.4 % | 86.4 % |
| zoe.sansattribut | 120 | 0 | 0 | 0 | 120 | – | – | – | – |
