# Fiche d'avancement — séance 4

| | |
|---|---|
| **Équipe / sujet** | Adnane Halimi · I1 — RAG à droits d'accès avec Keycloak |
| **Séance n°** | 4 (jalon 2, 10 décembre 2026) |
| **Fait cette semaine** | Pile complète Keycloak + Qdrant + Ollama + application (docker compose). Connexion OIDC (code + PKCE) et changement d'utilisateur. Stratégies A (filtre pendant la recherche) et B (filtre après), plus la variante B′. Garde-fou avant le LLM, journal des accès (SQLite + JSONL). 1 320 questions de test (120 par rôle). Banc d'évaluation tracé. Tests : équivalence exhaustive des filtres A et B ; 20 vérifications de bout en bout, dont 7 attaques (jeton modifié, `alg=none`, jeton d'identité, autre audience, CSRF, auto-élévation de l'habilitation, accès au journal). |
| **Non fait, et pourquoi** | Fidélité par LLM juge : le code est prêt, mais il faut un run avec qwen2.5 (long sur processeur) ; prévu en séance 5. |
| **Point de blocage** | Espace disque limité sur le PC : démonstration en mode léger (`run.ps1 -Leger`) ; le mode complet demande environ 6 Go de plus (modèles Ollama). |
| **Dernière mesure obtenue** | Run `20261208T001822Z_80cd178`, avec les modèles de repli (`hashing` + `extractive`) qui valident la chaîne de mesure. Fuites dans le contexte : A **0** / 1 320, B **0** / 1 320, baseline **895** / 1 320. Recall@5 : A 93,4 %, B 93,4 %, baseline 92,9 %. Recherche p50 / p95 : A 3,33 / 4,33 ms, B 4,62 / 6,01 ms, baseline 3,40 / 4,52 ms. Run avec bge-m3 et qwen2.5 fait ensuite : voir la fiche 6. |
| **Lien vers le code (commit)** | Dépôt : https://github.com/adnanehalimi36-cmyk/rag-keycloak · MVP présenté : commit [`7ba1a4c`](https://github.com/adnanehalimi36-cmyk/rag-keycloak/commit/7ba1a4c8cb56b809c0706c9f27757f1368762edd) |
| **Tâches fixées pour la semaine suivante** | Run complet avec les vrais modèles et le juge de fidélité ; grille manuelle de 30 réponses ; expérience HNSW forcé à grande échelle ; tableau comparatif des deux stratégies. |
