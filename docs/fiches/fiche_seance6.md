# Fiche d'avancement — séance 6

*Fiche complétée le 27 décembre 2026, après la séance.*

| | |
|---|---|
| **Équipe / sujet** | Adnane Halimi · I1 — RAG à droits d'accès avec Keycloak |
| **Séance n°** | 6 (jalon 3 : gel fonctionnel, résultats présentés, 21–26 déc. 2026) |
| **Fait cette semaine** | Fonctions gelées : les exigences F1 à F7 sont couvertes. Comparaison des deux stratégies complète avec les modèles de repli : fuites sur 120 questions par compte, Recall@5, latence p50 / p95, montée en charge à 40 000 distracteurs (`docs/tableau_comparatif.md`). |
| **Non fait, et pourquoi** | La même comparaison avec bge-m3 et qwen2.5:3b, et la mesure de fidélité : faites le lendemain de cette semaine, le 27 décembre, sur Google Colab. |
| **Point de blocage** | Levé le 27 décembre : le run passe sur une carte graphique T4 de Google Colab. Keycloak n'y est pas installé ; les identités viennent donc des mêmes comptes, lus dans la configuration. |
| **Dernière mesure obtenue** | Run `20261227T214601Z_7ba1a4c` (bge-m3, qwen2.5:3b). Fuites : A **0** / 1 320, B **0** / 1 320, baseline **924** / 1 320 (70,0 %). Recall@5 : A 100 %, B 100 %, baseline 99,7 %. Fidélité : 0,90 / 0,90 / 0,91. Surcoût de recherche p50 / p95 : A +0,12 / +0,14 ms, B +2,66 / +3,71 ms. Avec 10 000 distracteurs : contexte incomplet dans 0 % des cas pour A, 5,8 % pour B. |
| **Lien vers le code (commit)** | [`55228a8`](https://github.com/adnanehalimi36-cmyk/rag-keycloak/commit/55228a8db1bbfe2a491a6db7510ff3a1d57ffca7) (résultats de l'évaluation finale) |
| **Tâches fixées pour la semaine suivante** | Rapport final, diaporama et vidéo de secours. Répétition générale chronométrée. Dépôt du 3 janvier. |
