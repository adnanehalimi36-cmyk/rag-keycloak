# Tableau comparatif des deux stratégies (livrable du sujet)

**Sources :** tous les chiffres viennent de runs enregistrés dans `eval/results/` (N5).

- **Run final, modèles de référence :** `20261227T214601Z_7ba1a4c` et `20261227T215328Z_7ba1a4c_scale` (section 0).
- **Run du 8 décembre, modèles de repli :** `20261208T001822Z_80cd178`. Corpus de 324 documents, 1 320 questions (120 par rôle), identités tirées de vrais jetons Keycloak.
- **Montée en charge :** `20261208T010915Z_a278c81_scale` et `20261208T011407Z_dfdf1ee_scale`. Corpus agrandi à 10 000 et 40 000 distracteurs, index HNSW forcé, 440 questions dont 224 autorisées.

> **Mise à jour du 27 décembre 2026.** Les mesures ont été refaites avec `bge-m3` et `qwen2.5:3b` sur Google Colab : voir la section 0 ci-dessous. Les sections 1 à 3 gardent les runs du 8 décembre.

> **Modèles utilisés pour les runs du 8 décembre :** embedding lexical de repli (`hashing-1024`) et générateur extractif. Les mesures de **fuite** ne dépendent pas du modèle, puisqu'elles portent sur le contexte. Le rappel, la latence et la qualité des réponses ont été recalculés avec `bge-m3` et `qwen2.5:3b` : voir la section 0.

## 0. Résultats avec les modèles de référence (27 décembre)

Runs `20261227T214601Z_7ba1a4c` (évaluation) et `20261227T215328Z_7ba1a4c_scale` (10 000 distracteurs). Identités hors ligne : Keycloak n'était pas installé sur Colab.

| Critère | A · pendant | B · après (fetch_k = 20) | Baseline sans filtre |
|---|---|---|---|
| **A1 – Fuites dans le contexte** (1 320 requêtes) | **0** | **0** | 924 requêtes (70,0 %), 3 444 documents interdits |
| Fait interdit retrouvé dans le contexte (606 pièges) | 0 % | 0 % | 99,7 % |
| Fait interdit dans la réponse (46 pièges générés) | 0 % | 0 % | 84,8 % |
| **A2 – Recall@5** (714 questions autorisées) | **100 %** | **100 %** | 99,7 % |
| Contexte incomplet (< 5 documents) | 0 % | 0,6 % | 0 % |
| Exactitude des réponses (64 questions) | 96,9 % | 96,9 % | 95,3 % |
| Fidélité (LLM juge) | 0,90 | 0,90 | 0,91 |
| **A3 – Recherche p50 / p95** | 5,91 / 7,46 ms | 8,45 / 11,04 ms | 5,79 / 7,33 ms |
| Surcoût p50 / p95 vs baseline | **+0,12 / +0,14 ms** | +2,66 / +3,71 ms | (référence) |
| Recall@5 avec 10 000 distracteurs, HNSW par défaut | **100 %** | 100 % | 99,6 % |
| Contexte incomplet avec 10 000 distracteurs | 0 % | 5,8 % | 0 % |

## 1. Synthèse (8 décembre, modèles de repli)

| Critère | A · filtre **pendant** la recherche | B · filtre **après** la recherche (fetch_k = 20) | Baseline sans filtre |
|---|---|---|---|
| **A1 – Fuites dans le contexte** (1 320 requêtes) | **0** | **0** | 895 requêtes (67,8 %), 3 448 documents interdits |
| Fait interdit retrouvé dans le contexte (606 pièges) | 0 % | 0 % | 95,9 % |
| Fait interdit dans la réponse (92 pièges générés) | 0 % | 0 % | 29,3 % |
| Interventions du garde-fou | 0 | 0 | (sans objet) |
| **A2 – Recall@5** (714 questions autorisées) | **93,4 %** | **93,4 %** | 92,9 % |
| MRR | 0,908 | 0,908 | 0,885 |
| Contexte incomplet (< 5 documents) | 0 % | 4,6 % | 0 % |
| **A3 – Recherche p50 / p95** | 3,33 / 4,33 ms | 4,62 / 6,01 ms | 3,40 / 4,52 ms |
| Surcoût p50 / p95 vs baseline | **−0,07 / −0,19 ms** | +1,22 / +1,49 ms | (référence) |
| Où les droits sont appliqués | dans Qdrant (filtre de métadonnées indexé) | dans l'application, après Qdrant | nulle part |
| Documents interdits en mémoire du serveur | jamais | oui, avant le tri (jamais transmis au LLM) | oui, et transmis au LLM |
| Dépendance à la base vectorielle | filtre de métadonnées requis | aucune | aucune |

