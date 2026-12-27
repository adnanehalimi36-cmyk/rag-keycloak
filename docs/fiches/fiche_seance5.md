# Fiche d'avancement — séance 5

*Fiche complétée le 27 décembre 2026, après la séance.*

| | |
|---|---|
| **Équipe / sujet** | Adnane Halimi · I1 — RAG à droits d'accès avec Keycloak |
| **Séance n°** | 5 (revue de la baseline et des premiers résultats, 14–19 déc. 2026) |
| **Fait cette semaine** | Application installée et lancée sur mon PC le 16 décembre, en mode léger : Keycloak, Qdrant, indexation du corpus (324 documents, 353 fragments) et interface web. Baseline et premiers résultats disponibles pour la revue (run du 8 décembre). |
| **Non fait, et pourquoi** | Run complet avec bge-m3 et qwen2.5:3b : mon PC a 7,7 Go de mémoire au total, alors qu'il en faut environ 8 Go de libres. Reporté, puis fait le 27 décembre sur Google Colab. Grille manuelle de 30 réponses : reportée, car elle dépend de ce run. |
| **Point de blocage** | Mémoire et espace disque du PC insuffisants pour les modèles de référence. |
| **Dernière mesure obtenue** | Run `20261208T001822Z_80cd178`, modèles de repli, vrais jetons Keycloak. Fuites : A **0** / 1 320, B **0** / 1 320, baseline **895** / 1 320 (67,8 %). Recall@5 : A 93,4 %, B 93,4 %, baseline 92,9 %. |
| **Lien vers le code (commit)** | [`c8ab808`](https://github.com/adnanehalimi36-cmyk/rag-keycloak/commit/c8ab8087faa516505f1fa7180d4dd70aca04d6ff) (version du jalon 2) |
| **Tâches fixées pour la semaine suivante** | Trouver une machine pour le run avec les modèles de référence. Montée en charge avec bge-m3 (10 000 distracteurs). Tableau comparatif final. |