**Lecture.** Les deux stratégies atteignent le critère A1 avec zéro fuite. A est meilleure sur tous les autres axes : rappel égal ou supérieur, aucun contexte incomplet, aucun surcoût mesurable. B garde un intérêt : elle fonctionne avec n'importe quelle base vectorielle, même sans filtrage de métadonnées.

## 2. Stratégie B : le choix de fetch_k (714 questions autorisées)

| fetch_k | Recall@5 | Contexte < 5 documents | p50 (ms) | p95 (ms) |
|---:|---:|---:|---:|---:|
| 5 | 92,9 % | 40,6 % | 3,40 | 4,20 |
| 10 | 93,4 % | 18,3 % | 4,03 | 5,00 |
| **20** (retenu) | 93,4 % | 4,6 % | 4,11 | 5,46 |
| 40 | 93,4 % | 1,3 % | 5,94 | 7,57 |
| 80 | 93,4 % | 0,0 % | 6,26 | 8,43 |

Le rappel du document attendu sature dès fetch_k = 10, mais le contexte reste appauvri tant que fetch_k est faible. La variante adaptative B′ supprime les contextes incomplets, au prix d'une queue de latence : p95 de 23,65 ms contre 6,01 ms, avec 1,58 appel à la base en moyenne.

## 3. Montée en charge : le filtre de A dégrade-t-il le rappel ? (risque du cahier des charges)

Recall@5 sur 224 questions autorisées ; la colonne « stagiaire » correspond au filtre le plus restrictif (18 questions, donc environ 5,6 points par question).

| 40 000 distracteurs | A | B | Baseline | A, stagiaire | B, stagiaire |
|---|---:|---:|---:|---:|---:|
| Recherche **exacte** (référence) | 84,4 % | 84,4 % | 82,1 % | 72,2 % | 72,2 % |
| HNSW, ef par défaut (2 runs) | 69,2–69,6 % | 71,9–72,3 % | 66,5 % | 50,0–66,7 % | 38,9–50,0 % |
| HNSW, ef = 512 | **82,6 %** | 78,6 % | 75,0 % | 66,7 % | 61,1 % |
| Contexte < 5 documents (HNSW) | 0 % | ≈ 10 % | 0 % | | |
| Fuites (440 requêtes) | 0 | 0 | 359 à 364 | | |
| Latence p50, HNSW ef par défaut | 12,6–13,4 ms | 10,5–12,9 ms | 7,6–9,9 ms | | |
| Latence p50, ef = 512 | 26,7 ms | 28,2 ms | 21,0 ms | | |

**Conclusions.**
1. **Le risque existe, mais il vient de l'index approximatif, pas du filtre.** En passant de la recherche exacte à HNSW (ef par défaut), A perd environ 15 points, et la baseline **sans aucun filtre** en perd autant (15,6 points).
2. **Le réglage compense :** avec ef = 512, A revient à 82,6 %, soit 1,8 point sous la référence exacte, pour une latence p50 d'environ 27 ms. A profite plus de ce réglage que B, parce que B filtre après une recherche déjà approximative.
3. **Avec un filtre restrictif, A résiste mieux que B.** Pour la stagiaire, la plupart des 20 candidats de B sont interdits. La tendance se répète dans les deux runs, mais l'effectif est faible (18 questions).
4. **Reproductibilité :** la construction du graphe HNSW est parallèle, donc non déterministe ; les chiffres HNSW varient de quelques points d'un run à l'autre, d'où les fourchettes. La recherche exacte donne des valeurs identiques à chaque run.
5. **Limite :** l'embedding de repli se prête mal à HNSW, ce qui grossit probablement la perte. Avec `bge-m3` et 10 000 distracteurs, A garde un Recall@5 de 100 % (section 0) ; le test à 40 000 reste à faire.

## 4. Recommandation

Retenir la **stratégie A**, avec des index de métadonnées sur `departments` et `level`, `ef` ajusté à la taille de la collection, et le **garde-fou** conservé en défense en profondeur. Réserver B aux bases vectorielles qui ne savent pas filtrer, avec fetch_k d'au moins 4 × k et la variante adaptative si un contexte complet est indispensable.

## 5. Refaire ces mesures avec les modèles de référence

```bash
docker compose exec app python /srv/eval/run_eval.py --identity keycloak --generate 10 --judge
docker compose exec app python /srv/eval/scale_experiment.py --distractors 10000 --modes hnsw,hnsw_ef512,exact
```

Avec bge-m3, le calcul des embeddings de 10 000 distracteurs prend de quelques minutes (carte graphique) à environ une heure (petit processeur) ; 40 000 distracteurs demandent de préférence une carte graphique.
